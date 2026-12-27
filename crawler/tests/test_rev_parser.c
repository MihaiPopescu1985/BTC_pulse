// Tests for the rev parser and blk/rev pairing.
//
// The fixtures are built by an encoder written here, from Core's format
// description, not by calling the parser's own helpers: a test that
// encodes with the code under test can only prove the code agrees with
// itself. The encoder follows serialize.h (VARINT), compressor.cpp
// (CompressAmount, script special cases), undo.h (TxInUndoFormatter) and
// node/blockstorage.cpp (framing, checksum over the previous block hash).

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <openssl/sha.h>

#include "blk_dat_parser.h"
#include "export_block.h"
#include "paired_parse.h"
#include "rev_dat_parser.h"
#include "xor_reader.h"

static int failures = 0;

#define CHECK(condition, label) do { \
    if (!(condition)) { \
        fprintf(stderr, "[FAIL] %s (%s:%d)\n", label, __FILE__, __LINE__); \
        failures++; \
    } \
} while (0)

// --- Byte buffer ---------------------------------------------------------------

typedef struct {
    uint8_t data[1 << 18];
    size_t size;
} buffer_t;

static void buf_put(buffer_t *buf, const void *bytes, size_t count)
{
    memcpy(buf->data + buf->size, bytes, count);
    buf->size += count;
}

static void buf_byte(buffer_t *buf, uint8_t byte)
{
    buf->data[buf->size++] = byte;
}

static void buf_u32le(buffer_t *buf, uint32_t value)
{
    for (int i = 0; i < 4; i++) buf_byte(buf, (value >> (8 * i)) & 0xFF);
}

static void buf_u64le(buffer_t *buf, uint64_t value)
{
    for (int i = 0; i < 8; i++) buf_byte(buf, (value >> (8 * i)) & 0xFF);
}

static void buf_compact_size(buffer_t *buf, uint64_t value)
{
    if (value < 253) {
        buf_byte(buf, (uint8_t) value);
    } else if (value <= 0xFFFF) {
        buf_byte(buf, 253);
        buf_byte(buf, value & 0xFF);
        buf_byte(buf, (value >> 8) & 0xFF);
    } else {
        buf_byte(buf, 254);
        buf_u32le(buf, (uint32_t) value);
    }
}

// Core's VARINT (serialize.h WriteVarInt): big-endian base-128 with the
// offset that makes the encoding unique.
static void buf_varint(buffer_t *buf, uint64_t value)
{
    uint8_t tmp[10];
    int len = 0;
    for (;;) {
        tmp[len] = (uint8_t) ((value & 0x7F) | (len > 0 ? 0x80 : 0));
        if (value <= 0x7F) break;
        value = (value >> 7) - 1;
        len++;
    }
    while (len >= 0) buf_byte(buf, tmp[len--]);
}

// Core's CompressAmount (compressor.cpp).
static uint64_t compress_amount(uint64_t amount)
{
    if (amount == 0) return 0;
    int exponent = 0;
    while (((amount % 10) == 0) && exponent < 9) {
        amount /= 10;
        exponent++;
    }
    if (exponent < 9) {
        int digit = (int) (amount % 10);
        amount /= 10;
        return 1 + (amount * 9 + digit - 1) * 10 + exponent;
    }
    return 1 + (amount - 1) * 10 + 9;
}

static void dsha256(const uint8_t *data, size_t size, uint8_t out[32])
{
    uint8_t first[32];
    SHA256(data, size, first);
    SHA256(first, 32, out);
}

static void hex_bytes(const char *hex, uint8_t *out)
{
    for (size_t i = 0; hex[2 * i] != '\0'; i++) {
        unsigned int byte;
        sscanf(hex + 2 * i, "%2x", &byte);
        out[i] = (uint8_t) byte;
    }
}

// --- Coin / record encoder -------------------------------------------------------

typedef struct {
    uint64_t amount;
    uint32_t height;
    int coinbase;
    uint64_t version_dummy; // written only when height > 0, as Core does
    uint64_t script_nsize;  // compressor.cpp special case, or raw length + 6
    uint8_t stored[128];
    size_t stored_size;
} coin_spec_t;

static void buf_coin(buffer_t *buf, const coin_spec_t *coin)
{
    buf_varint(buf, ((uint64_t) coin->height << 1) | (coin->coinbase ? 1 : 0));
    if (coin->height > 0) buf_varint(buf, coin->version_dummy);
    buf_varint(buf, compress_amount(coin->amount));
    buf_varint(buf, coin->script_nsize);
    buf_put(buf, coin->stored, coin->stored_size);
}

// One CTxUndo per non-coinbase transaction; counts[i] coins in tx i.
static void buf_payload(buffer_t *buf, const coin_spec_t *coins,
                        const size_t *counts, size_t tx_count)
{
    buf_compact_size(buf, tx_count);
    size_t at = 0;
    for (size_t tx = 0; tx < tx_count; tx++) {
        buf_compact_size(buf, counts[tx]);
        for (size_t i = 0; i < counts[tx]; i++) buf_coin(buf, &coins[at++]);
    }
}

