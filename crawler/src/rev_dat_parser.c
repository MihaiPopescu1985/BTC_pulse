// Parser for Bitcoin Core's rev*.dat undo files. The format is Core's
// internal storage, not a wire format, so every encoding below follows
// Core's own source rather than a specification:
//
//   - framing and checksum: node/blockstorage.cpp, WriteUndoDataForBlock
//     and ReadBlockUndo. The checksum is the double SHA256 of the previous
//     block's hash followed by the serialized CBlockUndo.
//   - CBlockUndo / CTxUndo / TxInUndoFormatter: undo.h.
//   - VARINT: serialize.h, big-endian base-128 with an offset.
//   - amount and script compression: compressor.cpp.
//
// One detail is easy to get wrong from memory: the undo Coin is not the
// chainstate Coin. TxInUndoFormatter writes the height/coinbase code, then
// -- only when the height is above zero -- a dummy zero where old versions
// stored the transaction version, then the compressed output. Reading the
// dummy as a version would invent data Core stopped writing years ago, so
// it is carried through under its real name and no exporter prints it as
// anything else.

#include <stdlib.h>
#include <string.h>
#include <openssl/bn.h>
#include <openssl/evp.h>

#include "rev_dat_parser.h"

static const uint8_t REV_MAGIC[4] = {0xF9, 0xBE, 0xB4, 0xD9};

// An undo payload larger than this is not a block's undo data. The bound
// exists so a corrupt size field cannot ask for an unbounded allocation;
// real payloads are bounded by the block they undo.
#define REV_MAX_PAYLOAD (128u * 1024u * 1024u)
#define REV_MAX_SCRIPT_SIZE 10000u
#define REV_MAX_MONEY 2100000000000000ULL

// --- Cursor over a payload ---------------------------------------------------

typedef struct {
    const uint8_t *data;
    size_t size;
    size_t pos;
} cursor_t;

static int cursor_take(cursor_t *cursor, size_t count, const uint8_t **out)
{
    if (count > cursor->size - cursor->pos) return -1;
    *out = cursor->data + cursor->pos;
    cursor->pos += count;
    return 0;
}

// CompactSize, the count encoding of Core's vector serialization. The
// non-canonical long forms are rejected, as Core's ReadCompactSize does:
// accepting them would let two byte strings mean one payload, and the
// checksum is over the bytes, so the distinction matters.
static int cursor_compact_size(cursor_t *cursor, uint64_t *value_out)
{
    const uint8_t *bytes;
    if (cursor_take(cursor, 1, &bytes) != 0) return -1;
    uint8_t first = bytes[0];
    if (first < 253) {
        *value_out = first;
        return 0;
    }
    size_t extra = first == 253 ? 2 : first == 254 ? 4 : 8;
    if (cursor_take(cursor, extra, &bytes) != 0) return -1;
    uint64_t value = 0;
    for (size_t i = 0; i < extra; i++) {
        value |= (uint64_t) bytes[i] << (8 * i);
    }
    uint64_t minimum = first == 253 ? 253 : first == 254 ? 65536 : 4294967296ULL;
    if (value < minimum) return -1;
    *value_out = value;
    return 0;
}

int rev_read_varint(const uint8_t *data, size_t size, size_t *pos, uint64_t *value_out)
{
    // serialize.h ReadVarInt: big-endian base-128, and every continuation
    // byte adds one after shifting, which is what makes the encoding
    // unique. At most ten bytes fit a uint64; an eleventh, or a value
    // that would overflow on the next shift, is malformed.
    uint64_t value = 0;
    for (int i = 0; i < 10; i++) {
        if (*pos >= size) return -1;
        uint8_t byte = data[(*pos)++];
        if (value > (UINT64_MAX >> 7)) return -1;
        value = (value << 7) | (byte & 0x7F);
        if (byte & 0x80) {
            value += 1;
        } else {
            *value_out = value;
            return 0;
        }
    }
    return -1;
}

static int cursor_varint(cursor_t *cursor, uint64_t *value_out, rev_field_t *stored)
{
    size_t start = cursor->pos;
    if (rev_read_varint(cursor->data, cursor->size, &cursor->pos, value_out) != 0) return -1;
    stored->bytes = cursor->data + start;
    stored->size = cursor->pos - start;
    return 0;
}

