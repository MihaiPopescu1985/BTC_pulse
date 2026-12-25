// Version 2


#include <string.h>
#include <stdlib.h>
#include <openssl/sha.h>
#include <stdbool.h>

#include "blk_dat_parser.h"
#include "export_block.h"

#if defined(__GLIBC__)
#define NEXT_TOKEN getc_unlocked(dat_file)
#else
#define NEXT_TOKEN getc(dat_file)
#endif
#define uchar_p unsigned char *


// Block header
const uint8_t HEADER_MAX_SIZE = 80;
static uint8_t BLOCK_HEADER[80];
static uint8_t HEADER_INDEX = 0;
static unsigned char BLOCK_HASH[SHA256_DIGEST_LENGTH];

static uint8_t BLOCK_MAGIC_NUMBER[4] = {0xF9, 0xBE, 0xB4, 0xD9};

// Block transaction count
static uint64_t TRANSACTION_COUNT;

// Block transactions
static uint8_t *TRANSACTION = NULL;
static unsigned char TX_HASH[SHA256_DIGEST_LENGTH];

static size_t TX_SIZE = 0;
static size_t TX_CAP = 0;
// Bytes the hash leaves out: the marker, the flag and the witness itself.
static uint64_t TX_WITNESS_SIZE = 0;

static uint64_t TX_IN_COUNT = 0;

static uint64_t SCRIPT_SIG_SIZE = 0;

static uint64_t TX_OUT_COUNT = 0;

static uint64_t PUB_KEY_SIZE = 0;

// Observer state. PREV_HASH_INTERNAL is the header's own byte order; the
// exporter reverses it for display, but the undo checksum is computed
// over the internal order, so the observer is handed the raw bytes.
static const blk_observer_t *OBSERVER = NULL;
static uint8_t PREV_HASH_INTERNAL[32];
static uint64_t CURRENT_TX_INDEX = 0;
static uint64_t CURRENT_INPUT_INDEX = 0;
static uint8_t CURRENT_PREV_TXID[32];

void blk_set_observer(const blk_observer_t *observer)
{
    OBSERVER = observer;
}


// Set by the first read that comes back short, and cleared per file. Every
// caller of a read stops on it: a parser that carries on past the end takes
// whatever its buffers held for counts, and a count can be 2^64.
static bool INPUT_ENDED = false;

// The largest single field Core will read (MAX_SIZE in serialize.h). A size
// above it is corrupt data, not a script worth allocating for.
static const uint64_t FIELD_MAX_SIZE = 0x02000000;

// Helper functions
static int read_exact(void *out, size_t count, FILE *dat_file)
{
    if (fread(out, 1, count, dat_file) == count) return 0;
    INPUT_ENDED = true;
    return 1;
}

void reset()
{
    if (TRANSACTION != NULL) { free(TRANSACTION); TRANSACTION = NULL; }
    TX_CAP = 0;
    TX_SIZE = 0;
}

uint16_t to_big_endian_16(uint8_t first, uint8_t second)
{
    uint16_t result = (uint16_t) first;
    result = result | ((uint16_t) second << 8);

    return result;
}

uint32_t to_big_endian_32(uint8_t first, uint8_t second, uint8_t third, uint8_t fourth)
{
    uint32_t result = (uint32_t) first;
    result = result | ((uint32_t) second << 8);
    result = result | ((uint32_t) third << 16);
    result = result | ((uint32_t) fourth << 24);

    return result;
}

uint64_t to_big_endian_64(uint8_t first, uint8_t second, uint8_t third, uint8_t fourth,
                            uint8_t fifth, uint8_t sixth, uint8_t seventh, uint8_t eigth)
{
    uint64_t result = (uint64_t) first;
    result = result | ((uint64_t) second << 8);
    result = result | ((uint64_t) third << 16);
    result = result | ((uint64_t) fourth << 24);
    result = result | ((uint64_t) fifth << 32);
    result = result | ((uint64_t) sixth << 40);
    result = result | ((uint64_t) seventh << 48);
    result = result | ((uint64_t) eigth << 56);

    return result;
}

