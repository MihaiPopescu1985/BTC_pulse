#ifndef REV_DAT_PARSER_H
#define REV_DAT_PARSER_H

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

// Parser for Bitcoin Core's rev*.dat undo files.
//
// A rev file is a sequence of records, one per block Core connected:
//
//   [4 bytes magic][4 bytes payload size, little-endian][payload][32 bytes checksum]
//
// The payload is a serialized CBlockUndo: a CompactSize count of CTxUndo,
// one for every transaction except the coinbase, in block order. Each
// CTxUndo is a CompactSize count of Coin, one per input, in input order.
// A Coin is the output the input spent: its amount, its scriptPubKey, the
// height at which it was created and whether it was a coinbase output.
//
// The checksum is the double SHA256 of the *previous* block's hash
// (serialized as a uint256, internal byte order) followed by the payload
// bytes exactly as they sit in the file. That is what Core writes in
// WriteUndoDataForBlock and verifies in ReadBlockUndo, and it is the only
// thing tying a record to a block: the record itself names no block.
// Because the checksum keys on the parent, two sibling blocks that share a
// parent and a transaction/input shape cannot be told apart by it; the
// pairing code in paired_parse.c says so instead of guessing.
//
// Nothing here knows what consumes the decoded coins, for the same reason
// blk_dat_parser does not: this layer reads files and writes text.

// A coin's fields as they sit in the file, before decompression. The
// pointers lead into the record's payload and live as long as it does.
typedef struct {
    const uint8_t *bytes;
    size_t size;
} rev_field_t;

typedef struct {
    rev_field_t code;          // height * 2 + coinbase, as a VARINT
    rev_field_t version_dummy; // size 0 when the height is 0: not stored
    rev_field_t amount;        // compressed amount, as a VARINT
    rev_field_t script_type;   // special case, or raw length + 6, as a VARINT
    rev_field_t script;        // the part of the script that is stored
} rev_stored_coin_t;

typedef struct {
    uint64_t amount;        // satoshi
    uint32_t height;        // height at which the spent output was created
    int coinbase;           // whether the spent output was a coinbase output
    uint64_t version_dummy; // compatibility dummy, see rev_dat_parser.c
    uint8_t *script;        // decompressed scriptPubKey, owned by the coin
    size_t script_size;
    rev_stored_coin_t stored;
} rev_coin_t;

typedef struct {
    rev_coin_t *coins;
    size_t coin_count;
} rev_tx_undo_t;

// One record as it sits in the file, payload not yet decoded into coins.
// The payload is kept whole because the checksum is over these exact
// bytes: re-serializing decoded coins could lose information (Core's own
// reader makes the same point) and would make the verification circular.
typedef struct {
    uint64_t offset;        // byte offset of the record in the rev file
    uint8_t magic[4];
    uint8_t size_field[4];  // payload size, little-endian as stored
    uint8_t checksum[32];
    uint8_t *payload;
    size_t payload_size;
    // Shape of the payload, read without decoding the coins: how many
    // CTxUndo it holds and how many coins each holds. Pairing matches on
    // shape first and only pays for a checksum on records that could fit.
    size_t tx_count;
    size_t *input_counts;   // tx_count entries
} rev_record_t;

// Read every record in a rev file. The preallocated zero tail of the
// newest file (period-8 padding, as in blk files) ends the file cleanly;
// anything else malformed is an error. Returns 0 on success.
int rev_load_records(FILE *rev_file, rev_record_t **records_out, size_t *count_out);
void rev_free_records(rev_record_t *records, size_t count);

// Decode one record's payload into per-transaction coins. The caller owns
// the result and frees it with rev_free_tx_undos. Returns 0 on success.
int rev_decode_record(const rev_record_t *record,
                      rev_tx_undo_t **tx_undos_out, size_t *tx_count_out);
void rev_free_tx_undos(rev_tx_undo_t *tx_undos, size_t tx_count);

// True when the record's checksum verifies against this previous-block
// hash, in the internal byte order the header stores it in.
int rev_record_matches_prev(const rev_record_t *record,
                            const uint8_t prev_hash_internal[32]);

// The pieces, exposed for tests: Core's VARINT is big-endian base-128 with
// an offset on every continuation byte, so each value has one encoding.
// It is not CompactSize and not LEB128.
int rev_read_varint(const uint8_t *data, size_t size, size_t *pos, uint64_t *value_out);
uint64_t rev_decompress_amount(uint64_t compressed);

#endif