// --- Amount and script compression (compressor.cpp) --------------------------

uint64_t rev_decompress_amount(uint64_t compressed)
{
    // The inverse of CompressAmount: amounts are mostly round numbers of
    // satoshi, so the encoding stores the exponent of ten and the last
    // non-zero digit separately from the rest.
    if (compressed == 0) return 0;
    compressed -= 1;
    uint64_t exponent = compressed % 10;
    compressed /= 10;
    uint64_t value;
    if (exponent < 9) {
        uint64_t digit = (compressed % 9) + 1;
        compressed /= 9;
        value = compressed * 10 + digit;
    } else {
        value = compressed + 1;
    }
    while (exponent > 0) {
        value *= 10;
        exponent--;
    }
    return value;
}

// Rebuild an uncompressed public key from its x coordinate and the parity
// of y, which is all the special script cases 4 and 5 keep. This is the
// one place the parser needs curve arithmetic: y is a square root of
// x^3 + 7 modulo the secp256k1 prime, and because the prime is 3 mod 4
// the root is a single exponentiation. OpenSSL is already linked for
// SHA256, so its bignums do the work rather than hand-rolled field math.
static int expand_pubkey(const uint8_t x[32], int y_odd, uint8_t pubkey[65])
{
    static const char prime_hex[] =
        "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F";
    int result = -1;
    BN_CTX *ctx = BN_CTX_new();
    BIGNUM *p = NULL, *bx = NULL, *rhs = NULL, *exp = NULL, *y = NULL, *check = NULL;
    if (ctx == NULL) return -1;

    BN_hex2bn(&p, prime_hex);
    bx = BN_bin2bn(x, 32, NULL);
    rhs = BN_new();
    exp = BN_new();
    y = BN_new();
    check = BN_new();
    if (p == NULL || bx == NULL || rhs == NULL || exp == NULL || y == NULL || check == NULL) {
        goto done;
    }
    if (BN_cmp(bx, p) >= 0) goto done;

    // rhs = x^3 + 7 (mod p); y = rhs^((p+1)/4) (mod p)
    if (!BN_mod_mul(rhs, bx, bx, p, ctx)) goto done;
    if (!BN_mod_mul(rhs, rhs, bx, p, ctx)) goto done;
    if (!BN_add_word(rhs, 7)) goto done;
    if (!BN_mod(rhs, rhs, p, ctx)) goto done;
    if (!BN_copy(exp, p)) goto done;
    if (!BN_add_word(exp, 1)) goto done;
    if (!BN_rshift(exp, exp, 2)) goto done;
    if (!BN_mod_exp(y, rhs, exp, p, ctx)) goto done;

    // A root that does not square back to rhs means x is not on the curve:
    // the record is corrupt, and inventing a script would hide that.
    if (!BN_mod_mul(check, y, y, p, ctx)) goto done;
    if (BN_cmp(check, rhs) != 0) goto done;

    if (BN_is_odd(y) != (y_odd != 0)) {
        if (!BN_sub(y, p, y)) goto done;
    }

    pubkey[0] = 0x04;
    memcpy(pubkey + 1, x, 32);
    if (BN_bn2binpad(y, pubkey + 33, 32) != 32) goto done;
    result = 0;

done:
    BN_free(p);
    BN_free(bx);
    BN_free(rhs);
    BN_free(exp);
    BN_free(y);
    BN_free(check);
    BN_CTX_free(ctx);
    return result;
}

