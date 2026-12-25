#ifndef EXPORT_BLOCK_CSV
#define EXPORT_BLOCK_CSV

#include <stdio.h>
#include <stddef.h>
#include <stdint.h>

typedef enum {
    EXPORT_MODE_SQL = 0,
    EXPORT_MODE_DEBUG = 1,
    EXPORT_MODE_STATS = 2,
    // No output at all. Pairing a rev file first walks the blk file to
    // learn its blocks' shapes before anything may be printed, because a
    // spent coin may only be attributed once its record's checksum has
    // verified -- and that takes the whole file's index.
    EXPORT_MODE_NONE = 3
} export_mode_t;

void export_set_mode(export_mode_t mode);
export_mode_t export_get_mode(void);
int export_set_mode_from_string(const char *mode);

// One spent coin, attributed to the block, transaction and input that
// spent it. Hashes are in display byte order, the order the block and tx
// tables already use, so prev_tx_hash joins against tx.hash directly.
typedef struct {
    uint8_t block_hash[32];
    uint8_t tx_hash[32];
    uint64_t tx_index;      // position in the block; coinbase is 0
    uint64_t input_index;   // position among the transaction's inputs
    uint8_t prev_tx_hash[32];
    uint32_t prev_vout;
    uint64_t amount;        // satoshi
    const uint8_t *script_pub_key;
    size_t script_pub_key_size;
    uint32_t height;        // height at which the spent output was created
    int coinbase;
} spent_coin_export_t;

// Header
void export_magic_number(uint8_t magic_bytes[4]);
void export_block_size(uint8_t block_size[4]);
void export_header_version(uint8_t header_version[4]);
void export_prev_hash(uint8_t prev_hash[32]);
void export_merkle_root(uint8_t merkle_root[32]);
void export_block_time(uint8_t block_time[4]);
void export_nbytes(uint8_t nbyes[4]);
void export_nonce(uint8_t nonce[4]);
void export_block_hash(unsigned char block_hash[32]);

// Transaction count
void export_transaction_count(uint64_t tx_count);

// Transaction
void export_tx_version(uint8_t tx_version[4]);

// Transaction input
void export_flag(uint8_t flag);
void export_tx_in_count(uint64_t tx_in_count);
void export_tx_id(uint8_t tx_id[32]);
void export_input_vout(uint8_t vout[4]);
void export_script_sig_size(uint64_t script_sig_size);
void export_script_sig(uint8_t *script_sig);
void export_tx_in_sequence(uint8_t tx_in_sequence[4]);

// Transaction output
void export_tx_out_count(uint64_t tx_out_count);
void export_amount(uint8_t amount[8]);
void export_pub_key_size(uint64_t pub_key_size);
void export_script_pub_key(uint8_t *script_pub_key);

// Transaction witness
void export_stack_items_count(uint64_t stack_items);
void export_stack_item_size(uint64_t size);
void export_to_stack(uint8_t *to_stack);
void export_witness(uint8_t *witness, uint64_t witness_size);

void export_lock_time(uint8_t lock_time[4]);
// Both in bytes as Core counts them: the whole transaction, and the weight
// that fee rates are quoted against. Reported just before the hash.
void export_tx_size(uint64_t size, uint64_t weight);
void export_tx_hash(uint8_t tx_hash[32]);
void export_spent_coin(const spent_coin_export_t *coin);
// The block's undo data was found and its spent coins, if any, are printed.
void export_block_undo(const uint8_t block_hash[32]);
void export_flush(void);

// SQL only, off by default: the difficulty bits, size and coinbase message of
// a block, the size and weight of a transaction, and which blocks had undo
// data. Off, the SQL is what it has always been, for the tables that have no
// such columns.
void export_set_details(int enabled);

#endif