// Returns 0 when the file ends inside the number, with INPUT_ENDED set.
uint64_t get_compact_size(FILE *dat_file)
{
    int first = NEXT_TOKEN;
    if (first == EOF)
    {
        INPUT_ENDED = true;
        return 0;
    }
    if (first < 253) return (uint64_t) first;

    uint8_t bytes[8] = {0};
    size_t count = first == 253 ? 2 : first == 254 ? 4 : 8;
    if (read_exact(bytes, count, dat_file) != 0) return 0;

    return to_big_endian_64(bytes[0], bytes[1], bytes[2], bytes[3], bytes[4],
                            bytes[5], bytes[6], bytes[7]);
}

int reverse_compact_size(uint64_t size)
{
    int amount = 0;
    if (size < 253) amount = 1;
    else if (size < 65536) amount = 3;
    else if (size < 4294967296) amount = 5;
    else amount = 9;
    
    return amount;
}

void get_double_sha256(uchar_p data, size_t data_len, uchar_p out_hash) {
    unsigned char hash[SHA256_DIGEST_LENGTH];
    SHA256(data, data_len, hash);
    SHA256(hash, SHA256_DIGEST_LENGTH, out_hash);

    // Reverse the final hash (as in your original code)
    for (int i = 0; i < 16; i++) {
        unsigned char temp = out_hash[i];
        out_hash[i] = out_hash[31 - i];
        out_hash[31 - i] = temp;
    }
}

int resize_transaction(size_t amount)
{
    if (amount > FIELD_MAX_SIZE)
    {
        fprintf(stderr, "A field of %zu bytes is larger than any block holds.\n", amount);
        return 1;
    }

    size_t needed = TX_SIZE + amount;
    if (needed <= TX_CAP) return 0;

    size_t new_cap = TX_CAP == 0 ? 256 : TX_CAP;
    while (new_cap < needed) {
        new_cap *= 2;
    }

    uint8_t *new_transaction =
        (uint8_t *) realloc(TRANSACTION, new_cap * sizeof(uint8_t));

    if (new_transaction == NULL)
    {
        fprintf(stderr, "Failed to resize TRANSACTION");
        return 1;
    }

    TRANSACTION = new_transaction;
    TX_CAP = new_cap;
    return 0;
}

void set_block_hash()
{
    get_double_sha256(BLOCK_HEADER, HEADER_INDEX, BLOCK_HASH);
}

// Header
int parse_magic_bytes(FILE *dat_file)
{
    for (int i = 0; i < 4; i++)
    {
        uint8_t token = (uint8_t) NEXT_TOKEN;
        if (token != BLOCK_MAGIC_NUMBER[i])
        {
            fprintf(stderr,
                    "Expected %02X byte but found %02X as block magic number.\n",
                    BLOCK_MAGIC_NUMBER[i],
                    token);
            fprintf(stderr, "At byte %ld\n", ftell(dat_file));
            return 1;
        }
    }
    export_magic_number(BLOCK_MAGIC_NUMBER);
    return 0;
}

void parse_block_size(FILE *dat_file)
{
    uint8_t bytes[4] = {0};
    if (read_exact(bytes, 4, dat_file) != 0) return;

    export_block_size(bytes);
}

void parse_header_version(FILE *dat_file)
{
    uint8_t block_version[4] = {0, 0, 0, 0};
    if (read_exact(block_version, 4, dat_file) != 0) return;

    memcpy(BLOCK_HEADER, block_version, sizeof(block_version));
    HEADER_INDEX += 4;

    export_header_version(block_version);
}

void parse_prev_hash(FILE *dat_file)
{
    uint8_t prev_block[32] = {0};
    if (read_exact(prev_block, 32, dat_file) != 0) return;

    memcpy(BLOCK_HEADER + HEADER_INDEX, prev_block, 32);
    HEADER_INDEX += 32;
    memcpy(PREV_HASH_INTERNAL, prev_block, 32);

    export_prev_hash(prev_block);
}

void parse_merkle_root(FILE *dat_file)
{
    uint8_t merkle_root[32] = {0};
    if (read_exact(merkle_root, 32, dat_file) != 0) return;

    memcpy(BLOCK_HEADER + HEADER_INDEX, merkle_root, 32);
    HEADER_INDEX += 32;

    export_merkle_root(merkle_root);
}

void parse_header_timestamp(FILE *dat_file)
{
    uint8_t block_time[4] = {0};
    if (read_exact(block_time, 4, dat_file) != 0) return;

    memcpy(BLOCK_HEADER + HEADER_INDEX, block_time, 4);
    HEADER_INDEX += 4;

    export_block_time(block_time);
}