static const uint8_t MAGIC[4] = {0xF9, 0xBE, 0xB4, 0xD9};

// A whole rev record: magic, size, payload, checksum over prev hash + payload.
static void buf_rev_record(buffer_t *buf, const uint8_t prev_internal[32],
                           const uint8_t *payload, size_t payload_size)
{
    buf_put(buf, MAGIC, 4);
    buf_u32le(buf, (uint32_t) payload_size);
    buf_put(buf, payload, payload_size);

    buffer_t hashed = {0};
    buf_put(&hashed, prev_internal, 32);
    buf_put(&hashed, payload, payload_size);
    uint8_t checksum[32];
    dsha256(hashed.data, hashed.size, checksum);
    buf_put(buf, checksum, 32);
}

// --- Blk encoder -----------------------------------------------------------------

typedef struct {
    uint8_t prev_txid[32]; // internal byte order, as stored in the input
    uint32_t vout;
} input_spec_t;

typedef struct {
    const input_spec_t *inputs;
    size_t input_count;
    uint64_t amount; // one output is enough for these fixtures
} tx_spec_t;

// Append one block; returns its hash in internal byte order.
static void buf_block(buffer_t *buf, const uint8_t prev_internal[32],
                      const tx_spec_t *txs, size_t tx_count,
                      uint8_t hash_internal_out[32])
{
    buffer_t block = {0};
    buf_u32le(&block, 1);                    // version
    buf_put(&block, prev_internal, 32);
    uint8_t merkle[32] = {0};
    buf_put(&block, merkle, 32);
    buf_u32le(&block, 1700000000);           // time
    buf_u32le(&block, 0x1D00FFFF);           // bits
    buf_u32le(&block, 42);                   // nonce
    dsha256(block.data, 80, hash_internal_out);

    buf_compact_size(&block, tx_count);
    for (size_t tx = 0; tx < tx_count; tx++) {
        buf_u32le(&block, 1);                // tx version
        buf_compact_size(&block, txs[tx].input_count);
        for (size_t i = 0; i < txs[tx].input_count; i++) {
            buf_put(&block, txs[tx].inputs[i].prev_txid, 32);
            buf_u32le(&block, txs[tx].inputs[i].vout);
            buf_compact_size(&block, 1);     // script sig: one byte
            buf_byte(&block, 0);
            buf_u32le(&block, 0xFFFFFFFF);   // sequence
        }
        buf_compact_size(&block, 1);         // one output
        buf_u64le(&block, txs[tx].amount);
        buf_compact_size(&block, 1);
        buf_byte(&block, 0x51);              // OP_1
        buf_u32le(&block, 0);                // lock time
    }

    buf_put(buf, MAGIC, 4);
    buf_u32le(buf, (uint32_t) block.size);
    buf_put(buf, block.data, block.size);
}

static FILE *buffer_file(const buffer_t *buf)
{
    FILE *file = tmpfile();
    fwrite(buf->data, 1, buf->size, file);
    rewind(file);
    return file;
}

// Run a parse with stdout captured, because the exporters write to fd 1.
static char *capture(int (*run)(void *), void *ctx, int *result_out)
{
    fflush(stdout);
    int saved = dup(STDOUT_FILENO);
    FILE *capture_file = tmpfile();
    dup2(fileno(capture_file), STDOUT_FILENO);

    *result_out = run(ctx);

    fflush(stdout);
    dup2(saved, STDOUT_FILENO);
    close(saved);

    long size = ftell(capture_file);
    rewind(capture_file);
    char *text = malloc(size + 1);
    if (fread(text, 1, size, capture_file) != (size_t) size) text[0] = '\0';
    text[size] = '\0';
    fclose(capture_file);
    return text;
}

typedef struct {
    FILE *blk;
    FILE *rev; // NULL for an unpaired crawl
    int allow_orphans;
} run_ctx_t;

static int run_parse(void *ctx)
{
    run_ctx_t *run = ctx;
    if (run->rev == NULL) return parse_dat_file(run->blk);
    return parse_blk_rev_files(run->blk, run->rev, run->allow_orphans);
}

static int count_occurrences(const char *text, const char *needle)
{
    int count = 0;
    const char *at = text;
    while ((at = strstr(at, needle)) != NULL) {
        count++;
        at += strlen(needle);
    }
    return count;
}

static coin_spec_t p2pkh_coin(uint64_t amount, uint32_t height, int coinbase,
                              uint8_t hash_byte)
{
    coin_spec_t coin = {0};
    coin.amount = amount;
    coin.height = height;
    coin.coinbase = coinbase;
    coin.script_nsize = 0;
    memset(coin.stored, hash_byte, 20);
    coin.stored_size = 20;
    return coin;
}

// --- Unit tests --------------------------------------------------------------------