// Decode one compressed script. nSize below 6 names a special case whose
// stored bytes are only the part that varies; at 6 and above the script is
// stored raw and nSize - 6 is its length.
static int cursor_script(cursor_t *cursor, uint8_t **script_out, size_t *size_out,
                         rev_stored_coin_t *fields)
{
    uint64_t n_size;
    if (cursor_varint(cursor, &n_size, &fields->script_type) != 0) return -1;
    size_t script_start = cursor->pos;

    const uint8_t *stored;
    uint8_t *script = NULL;
    size_t script_size = 0;

    switch (n_size) {
    case 0: // pay to public key hash: OP_DUP OP_HASH160 <20> OP_EQUALVERIFY OP_CHECKSIG
        if (cursor_take(cursor, 20, &stored) != 0) return -1;
        script_size = 25;
        script = malloc(script_size);
        if (script == NULL) return -1;
        script[0] = 0x76;
        script[1] = 0xA9;
        script[2] = 20;
        memcpy(script + 3, stored, 20);
        script[23] = 0x88;
        script[24] = 0xAC;
        break;
    case 1: // pay to script hash: OP_HASH160 <20> OP_EQUAL
        if (cursor_take(cursor, 20, &stored) != 0) return -1;
        script_size = 23;
        script = malloc(script_size);
        if (script == NULL) return -1;
        script[0] = 0xA9;
        script[1] = 20;
        memcpy(script + 2, stored, 20);
        script[22] = 0x87;
        break;
    case 2:
    case 3: // pay to compressed public key: <33-byte key> OP_CHECKSIG
        if (cursor_take(cursor, 32, &stored) != 0) return -1;
        script_size = 35;
        script = malloc(script_size);
        if (script == NULL) return -1;
        script[0] = 33;
        script[1] = (uint8_t) n_size;
        memcpy(script + 2, stored, 32);
        script[34] = 0xAC;
        break;
    case 4:
    case 5: // pay to uncompressed public key, only x and y's parity kept
        if (cursor_take(cursor, 32, &stored) != 0) return -1;
        script_size = 67;
        script = malloc(script_size);
        if (script == NULL) return -1;
        script[0] = 65;
        if (expand_pubkey(stored, n_size == 5, script + 1) != 0) {
            free(script);
            return -1;
        }
        script[66] = 0xAC;
        break;
    default:
        if (n_size - 6 > REV_MAX_SCRIPT_SIZE) return -1;
        script_size = (size_t) (n_size - 6);
        if (cursor_take(cursor, script_size, &stored) != 0) return -1;
        script = malloc(script_size == 0 ? 1 : script_size);
        if (script == NULL) return -1;
        memcpy(script, stored, script_size);
        break;
    }

    fields->script.bytes = cursor->data + script_start;
    fields->script.size = cursor->pos - script_start;
    *script_out = script;
    *size_out = script_size;
    return 0;
}

static int cursor_coin(cursor_t *cursor, rev_coin_t *coin)
{
    memset(coin, 0, sizeof(*coin));

    uint64_t code;
    if (cursor_varint(cursor, &code, &coin->stored.code) != 0) return -1;
    if (code > 0xFFFFFFFFULL) return -1;
    coin->height = (uint32_t) (code >> 1);
    coin->coinbase = (int) (code & 1);

    if (coin->height > 0) {
        // The compatibility dummy: current Core writes a single zero byte
        // here and reads a VARINT, so old files that stored a real
        // transaction version still parse. Read it the way Core reads it.
        if (cursor_varint(cursor, &coin->version_dummy, &coin->stored.version_dummy) != 0) return -1;
    }

    uint64_t compressed_amount;
    if (cursor_varint(cursor, &compressed_amount, &coin->stored.amount) != 0) return -1;
    coin->amount = rev_decompress_amount(compressed_amount);
    if (coin->amount > REV_MAX_MONEY) return -1;

    return cursor_script(cursor, &coin->script, &coin->script_size, &coin->stored);
}