void parse_nbytes(FILE *dat_file)
{
    uint8_t block_bits[4] = {0};
    if (read_exact(block_bits, 4, dat_file) != 0) return;

    memcpy(BLOCK_HEADER + HEADER_INDEX, block_bits, 4);
    HEADER_INDEX += 4;

    export_nbytes(block_bits);
}

void parse_nonce(FILE *dat_file)
{
    uint8_t nonce[4] = {0};
    if (read_exact(nonce, 4, dat_file) != 0) return;

    memcpy(BLOCK_HEADER + HEADER_INDEX, nonce, 4);
    HEADER_INDEX += 4;

    export_nonce(nonce);
}

int parse_header(FILE *dat_file)
{
    HEADER_INDEX = 0;

    int result = parse_magic_bytes(dat_file);
    if (result != 0) return result;

    parse_block_size(dat_file);

    // Save the current index
    uint64_t position = (uint64_t) ftell(dat_file);

    parse_header_version(dat_file);
    parse_prev_hash(dat_file);
    parse_merkle_root(dat_file);
    parse_header_timestamp(dat_file);
    parse_nbytes(dat_file);
    parse_nonce(dat_file);
    if (INPUT_ENDED) return 1;

    set_block_hash();
    export_block_hash(BLOCK_HASH);
    if (OBSERVER != NULL && OBSERVER->block_begin != NULL) {
        OBSERVER->block_begin(OBSERVER->ctx, BLOCK_HASH, PREV_HASH_INTERNAL);
    }

    // Verify the header parsing
    position += HEADER_MAX_SIZE;
    uint64_t new_position = (uint64_t) ftell(dat_file);

    if (position != new_position)
    {
        fprintf(stderr,
                "Expected header size %lu but %lu.\n",
                position,
                new_position);
        return 1;
    }
    return 0;
}

// Transactions
void parse_transaction_count(FILE *dat_file)
{
    TRANSACTION_COUNT = get_compact_size(dat_file);
    export_transaction_count(TRANSACTION_COUNT);
}

int parse_tx_version(FILE *dat_file)
{
    TX_SIZE = 0;
    TX_WITNESS_SIZE = 0;
    int result = resize_transaction((size_t) 4);
    if (result != 0) return result;

    if (read_exact(TRANSACTION, 4, dat_file) != 0) return 1;
    TX_SIZE += 4;

    export_tx_version(TRANSACTION);
    return 0;
}

int parse_input_count(FILE *dat_file, bool *is_witness)
{
    TX_IN_COUNT = get_compact_size(dat_file);
    if (INPUT_ENDED) return 1;
    if (TX_IN_COUNT == (uint64_t) 0) // we found the marker
    {
        *is_witness = true;
        TX_WITNESS_SIZE = 2;
        export_flag((uint8_t) NEXT_TOKEN);

        TX_IN_COUNT = get_compact_size(dat_file);
        if (INPUT_ENDED) return 1;
    }

    export_tx_in_count(TX_IN_COUNT);
    size_t amount = (size_t) reverse_compact_size(TX_IN_COUNT);

    int result = resize_transaction(amount);
    if (result != 0) return result;
    
    fseek(dat_file, -amount, SEEK_CUR); // go back

    if (read_exact(TRANSACTION + TX_SIZE, amount, dat_file) != 0) return 1;
    TX_SIZE += amount;

    return 0;
}

int parse_input_txid(FILE *dat_file)
{
    int result = resize_transaction((size_t) 32);
    if (result != 0) return result;

    uint8_t *tx_id = TRANSACTION + TX_SIZE;
    if (read_exact(tx_id, 32, dat_file) != 0) return 1;
    TX_SIZE += 32;
    memcpy(CURRENT_PREV_TXID, tx_id, 32);

    export_tx_id(tx_id);
    return 0;
}

int parse_input_vout(FILE *dat_file)
{
    int result = resize_transaction((size_t) 4);
    if (result != 0) return result;

    uint8_t *v_out = TRANSACTION + TX_SIZE;
    if (read_exact(v_out, 4, dat_file) != 0) return 1;
    TX_SIZE += 4;

    export_input_vout(v_out);
    if (OBSERVER != NULL && OBSERVER->tx_input != NULL) {
        uint32_t prev_vout = (uint32_t) v_out[0]
            | ((uint32_t) v_out[1] << 8)
            | ((uint32_t) v_out[2] << 16)
            | ((uint32_t) v_out[3] << 24);
        OBSERVER->tx_input(OBSERVER->ctx, CURRENT_TX_INDEX, CURRENT_INPUT_INDEX,
                           CURRENT_PREV_TXID, prev_vout);
    }
    return 0;
}