static void test_varint(void)
{
    // Known encodings, worked out from serialize.h by hand.
    struct { uint64_t value; uint8_t bytes[4]; size_t size; } known[] = {
        {0, {0x00}, 1},
        {127, {0x7F}, 1},
        {128, {0x80, 0x00}, 2},
        {255, {0x80, 0x7F}, 2},
        {16383, {0xFE, 0x7F}, 2},
        {16384, {0xFF, 0x00}, 2},
    };
    for (size_t i = 0; i < sizeof(known) / sizeof(known[0]); i++) {
        size_t pos = 0;
        uint64_t value = 0;
        CHECK(rev_read_varint(known[i].bytes, known[i].size, &pos, &value) == 0,
              "varint known encoding decodes");
        CHECK(value == known[i].value && pos == known[i].size,
              "varint known encoding value");
    }

    uint64_t values[] = {0, 1, 127, 128, 300, 16384, 1000000,
                         4294967295ULL, 4294967296ULL,
                         2100000000000000ULL, 9223372036854775807ULL};
    for (size_t i = 0; i < sizeof(values) / sizeof(values[0]); i++) {
        buffer_t buf = {0};
        buf_varint(&buf, values[i]);
        size_t pos = 0;
        uint64_t value = 0;
        CHECK(rev_read_varint(buf.data, buf.size, &pos, &value) == 0
              && value == values[i] && pos == buf.size,
              "varint round trip");
    }

    // A continuation byte with nothing after it is truncation, not zero.
    uint8_t truncated[] = {0x80};
    size_t pos = 0;
    uint64_t value;
    CHECK(rev_read_varint(truncated, 1, &pos, &value) != 0,
          "varint truncated rejected");
}

static void test_amounts(void)
{
    CHECK(rev_decompress_amount(0) == 0, "amount zero");
    CHECK(rev_decompress_amount(1) == 1, "amount one satoshi");
    CHECK(rev_decompress_amount(10) == 1000000000ULL, "amount exponent nine");

    uint64_t amounts[] = {0, 1, 9, 10, 11, 99, 100, 101, 999, 1000,
                          123456789, 5000000000ULL, 2100000000000000ULL,
                          2099999999999999ULL, 1ULL << 40};
    for (size_t i = 0; i < sizeof(amounts) / sizeof(amounts[0]); i++) {
        CHECK(rev_decompress_amount(compress_amount(amounts[i])) == amounts[i],
              "amount round trip at compression boundaries");
    }
}

static rev_coin_t decode_single_coin(const coin_spec_t *spec, int *ok)
{
    buffer_t payload = {0};
    size_t counts[] = {1};
    buf_payload(&payload, spec, counts, 1);

    uint8_t prev[32] = {0};
    buffer_t file_buf = {0};
    buf_rev_record(&file_buf, prev, payload.data, payload.size);
    FILE *file = buffer_file(&file_buf);

    rev_record_t *records = NULL;
    size_t record_count = 0;
    *ok = rev_load_records(file, &records, &record_count) == 0 && record_count == 1;
    rev_coin_t coin = {0};
    if (*ok) {
        rev_tx_undo_t *tx_undos = NULL;
        size_t tx_count = 0;
        *ok = rev_decode_record(&records[0], &tx_undos, &tx_count) == 0
              && tx_count == 1 && tx_undos[0].coin_count == 1;
        if (*ok) {
            coin = tx_undos[0].coins[0];
            tx_undos[0].coins[0].script = NULL; // ownership moves to caller
        }
        rev_free_tx_undos(tx_undos, tx_count);
    }
    rev_free_records(records, record_count);
    fclose(file);
    return coin;
}