// Walk a payload once, either recording only its shape (tx/input counts)
// or decoding every coin. One walker for both, so the shape pairing
// matches on can never disagree with what decoding later produces.
static int walk_payload(const uint8_t *payload, size_t payload_size,
                        rev_tx_undo_t **tx_undos_out, size_t *tx_count_out,
                        size_t **input_counts_out)
{
    cursor_t cursor = {payload, payload_size, 0};
    uint64_t tx_count;
    if (cursor_compact_size(&cursor, &tx_count) != 0) return -1;
    // Every CTxUndo holds at least a one-byte count, so a count larger
    // than the payload cannot be real; rejecting it here keeps a corrupt
    // count from becoming a huge allocation.
    if (tx_count > payload_size) return -1;

    rev_tx_undo_t *tx_undos = NULL;
    size_t *input_counts = NULL;
    if (tx_undos_out != NULL) {
        tx_undos = calloc(tx_count == 0 ? 1 : (size_t) tx_count, sizeof(rev_tx_undo_t));
        if (tx_undos == NULL) return -1;
    }
    if (input_counts_out != NULL) {
        input_counts = calloc(tx_count == 0 ? 1 : (size_t) tx_count, sizeof(size_t));
        if (input_counts == NULL) {
            free(tx_undos);
            return -1;
        }
    }

    for (uint64_t tx = 0; tx < tx_count; tx++) {
        uint64_t coin_count;
        if (cursor_compact_size(&cursor, &coin_count) != 0) goto fail;
        if (coin_count > payload_size) goto fail;
        if (input_counts != NULL) input_counts[tx] = (size_t) coin_count;

        rev_coin_t *coins = NULL;
        if (tx_undos != NULL) {
            coins = calloc(coin_count == 0 ? 1 : (size_t) coin_count, sizeof(rev_coin_t));
            if (coins == NULL) goto fail;
            tx_undos[tx].coins = coins;
            tx_undos[tx].coin_count = (size_t) coin_count;
        }
        for (uint64_t i = 0; i < coin_count; i++) {
            rev_coin_t scratch;
            rev_coin_t *coin = coins != NULL ? &coins[i] : &scratch;
            if (cursor_coin(&cursor, coin) != 0) {
                if (coins == NULL) free(scratch.script);
                goto fail;
            }
            if (coins == NULL) free(scratch.script);
        }
    }

    // Trailing bytes mean the payload is not what its size field claimed.
    if (cursor.pos != cursor.size) goto fail;

    if (tx_undos_out != NULL) *tx_undos_out = tx_undos;
    if (input_counts_out != NULL) *input_counts_out = input_counts;
    *tx_count_out = (size_t) tx_count;
    return 0;

fail:
    if (tx_undos != NULL) rev_free_tx_undos(tx_undos, (size_t) tx_count);
    free(input_counts);
    return -1;
}

int rev_decode_record(const rev_record_t *record,
                      rev_tx_undo_t **tx_undos_out, size_t *tx_count_out)
{
    return walk_payload(record->payload, record->payload_size,
                        tx_undos_out, tx_count_out, NULL);
}

void rev_free_tx_undos(rev_tx_undo_t *tx_undos, size_t tx_count)
{
    if (tx_undos == NULL) return;
    for (size_t tx = 0; tx < tx_count; tx++) {
        for (size_t i = 0; i < tx_undos[tx].coin_count; i++) {
            free(tx_undos[tx].coins[i].script);
        }
        free(tx_undos[tx].coins);
    }
    free(tx_undos);
}

int rev_record_matches_prev(const rev_record_t *record,
                            const uint8_t prev_hash_internal[32])
{
    // HashWriter in Core is a double SHA256 over everything streamed into
    // it, and the uint256 it produces serializes in internal byte order,
    // which is the digest order -- so the stored checksum compares
    // directly against the raw second digest, unreversed.
    uint8_t first[EVP_MAX_MD_SIZE];
    uint8_t second[EVP_MAX_MD_SIZE];
    unsigned int first_len = 0;
    unsigned int second_len = 0;
    EVP_MD_CTX *ctx = EVP_MD_CTX_new();
    if (ctx == NULL) return 0;
    int ok = EVP_DigestInit_ex(ctx, EVP_sha256(), NULL) == 1
        && EVP_DigestUpdate(ctx, prev_hash_internal, 32) == 1
        && EVP_DigestUpdate(ctx, record->payload, record->payload_size) == 1
        && EVP_DigestFinal_ex(ctx, first, &first_len) == 1
        && EVP_Digest(first, first_len, second, &second_len, EVP_sha256(), NULL) == 1;
    EVP_MD_CTX_free(ctx);
    return ok && second_len == 32 && memcmp(second, record->checksum, 32) == 0;
}

// --- Reading the file --------------------------------------------------------