int parse_scriptsig_size(FILE *dat_file)
{
    SCRIPT_SIG_SIZE = get_compact_size(dat_file);
    if (INPUT_ENDED) return 1;

    export_script_sig_size(SCRIPT_SIG_SIZE);
    size_t amount = (size_t) reverse_compact_size(SCRIPT_SIG_SIZE);

    int result = resize_transaction((size_t) amount);
    if (result != 0) return result;

    fseek(dat_file, -amount, SEEK_CUR); // go back

    if (read_exact(TRANSACTION + TX_SIZE, amount, dat_file) != 0) return 1;
    TX_SIZE += amount;

    return 0;
}

int parse_scriptsig(FILE *dat_file)
{
    int result = resize_transaction((size_t) SCRIPT_SIG_SIZE);
    if (result != 0) return result;

    uint8_t *script_sig = TRANSACTION + TX_SIZE;
    if (read_exact(script_sig, SCRIPT_SIG_SIZE, dat_file) != 0) return 1;
    TX_SIZE += SCRIPT_SIG_SIZE;

    export_script_sig(script_sig);
    return 0;
}

int parse_input_sequence(FILE *dat_file)
{
    int result = resize_transaction((size_t) 4);
    if (result != 0) return result;

    uint8_t *in_seq = TRANSACTION + TX_SIZE;
    if (read_exact(in_seq, 4, dat_file) != 0) return 1;
    TX_SIZE += 4;

    export_tx_in_sequence(in_seq);
    return 0;
}

int parse_out_count(FILE *dat_file)
{
    TX_OUT_COUNT = get_compact_size(dat_file);
    if (INPUT_ENDED) return 1;
    export_tx_out_count(TX_OUT_COUNT);

    size_t amount = (size_t) reverse_compact_size(TX_OUT_COUNT);
    int result = resize_transaction((size_t) amount);
    if (result != 0) return result;

    fseek(dat_file, -amount, SEEK_CUR); // go back

    if (read_exact(TRANSACTION + TX_SIZE, amount, dat_file) != 0) return 1;
    TX_SIZE += amount;

    return 0;
}

int parse_amount(FILE *dat_file)
{
    int result = resize_transaction((size_t) 8);
    if (result != 0) return result;

    uint8_t *raw_amount = TRANSACTION + TX_SIZE;
    if (read_exact(raw_amount, 8, dat_file) != 0) return 1;
    TX_SIZE += 8;

    export_amount(raw_amount);
    return 0;
}

int parse_pubkey_size(FILE *dat_file)
{
    PUB_KEY_SIZE = get_compact_size(dat_file);
    if (INPUT_ENDED) return 1;
    export_pub_key_size(PUB_KEY_SIZE);

    size_t amount = (size_t) reverse_compact_size(PUB_KEY_SIZE);
    int result = resize_transaction(amount);
    if (result != 0) return result;

    fseek(dat_file, -amount, SEEK_CUR); // go back
    
    if (read_exact(TRANSACTION + TX_SIZE, amount, dat_file) != 0) return 1;
    TX_SIZE += amount;

    return 0;
}

int parse_script_pubkey(FILE *dat_file)
{
    int result = resize_transaction((size_t) PUB_KEY_SIZE);
    if (result != 0) return result;

    uint8_t *script_pub_key = TRANSACTION + TX_SIZE;
    if (read_exact(script_pub_key, PUB_KEY_SIZE, dat_file) != 0) return 1;
    TX_SIZE += PUB_KEY_SIZE;

    export_script_pub_key(script_pub_key);
    return 0;
}