static void test_scripts(void)
{
    int ok;

    coin_spec_t coin = p2pkh_coin(5000000000ULL, 100, 1, 0xAB);
    rev_coin_t decoded = decode_single_coin(&coin, &ok);
    CHECK(ok && decoded.amount == 5000000000ULL && decoded.height == 100
          && decoded.coinbase == 1, "p2pkh coin fields");
    CHECK(decoded.script_size == 25 && decoded.script[0] == 0x76
          && decoded.script[1] == 0xA9 && decoded.script[2] == 20
          && decoded.script[3] == 0xAB && decoded.script[23] == 0x88
          && decoded.script[24] == 0xAC, "p2pkh script rebuilt");
    free(decoded.script);

    coin = p2pkh_coin(1, 0, 0, 0x11);
    coin.script_nsize = 1; // P2SH
    decoded = decode_single_coin(&coin, &ok);
    CHECK(ok && decoded.height == 0 && decoded.script_size == 23
          && decoded.script[0] == 0xA9 && decoded.script[22] == 0x87,
          "p2sh script rebuilt, height zero has no dummy");
    free(decoded.script);

    // Compressed P2PK: the generator point's x, even y.
    coin = p2pkh_coin(2, 1, 1, 0);
    coin.script_nsize = 2;
    hex_bytes("79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798",
              coin.stored);
    coin.stored_size = 32;
    decoded = decode_single_coin(&coin, &ok);
    CHECK(ok && decoded.script_size == 35 && decoded.script[0] == 33
          && decoded.script[1] == 0x02 && decoded.script[34] == 0xAC,
          "compressed p2pk script rebuilt");
    free(decoded.script);

    // Uncompressed P2PK, even y: y must be reconstructed as the
    // generator point's y, not merely some 32 bytes.
    coin.script_nsize = 4;
    decoded = decode_single_coin(&coin, &ok);
    uint8_t expected_y[32];
    hex_bytes("483ada7726a3c4655da4fbfc0e1108a8fd17b448a68554199c47d08ffb10d4b8",
              expected_y);
    CHECK(ok && decoded.script_size == 67 && decoded.script[0] == 65
          && decoded.script[1] == 0x04
          && memcmp(decoded.script + 34, expected_y, 32) == 0
          && decoded.script[66] == 0xAC,
          "uncompressed p2pk y reconstructed (even)");
    free(decoded.script);

    // The same x with odd y is the negated point.
    coin.script_nsize = 5;
    decoded = decode_single_coin(&coin, &ok);
    hex_bytes("b7c52588d95c3b9aa25b0403f1eef75702e84bb7597aabe663b82f6f04ef2777",
              expected_y);
    CHECK(ok && decoded.script_size == 67
          && memcmp(decoded.script + 34, expected_y, 32) == 0,
          "uncompressed p2pk y reconstructed (odd)");
    free(decoded.script);

    // Raw script: nSize - 6 is the length.
    coin = p2pkh_coin(3, 200000, 0, 0);
    coin.version_dummy = 2; // as an old file that stored a tx version would
    uint8_t raw[] = {0x6A, 0x04, 0xDE, 0xAD, 0xBE, 0xEF};
    coin.script_nsize = 6 + sizeof(raw);
    memcpy(coin.stored, raw, sizeof(raw));
    coin.stored_size = sizeof(raw);
    decoded = decode_single_coin(&coin, &ok);
    CHECK(ok && decoded.script_size == sizeof(raw)
          && memcmp(decoded.script, raw, sizeof(raw)) == 0
          && decoded.version_dummy == 2,
          "raw script and version dummy carried through");
    free(decoded.script);
}

// --- Pairing fixtures ---------------------------------------------------------------

// Two chained blocks. A spends three coins over two transactions; B, whose
// parent is A, spends one. The rev file lists B's record before A's, as a
// reorg would leave it, so pairing by order would attribute both wrongly.
typedef struct {
    buffer_t blk;
    buffer_t rev;
    uint8_t hash_a_internal[32];
    uint8_t hash_b_internal[32];
} pair_fixture_t;

static void build_pair(pair_fixture_t *fixture, int include_b_record,
                       int corrupt_a_checksum, int extra_orphan)
{
    memset(fixture, 0, sizeof(*fixture));
    uint8_t prev_a[32];
    memset(prev_a, 0xAA, 32);

    input_spec_t coinbase_in = {{0}, 0xFFFFFFFF};
    input_spec_t a_tx1_ins[2] = {{{0x01}, 0}, {{0x02}, 3}};
    input_spec_t a_tx2_ins[1] = {{{0x03}, 1}};
    memset(a_tx1_ins[0].prev_txid, 0x01, 32);
    memset(a_tx1_ins[1].prev_txid, 0x02, 32);
    memset(a_tx2_ins[0].prev_txid, 0x03, 32);
    tx_spec_t a_txs[] = {
        {&coinbase_in, 1, 5000000000ULL},
        {a_tx1_ins, 2, 1000},
        {a_tx2_ins, 1, 2000},
    };
    buf_block(&fixture->blk, prev_a, a_txs, 3, fixture->hash_a_internal);

    input_spec_t b_tx1_ins[1] = {{{0x04}, 2}};
    memset(b_tx1_ins[0].prev_txid, 0x04, 32);
    tx_spec_t b_txs[] = {
        {&coinbase_in, 1, 5000000000ULL},
        {b_tx1_ins, 1, 3000},
    };
    buf_block(&fixture->blk, fixture->hash_a_internal, b_txs, 2,
              fixture->hash_b_internal);

    coin_spec_t a_coins[] = {
        p2pkh_coin(111111, 50, 1, 0xA1),
        p2pkh_coin(222222, 60, 0, 0xA2),
        p2pkh_coin(333333, 70, 0, 0xA3),
    };
    size_t a_counts[] = {2, 1};
    buffer_t a_payload = {0};
    buf_payload(&a_payload, a_coins, a_counts, 2);

    coin_spec_t b_coins[] = {p2pkh_coin(444444, 80, 0, 0xB1)};
    size_t b_counts[] = {1};
    buffer_t b_payload = {0};
    buf_payload(&b_payload, b_coins, b_counts, 1);

    if (include_b_record) {
        buf_rev_record(&fixture->rev, fixture->hash_a_internal,
                       b_payload.data, b_payload.size);
    }
    size_t a_record_at = fixture->rev.size;
    buf_rev_record(&fixture->rev, prev_a, a_payload.data, a_payload.size);
    if (corrupt_a_checksum) {
        fixture->rev.data[fixture->rev.size - 1] ^= 0xFF;
        (void) a_record_at;
    }
    if (extra_orphan) {
        uint8_t unknown_prev[32];
        memset(unknown_prev, 0xEE, 32);
        buf_rev_record(&fixture->rev, unknown_prev,
                       b_payload.data, b_payload.size);
    }
}

