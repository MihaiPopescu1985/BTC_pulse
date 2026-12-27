#ifndef BLK_DAT_PARSER
#define BLK_DAT_PARSER

#include <stdint.h>
#include <stdio.h>

int parse_dat_file(FILE *dat_file);

// An observer sees the structure of each block as it is parsed, beside
// the exporter callbacks. It exists for rev pairing: attributing a spent
// coin needs the block's hash, its parent's hash, and every transaction's
// inputs, and none of that may be reconstructed from the exporter's text.
// Hashes named _display are in the byte order the block and tx tables
// print; prev_hash_internal and prev_txid_internal are the byte order the
// header and the input store them in, which is the order Core's undo
// checksum and outpoints use. Any callback may be NULL.
typedef struct {
    void *ctx;
    void (*block_begin)(void *ctx, const uint8_t block_hash_display[32],
                        const uint8_t prev_hash_internal[32]);
    void (*tx_begin)(void *ctx, uint64_t tx_index, uint64_t input_count);
    void (*tx_input)(void *ctx, uint64_t tx_index, uint64_t input_index,
                     const uint8_t prev_txid_internal[32], uint32_t prev_vout);
    void (*tx_end)(void *ctx, uint64_t tx_index,
                   const uint8_t tx_hash_display[32]);
    void (*block_end)(void *ctx, uint64_t tx_count);
} blk_observer_t;

// Install an observer, or NULL to remove it. The observer is borrowed:
// it must outlive the parse.
void blk_set_observer(const blk_observer_t *observer);

#endif