int parse_witness(FILE *dat_file)
{
    for (size_t in = 0; in < TX_IN_COUNT; in++)
    {
        uint64_t stack_items = get_compact_size(dat_file);
        if (INPUT_ENDED) return 1;
        export_stack_items_count(stack_items);

        uint64_t w_size = 0;
        uint64_t w_cap = reverse_compact_size(stack_items);

        fseek(dat_file, -w_cap, SEEK_CUR); // go back
        uint8_t *witness = (uint8_t *) malloc(w_cap * sizeof(uint8_t));
        if (witness == NULL) return 1;

        if (read_exact(witness, w_cap, dat_file) != 0) goto fail;
        w_size += w_cap;

        for (size_t item = 0; item < stack_items; item++)
        {
            uint64_t size = get_compact_size(dat_file);
            if (INPUT_ENDED) goto fail;
            if (size > FIELD_MAX_SIZE)
            {
                fprintf(stderr, "A witness item of %llu bytes is larger than any block holds.\n",
                        (unsigned long long) size);
                goto fail;
            }
            size_t amount = (size_t) reverse_compact_size(size);

            w_cap += size;
            w_cap += (uint64_t) amount;

            uint8_t *new_array = (uint8_t *) realloc(witness, w_cap * (size_t) sizeof(uint8_t));
            if (new_array == NULL) goto fail;
            witness = new_array;

            fseek(dat_file, -amount, SEEK_CUR);

            if (read_exact(witness + w_size, amount, dat_file) != 0) goto fail;
            w_size += amount;

            export_stack_item_size(size);
            uint8_t *to_stack = witness + w_size;
            if (read_exact(to_stack, size, dat_file) != 0) goto fail;
            w_size += size;

            export_to_stack(to_stack);
        }
        export_witness(witness, w_cap);
        TX_WITNESS_SIZE += w_cap;
        free(witness);
        continue;

fail:
        free(witness);
        return 1;
    }
    return 0;
}

int parse_lock_time(FILE *dat_file)
{
    int result = resize_transaction((size_t) 4);
    if (result != 0) return result;

    uint8_t *lock_time = TRANSACTION + TX_SIZE;
    if (read_exact(lock_time, 4, dat_file) != 0) return 1;
    TX_SIZE += 4;

    export_lock_time(lock_time);
    return 0;
}

int parse_transactions(FILE *dat_file)
{
    for (uint64_t tx = 0; tx < TRANSACTION_COUNT; ++tx)
    {
        CURRENT_TX_INDEX = tx;
        int result = parse_tx_version(dat_file);
        if (result != 0) return result;

        bool is_witness = false;

        result = parse_input_count(dat_file, &is_witness);
        if (result != 0) return result;

        if (OBSERVER != NULL && OBSERVER->tx_begin != NULL) {
            OBSERVER->tx_begin(OBSERVER->ctx, tx, TX_IN_COUNT);
        }

        for (uint64_t tx_in = 0; tx_in < TX_IN_COUNT; ++tx_in)
        {
            CURRENT_INPUT_INDEX = tx_in;
            result = parse_input_txid(dat_file);
            if (result != 0) return result;

            result = parse_input_vout(dat_file);
            if (result != 0) return result;
            
            result = parse_scriptsig_size(dat_file);
            if (result != 0) return result;

            result = parse_scriptsig(dat_file);
            if (result != 0) return result;

            result = parse_input_sequence(dat_file);
            if (result != 0) return result;
        }
        
        result = parse_out_count(dat_file);
        if (result != 0) return result;

        for (uint64_t tx_out = 0; tx_out < TX_OUT_COUNT; ++tx_out)
        {
            result = parse_amount(dat_file);
            if (result != 0) return result;
            
            result = parse_pubkey_size(dat_file);
            if (result != 0) return result;

            result = parse_script_pubkey(dat_file);
            if (result != 0) return result;
        }

        if (is_witness) {
            result = parse_witness(dat_file);
            if (result != 0) return result;
        }

        result = parse_lock_time(dat_file);
        if (result != 0) return result;

        get_double_sha256((uchar_p) TRANSACTION, TX_SIZE, TX_HASH);

        // BIP 141: every byte weighs four units, and a witness byte one.
        export_tx_size(TX_SIZE + TX_WITNESS_SIZE, 4 * (uint64_t) TX_SIZE + TX_WITNESS_SIZE);
        export_tx_hash(TX_HASH);
        if (OBSERVER != NULL && OBSERVER->tx_end != NULL) {
            OBSERVER->tx_end(OBSERVER->ctx, tx, TX_HASH);
        }
    }
    if (OBSERVER != NULL && OBSERVER->block_end != NULL) {
        OBSERVER->block_end(OBSERVER->ctx, TRANSACTION_COUNT);
    }
    return 0;
}