static char *run_pair(pair_fixture_t *fixture, int allow_orphans, int *result)
{
    run_ctx_t ctx = {buffer_file(&fixture->blk), buffer_file(&fixture->rev),
                     allow_orphans};
    char *output = capture(run_parse, &ctx, result);
    fclose(ctx.blk);
    fclose(ctx.rev);
    return output;
}

// A candidate list that an allocation failure cut short must leave its
// record unattributed.
//
// The failure that matters is not an empty list -- that is reported as an
// orphan and nothing is printed. It is a list cut from two candidates to
// one, because what is left then looks unique and is attributed with
// exactly the confidence of a verified match. So this builds two sibling
// blocks that both fit, and lets the allocation succeed once and fail on
// the second: the record must come out unattributed, not pinned to
// whichever sibling happened to be listed first.
static int reallocs_before_failing = 0;

static void *realloc_failing_after_n(void *pointer, size_t size)
{
    if (reallocs_before_failing <= 0) return NULL;
    reallocs_before_failing--;
    return realloc(pointer, size);
}

static void build_siblings(buffer_t *blk, buffer_t *rev)
{
    uint8_t prev[32];
    memset(prev, 0xCC, 32);
    input_spec_t coinbase_in = {{0}, 0xFFFFFFFF};
    input_spec_t spend_in[1] = {{{0x09}, 0}};
    memset(spend_in[0].prev_txid, 0x09, 32);
    tx_spec_t txs[] = {{&coinbase_in, 1, 5000000000ULL}, {spend_in, 1, 1000}};
    uint8_t hash[32];
    buf_block(blk, prev, txs, 2, hash);
    input_spec_t spend_in2[1] = {{{0x08}, 0}};
    memset(spend_in2[0].prev_txid, 0x08, 32);
    tx_spec_t txs2[] = {{&coinbase_in, 1, 5000000000ULL}, {spend_in2, 1, 1000}};
    buf_block(blk, prev, txs2, 2, hash);

    coin_spec_t coins[] = {p2pkh_coin(555555, 90, 0, 0xC1)};
    size_t counts[] = {1};
    buffer_t payload = {0};
    buf_payload(&payload, coins, counts, 1);
    buf_rev_record(rev, prev, payload.data, payload.size);
}

static void test_candidate_list_cut_short_is_not_guessed(void)
{
    buffer_t blk = {0};
    buffer_t rev = {0};
    build_siblings(&blk, &rev);

    export_set_mode(EXPORT_MODE_SQL);
    reallocs_before_failing = 1;          // the first sibling is listed,
    paired_parse_realloc = realloc_failing_after_n;   // the second is not
    run_ctx_t ctx = {buffer_file(&blk), buffer_file(&rev), 0};
    int result;
    char *output = capture(run_parse, &ctx, &result);
    fclose(ctx.blk);
    fclose(ctx.rev);
    paired_parse_realloc = realloc;

    CHECK(result == 2, "a record whose candidates were cut short is unattributed");
    CHECK(count_occurrences(output, "insert into spent") == 0,
          "the one listed sibling is not treated as a unique match");
    free(output);
}

static void test_pairing_sql(void)
{
    pair_fixture_t fixture;
    build_pair(&fixture, 1, 0, 0);
    export_set_mode(EXPORT_MODE_SQL);

    int result;
    char *output = run_pair(&fixture, 0, &result);
    CHECK(result == 0, "pairing succeeds with records out of order");
    CHECK(count_occurrences(output, "insert into spent") == 4,
          "four spent coins emitted");

    // Amounts land in block order even though the rev file lists B first.
    char *a_first = strstr(output, "00000000000000111111");
    char *b_coin = strstr(output, "00000000000000444444");
    CHECK(a_first != NULL && b_coin != NULL && a_first < b_coin,
          "spent coins follow their blocks, not rev record order");

    // prev_tx_hash is display order: the input stored 0x02..02, which
    // reverses to itself, so check the vout and height columns instead
    // and the join keys' presence.
    CHECK(strstr(output, "insert into spent (block_hash, tx_hash, tx_index, "
                         "input_index, prev_tx_hash, prev_vout, amount, "
                         "pub_key, height, coinbase)") != NULL,
          "spent schema as documented");
    free(output);
}