// Same padding rule as the blk parser: Core preallocates the newest file
// with zeros, and zeros XOR-ed with the 8-byte obfuscation key still repeat
// with period 8. Anything shorter than a period is truncation, not padding.
static int rest_is_padding(FILE *file)
{
    long pos = ftell(file);
    uint8_t first[8];
    size_t head = fread(first, 1, sizeof(first), file);
    int padding = head == sizeof(first);

    if (padding) {
        uint8_t buffer[64 * 1024];
        uint64_t offset = head;
        size_t n;
        while (padding && (n = fread(buffer, 1, sizeof(buffer), file)) > 0) {
            for (size_t i = 0; i < n; i++) {
                if (buffer[i] != first[(offset + i) % 8]) {
                    padding = 0;
                    break;
                }
            }
            offset += n;
        }
    }

    clearerr(file);
    fseek(file, pos, SEEK_SET);
    return padding;
}

static int next_is_magic(FILE *file)
{
    uint8_t peek[4];
    long pos = ftell(file);
    size_t n = fread(peek, 1, sizeof(peek), file);
    fseek(file, pos, SEEK_SET);
    return n == sizeof(peek) && memcmp(peek, REV_MAGIC, 4) == 0;
}

int rev_load_records(FILE *rev_file, rev_record_t **records_out, size_t *count_out)
{
    rev_record_t *records = NULL;
    size_t count = 0;
    size_t capacity = 0;

    for (;;) {
        int next_byte = fgetc(rev_file);
        if (next_byte == EOF) break;
        ungetc(next_byte, rev_file);

        if (!next_is_magic(rev_file) && rest_is_padding(rev_file)) break;

        uint64_t offset = (uint64_t) ftell(rev_file);
        uint8_t header[8];
        if (fread(header, 1, sizeof(header), rev_file) != sizeof(header)) {
            fprintf(stderr, "Truncated rev record header at byte %llu.\n",
                    (unsigned long long) offset);
            goto fail;
        }
        if (memcmp(header, REV_MAGIC, 4) != 0) {
            fprintf(stderr,
                    "Expected rev magic number at byte %llu but found %02X%02X%02X%02X.\n",
                    (unsigned long long) offset,
                    header[0], header[1], header[2], header[3]);
            goto fail;
        }
        uint32_t payload_size = (uint32_t) header[4]
            | ((uint32_t) header[5] << 8)
            | ((uint32_t) header[6] << 16)
            | ((uint32_t) header[7] << 24);
        if (payload_size > REV_MAX_PAYLOAD) {
            fprintf(stderr, "Rev record at byte %llu claims %u payload bytes; refusing.\n",
                    (unsigned long long) offset, payload_size);
            goto fail;
        }

        if (count == capacity) {
            size_t new_capacity = capacity == 0 ? 256 : capacity * 2;
            rev_record_t *grown = realloc(records, new_capacity * sizeof(rev_record_t));
            if (grown == NULL) goto fail;
            records = grown;
            capacity = new_capacity;
        }
        rev_record_t *record = &records[count];
        memset(record, 0, sizeof(*record));
        record->offset = offset;
        memcpy(record->magic, header, 4);
        memcpy(record->size_field, header + 4, 4);
        record->payload_size = payload_size;
        record->payload = malloc(payload_size == 0 ? 1 : payload_size);
        if (record->payload == NULL) goto fail;
        count++; // from here the record is owned by the array, even on failure

        if (fread(record->payload, 1, payload_size, rev_file) != payload_size
            || fread(record->checksum, 1, 32, rev_file) != 32) {
            fprintf(stderr, "Truncated rev record at byte %llu.\n",
                    (unsigned long long) offset);
            goto fail;
        }

        // A payload that does not decode is corrupt whatever its checksum
        // later says, and finding out now keeps pairing from matching on a
        // shape that was never really there.
        if (walk_payload(record->payload, record->payload_size,
                         NULL, &record->tx_count, &record->input_counts) != 0) {
            fprintf(stderr, "Rev record at byte %llu does not decode.\n",
                    (unsigned long long) offset);
            goto fail;
        }
    }

    *records_out = records;
    *count_out = count;
    return 0;

fail:
    rev_free_records(records, count);
    return 1;
}

void rev_free_records(rev_record_t *records, size_t count)
{
    if (records == NULL) return;
    for (size_t i = 0; i < count; i++) {
        free(records[i].payload);
        free(records[i].input_counts);
    }
    free(records);
}