// Returns true if the next 4 bytes are the block magic number. Does not
// consume anything: the file position is restored before returning.
static bool next_is_magic(FILE *dat_file)
{
    uint8_t peek[4];
    long pos = ftell(dat_file);
    size_t n = fread(peek, 1, 4, dat_file);
    fseek(dat_file, pos, SEEK_SET);

    return n == 4 && memcmp(peek, BLOCK_MAGIC_NUMBER, 4) == 0;
}

// Returns true if everything from the current position to EOF repeats with a
// period of 8 bytes. Bitcoin Core preallocates blk*.dat files with zeros, so
// the unused tail of the newest file is zero padding. Plain zeros have period 8,
// and zeros XOR-ed with Core's 8-byte obfuscation key (applied by xor_reader)
// still have period 8. Real block data or a truncated block does not. The file
// position is restored before returning.
static bool rest_is_padding(FILE *dat_file)
{
    long pos = ftell(dat_file);
    uint8_t first[8];
    size_t head = fread(first, 1, 8, dat_file);
    // Fewer than 8 bytes left is not padding: Core's preallocated tail is far
    // larger than one period, and a short leftover tail says the file is
    // truncated. Treating it as padding would hide that error.
    bool padding = head == sizeof(first);

    if (padding)
    {
        uint8_t buffer[64 * 1024];
        uint64_t offset = head;   // bytes checked so far, relative to pos
        size_t n;
        while (padding && (n = fread(buffer, 1, sizeof(buffer), dat_file)) > 0)
        {
            for (size_t i = 0; i < n; i++)
            {
                if (buffer[i] != first[(offset + i) % 8]) { padding = false; break; }
            }
            offset += n;
        }
    }

    clearerr(dat_file);
    fseek(dat_file, pos, SEEK_SET);
    return padding;
}

static long file_size(FILE *dat_file)
{
    long pos = ftell(dat_file);
    fseek(dat_file, 0, SEEK_END);
    long size = ftell(dat_file);
    fseek(dat_file, pos, SEEK_SET);
    return size;
}

// Where the block starting here ends, or -1 when the file ends first. A block
// that is not all there is refused before any of it is printed. Does not
// consume anything.
static long block_end(FILE *dat_file, long size)
{
    uint8_t frame[8];
    long pos = ftell(dat_file);
    size_t n = fread(frame, 1, sizeof(frame), dat_file);
    fseek(dat_file, pos, SEEK_SET);

    if (n == sizeof(frame))
    {
        long end = pos + (long) sizeof(frame)
            + (long) to_big_endian_32(frame[4], frame[5], frame[6], frame[7]);
        if (end <= size) return end;
    }
    fprintf(stderr, "The file is cut short: the block at byte %ld is not all there.\n", pos);
    return -1;
}

int parse_dat_file(FILE *dat_file)
{
    int error_code = 0;
    INPUT_ENDED = false;
    long size = file_size(dat_file);
    while (true)
    {
        int next_byte = fgetc(dat_file);
        if (next_byte != EOF) ungetc(next_byte, dat_file);
        else break;

        // The newest blk*.dat file is only partly filled: after the last real
        // block comes zero padding. Stop cleanly there. Anything else that is
        // not a magic number (corrupt or truncated data) still falls through to
        // parse_header(), which reports the error exactly as before.
        bool magic = next_is_magic(dat_file);
        if (!magic && rest_is_padding(dat_file)) break;

        long start = ftell(dat_file);
        long end = magic ? block_end(dat_file, size) : 0;
        if (end < 0)
        {
            error_code = 1;
            break;
        }

        error_code = parse_header(dat_file);
        if (error_code != 0) break;

        parse_transaction_count(dat_file);

        error_code = INPUT_ENDED ? 1 : parse_transactions(dat_file);
        if (error_code != 0) break;

        // The size in the frame and the counts inside the block are two
        // accounts of one length. When they differ, one of them is damaged.
        if (ftell(dat_file) != end)
        {
            fprintf(stderr, "The block at byte %ld should end at byte %ld but was read to %ld.\n",
                    start, end, ftell(dat_file));
            error_code = 1;
            break;
        }
    }
    if (INPUT_ENDED) fprintf(stderr, "The file ends in the middle of a block.\n");
    export_flush();
    reset();

    return error_code;
}