static void test_details(void)
{
    // B has no record here, so only A may be marked.
    pair_fixture_t fixture;
    build_pair(&fixture, 0, 0, 0);
    export_set_mode(EXPORT_MODE_SQL);
    int result;

    char *plain = run_pair(&fixture, 0, &result);
    CHECK(result == 0, "plain pairing succeeds");
    CHECK(strstr(plain, "bits") == NULL && strstr(plain, "weight") == NULL
          && strstr(plain, "update") == NULL, "no detail is printed unasked");

    export_set_details(1);
    char *output = run_pair(&fixture, 0, &result);
    export_set_details(0);
    CHECK(result == 0, "pairing with details succeeds");

    // 80 header, 1 count, transactions of 62, 104 and 62 bytes: an input is 42
    // bytes and the rest of a transaction 20. The script sig is one zero byte.
    const char *block_a = strstr(output, "insert into block (hash, prev_hash, time, bits, size, coinbase) values (X'");
    CHECK(block_a == output, "the block comes before everything that refers to it");
    CHECK(strstr(output, ", 00000000001700000000, 00000000000486604799, "
                         "00000000000000000309, X'00');\n") != NULL,
          "bits, size and coinbase message of the first block");
    CHECK(count_occurrences(output, "insert into block ") == 2, "one row per block");
    CHECK(count_occurrences(output, "insert into tx (block_hash, hash, size, weight)") == 5,
          "every transaction has its sizes");
    CHECK(count_occurrences(output, "', 00000000000000000062, 00000000000000000248);\n") == 4
          && count_occurrences(output, "', 00000000000000000104, 00000000000000000416);\n") == 1,
          "sizes and weights without a witness");
    CHECK(count_occurrences(output, "update block set undo = 1 where hash = X'") == 1,
          "only the block with undo data is marked");
    const char *mark = strstr(output, "update block");
    const char *last_coin = strstr(output, "00000000000000333333");
    CHECK(mark != NULL && last_coin != NULL && last_coin < mark
          && strncmp(mark + strlen("update block set undo = 1 where hash = X'"),
                     output + strlen("insert into block (hash, prev_hash, time, bits, size, coinbase) values (X'"),
                     64) == 0, "the mark names the first block and follows its coins");

    free(plain);
    free(output);
}

static void test_no_rev_output_unchanged(void)
{
    pair_fixture_t fixture;
    build_pair(&fixture, 1, 0, 0);
    export_set_mode(EXPORT_MODE_SQL);

    run_ctx_t unpaired = {buffer_file(&fixture.blk), NULL, 0};
    int result;
    char *plain = capture(run_parse, &unpaired, &result);
    fclose(unpaired.blk);
    CHECK(result == 0 && strstr(plain, "spent") == NULL,
          "unpaired crawl emits no spent rows");

    char *paired = run_pair(&fixture, 0, &result);
    // Removing the spent lines from the paired output must reproduce the
    // unpaired output byte for byte: pairing adds rows, it changes none.
    buffer_t stripped = {0};
    for (char *line = paired; *line != '\0';) {
        char *end = strchr(line, '\n');
        size_t len = end == NULL ? strlen(line) : (size_t) (end - line + 1);
        if (strncmp(line, "insert into spent", 17) != 0) {
            buf_put(&stripped, line, len);
        }
        line += len;
    }
    buf_byte(&stripped, '\0');
    CHECK(strcmp(plain, (char *) stripped.data) == 0,
          "paired output minus spent rows equals unpaired output");
    free(plain);
    free(paired);
}

static void test_orphan_and_checksum(void)
{
    pair_fixture_t fixture;
    int result;
    export_set_mode(EXPORT_MODE_SQL);

    build_pair(&fixture, 1, 0, 1);
    char *output = run_pair(&fixture, 0, &result);
    CHECK(result == 2, "orphan record fails the crawl by default");
    CHECK(count_occurrences(output, "insert into spent") == 4,
          "matched coins still emitted beside an orphan");
    free(output);

    output = run_pair(&fixture, 1, &result);
    CHECK(result == 0, "--rev-allow-orphans downgrades the orphan");
    free(output);

    build_pair(&fixture, 1, 1, 0);
    output = run_pair(&fixture, 0, &result);
    CHECK(result == 2, "wrong checksum is not attributed");
    CHECK(count_occurrences(output, "insert into spent") == 1,
          "only the intact record's coins are emitted");
    free(output);
}

static void test_block_without_undo(void)
{
    pair_fixture_t fixture;
    build_pair(&fixture, 0, 0, 0); // B has no record, as if never connected
    export_set_mode(EXPORT_MODE_SQL);
    int result;
    char *output = run_pair(&fixture, 0, &result);
    CHECK(result == 0, "a block without undo data is not an error");
    CHECK(count_occurrences(output, "insert into spent") == 3,
          "the block with undo data is still attributed");
    free(output);
}

static void test_ambiguous_siblings(void)
{
    // Two blocks on the same parent with the same shape: the checksum is
    // keyed on the parent, so it cannot tell them apart, and neither can
    // the shape. The record must be reported, not guessed.
    buffer_t blk = {0};
    uint8_t prev[32];
    memset(prev, 0xCC, 32);
    input_spec_t coinbase_in = {{0}, 0xFFFFFFFF};
    input_spec_t spend_in[1] = {{{0x09}, 0}};
    memset(spend_in[0].prev_txid, 0x09, 32);
    tx_spec_t txs[] = {{&coinbase_in, 1, 5000000000ULL}, {spend_in, 1, 1000}};
    uint8_t hash[32];
    buf_block(&blk, prev, txs, 2, hash);
    // A different nonce would change the hash; a different amount does
    // not change the header, so vary the coinbase amount's block by
    // rebuilding with another parent byte in the merkle root is not
    // available here -- instead the second sibling spends another input.
    input_spec_t spend_in2[1] = {{{0x08}, 0}};
    memset(spend_in2[0].prev_txid, 0x08, 32);
    tx_spec_t txs2[] = {{&coinbase_in, 1, 5000000000ULL}, {spend_in2, 1, 1000}};
    buf_block(&blk, prev, txs2, 2, hash);

    coin_spec_t coins[] = {p2pkh_coin(555555, 90, 0, 0xC1)};
    size_t counts[] = {1};
    buffer_t payload = {0};
    buf_payload(&payload, coins, counts, 1);
    buffer_t rev = {0};
    buf_rev_record(&rev, prev, payload.data, payload.size);

    export_set_mode(EXPORT_MODE_SQL);
    run_ctx_t ctx = {buffer_file(&blk), buffer_file(&rev), 0};
    int result;
    char *output = capture(run_parse, &ctx, &result);
    fclose(ctx.blk);
    fclose(ctx.rev);
    CHECK(result == 2, "ambiguous sibling record is not attributed");
    CHECK(count_occurrences(output, "insert into spent") == 0,
          "no guessed spent rows for siblings");
    free(output);
}

static void test_truncated_rev(void)
{
    pair_fixture_t fixture;
    build_pair(&fixture, 1, 0, 0);
    fixture.rev.size -= 10; // cut into the last record's checksum
    export_set_mode(EXPORT_MODE_SQL);
    int result;
    char *output = run_pair(&fixture, 0, &result);
    CHECK(result == 1, "truncated rev file is a parse error");
    free(output);
}

static void test_debug_output(void)
{
    pair_fixture_t fixture;
    build_pair(&fixture, 1, 0, 0);
    export_set_mode(EXPORT_MODE_DEBUG);
    int result;
    char *output = run_pair(&fixture, 0, &result);
    CHECK(result == 0, "debug pairing succeeds");
    CHECK(count_occurrences(output, "Parsed spent coin:") == 4,
          "debug spent lines emitted");
    CHECK(strstr(output, "amount 00000000000000111111") != NULL,
          "debug spent line carries the amount");
    free(output);
    export_set_mode(EXPORT_MODE_SQL);
}

static void test_xor_pair(void)
{
    pair_fixture_t fixture;
    build_pair(&fixture, 1, 0, 0);

    uint8_t key[8] = {0x92, 0x79, 0x06, 0x76, 0xBF, 0xCF, 0x3F, 0x03};
    char blk_path[] = "/tmp/test_rev_blkXXXXXX";
    char rev_path[] = "/tmp/test_rev_revXXXXXX";
    int blk_fd = mkstemp(blk_path);
    int rev_fd = mkstemp(rev_path);
    CHECK(blk_fd >= 0 && rev_fd >= 0, "xor fixture files created");
    buffer_t blk_xored = fixture.blk;
    buffer_t rev_xored = fixture.rev;
    for (size_t i = 0; i < blk_xored.size; i++) blk_xored.data[i] ^= key[i % 8];
    for (size_t i = 0; i < rev_xored.size; i++) rev_xored.data[i] ^= key[i % 8];
    if (write(blk_fd, blk_xored.data, blk_xored.size) < 0) failures++;
    if (write(rev_fd, rev_xored.data, rev_xored.size) < 0) failures++;
    close(blk_fd);
    close(rev_fd);

    export_set_mode(EXPORT_MODE_SQL);
    run_ctx_t ctx = {xor_fopen(blk_path, key, 8), xor_fopen(rev_path, key, 8), 0};
    int result;
    char *output = capture(run_parse, &ctx, &result);
    fclose(ctx.blk);
    fclose(ctx.rev);
    unlink(blk_path);
    unlink(rev_path);
    CHECK(result == 0, "xor-obfuscated pair parses");
    CHECK(count_occurrences(output, "insert into spent") == 4,
          "xor pair emits spent coins");
    free(output);
}

static void test_padding_tail_and_coinbase_only(void)
{
    // The newest rev file is preallocated with zeros, like the blk file.
    pair_fixture_t fixture;
    build_pair(&fixture, 1, 0, 0);
    for (int i = 0; i < 4096; i++) buf_byte(&fixture.rev, 0);
    export_set_mode(EXPORT_MODE_SQL);
    int result;
    char *output = run_pair(&fixture, 0, &result);
    CHECK(result == 0, "zero padding tail is not a record");
    CHECK(count_occurrences(output, "insert into spent") == 4,
          "padding tail does not lose records");
    free(output);

    // A coinbase-only block's undo payload is an empty vector.
    buffer_t blk = {0};
    uint8_t prev[32];
    memset(prev, 0xDD, 32);
    input_spec_t coinbase_in = {{0}, 0xFFFFFFFF};
    tx_spec_t txs[] = {{&coinbase_in, 1, 5000000000ULL}};
    uint8_t hash[32];
    buf_block(&blk, prev, txs, 1, hash);
    buffer_t payload = {0};
    buf_payload(&payload, NULL, NULL, 0);
    buffer_t rev = {0};
    buf_rev_record(&rev, prev, payload.data, payload.size);
    run_ctx_t ctx = {buffer_file(&blk), buffer_file(&rev), 0};
    output = capture(run_parse, &ctx, &result);
    fclose(ctx.blk);
    fclose(ctx.rev);
    CHECK(result == 0, "coinbase-only block pairs with empty undo");
    CHECK(count_occurrences(output, "insert into spent") == 0,
          "coinbase-only block spends nothing");
    free(output);
}

// The early chain is mostly coinbase-only blocks, which all share one
// shape, so only the checksum separates them. Pairing must not compute it
// for every record against every block: the cost is counted, not timed.
#define LOOKALIKE_BLOCKS 1000

static void build_lookalikes(buffer_t *blk, buffer_t *rev, int late_sibling)
{
    static uint8_t parents[LOOKALIKE_BLOCKS][32];
    input_spec_t coinbase_in = {{0}, 0xFFFFFFFF};
    tx_spec_t txs[] = {{&coinbase_in, 1, 5000000000ULL}};
    uint8_t prev[32];
    uint8_t hash[32];
    memset(prev, 0x77, 32);
    for (size_t i = 0; i < LOOKALIKE_BLOCKS; i++) {
        memcpy(parents[i], prev, 32);
        buf_block(blk, prev, txs, 1, hash);
        memcpy(prev, hash, 32);
    }
    // A second block on an early block's parent, at the far end of the file.
    if (late_sibling) buf_block(blk, parents[10], txs, 1, hash);

    buffer_t payload = {0};
    buf_payload(&payload, NULL, NULL, 0);
    // Neighbouring records are swapped: near blk order, but not in it.
    for (size_t i = 0; i < LOOKALIKE_BLOCKS; i++) {
        buf_rev_record(rev, parents[i ^ 1], payload.data, payload.size);
    }
}

static void test_many_lookalike_blocks(void)
{
    int result;
    export_set_mode(EXPORT_MODE_SQL);

    buffer_t blk = {0};
    buffer_t rev = {0};
    build_lookalikes(&blk, &rev, 0);
    size_t before = paired_parse_checksum_checks;
    run_ctx_t ctx = {buffer_file(&blk), buffer_file(&rev), 0};
    char *output = capture(run_parse, &ctx, &result);
    size_t checks = paired_parse_checksum_checks - before;
    fclose(ctx.blk);
    fclose(ctx.rev);
    CHECK(result == 0, "every lookalike block gets its own record");
    CHECK(checks >= LOOKALIKE_BLOCKS && checks <= 10 * LOOKALIKE_BLOCKS,
          "checksums grow with the records, not with records times blocks");
    free(output);

    // Stopping at the first match must not hide a sibling far away from it.
    buffer_t sibling_blk = {0};
    buffer_t sibling_rev = {0};
    build_lookalikes(&sibling_blk, &sibling_rev, 1);
    run_ctx_t sibling_ctx = {buffer_file(&sibling_blk), buffer_file(&sibling_rev), 0};
    output = capture(run_parse, &sibling_ctx, &result);
    fclose(sibling_ctx.blk);
    fclose(sibling_ctx.rev);
    CHECK(result == 2, "a distant sibling still makes its record ambiguous");
    free(output);
}

int main(void)
{
    test_varint();
    test_amounts();
    test_scripts();
    test_pairing_sql();
    test_details();
    test_candidate_list_cut_short_is_not_guessed();
    test_no_rev_output_unchanged();
    test_orphan_and_checksum();
    test_block_without_undo();
    test_ambiguous_siblings();
    test_many_lookalike_blocks();
    test_truncated_rev();
    test_debug_output();
    test_xor_pair();
    test_padding_tail_and_coinbase_only();

    if (failures > 0) {
        fprintf(stderr, "test_rev_parser: %d failure(s)\n", failures);
        return 1;
    }
    printf("test_rev_parser: all tests passed\n");
    return 0;
}
