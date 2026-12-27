#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <stdio.h>
#include <stdbool.h>

#include "block_common.h"
#include "export_block.h"


uint64_t BLOCK_TIME = 0;
uint8_t BLOCK_HASH[32];
static uint8_t PREV_HASH[32];   // previous block hash, in the same byte order as BLOCK_HASH

typedef struct
{
    uint64_t amount;
    uint64_t pub_key_size;
    uint8_t *script_pub_key;
} out;

out *OUTPUTS = NULL;
uint32_t LAST_OUT_INDEX = 0;
// The details of the block and transaction being read. A block's row waits for
// the first script sig after its header, which is the coinbase message, and so
// still goes out before any transaction that refers to it.
static int DETAILS = 0;
static int BLOCK_ROW_WAITING = 0;
static uint32_t BLOCK_BITS = 0;
static uint32_t BLOCK_SIZE = 0;
static uint64_t SCRIPT_SIG_SIZE = 0;
static uint64_t TX_SIZE = 0;
static uint64_t TX_WEIGHT = 0;

void export_set_details(int enabled)
{
    DETAILS = enabled;
}

static uint32_t little_endian_32(const uint8_t bytes[4])
{
    return (uint32_t) bytes[0] | ((uint32_t) bytes[1] << 8)
        | ((uint32_t) bytes[2] << 16) | ((uint32_t) bytes[3] << 24);
}

static void write_detailed_block_row(uint8_t *coinbase, uint64_t coinbase_size)
{
    char *command = "insert into block (hash, prev_hash, time, bits, size, coinbase) values (X'";
    size_t command_len = strlen(command);
    _resize_block(command_len + 64 + 5 + 64 + 3 + 3 * 22 + 2 + 2 * coinbase_size + 4);
    _append_char(command, command_len);
    _append_hex(BLOCK_HASH, 32);
    _append_char("', X'", 5);
    _append_hex(PREV_HASH, 32);
    _append_char("', ", 3);
    _append_int(BLOCK_TIME);
    _append_char(", ", 2);
    _append_int(BLOCK_BITS);
    _append_char(", ", 2);
    _append_int(BLOCK_SIZE);
    _append_char(", X'", 4);
    _append_hex(coinbase, coinbase_size);
    _append_char("');\n", 4);
    BLOCK_ROW_WAITING = 0;
}

static const size_t FLUSH_THRESHOLD = 4 * 1024 * 1024;


// Header
void block_export_magic_number(uint8_t magic_bytes[4]) {};

void block_export_block_size(uint8_t block_size[4])
{
    BLOCK_SIZE = little_endian_32(block_size);
};
void block_export_header_version(uint8_t header_version[4]) {};
void block_export_prev_hash(uint8_t prev_hash[32])
{
    // The header stores the previous hash in internal byte order, while
    // BLOCK_HASH (from get_double_sha256) is reversed into display order.
    // Reverse prev_hash too, so a block's prev_hash equals its parent's hash.
    for (int i = 0; i < 32; i++) PREV_HASH[i] = prev_hash[31 - i];
};
void block_export_merkle_root(uint8_t merkle_root[32]) {};

void block_export_block_time(uint8_t block_time[4])
{
    uint64_t time = block_time[3];
    time = time << 8 | block_time[2];
    time = time << 8 | block_time[1];
    time = time << 8 | block_time[0];

    BLOCK_TIME = time;
};

void block_export_nbytes(uint8_t nbyes[4])
{
    BLOCK_BITS = little_endian_32(nbyes);
};
void block_export_nonce(uint8_t nonce[4]) {};

void block_export_block_hash(unsigned char block_hash[32])
{
    memcpy(BLOCK_HASH, block_hash, 32);
    if (DETAILS)
    {
        BLOCK_ROW_WAITING = 1;
        return;
    }

    char *command = "insert into block (hash, prev_hash, time) values (X'";
    size_t command_len = strlen(command);
    _resize_block(command_len + 64 + 5 + 64 + 3 + 20 + 3);
    _append_char(command, command_len);
    _append_hex(BLOCK_HASH, 32);
    _append_char("', X'", 5);
    _append_hex(PREV_HASH, 32);
    _append_char("', ", 3);
    _append_int(BLOCK_TIME);
    _append_char(");\n", 3);
};

// Transaction count
void block_export_transaction_count(uint64_t tx_count) {};

// Transaction
void block_export_tx_version(uint8_t tx_version[4]) {};

// Transaction input
void block_export_flag(uint8_t flag) {};
void block_export_tx_in_count(uint64_t tx_in_count) {};

void block_export_tx_id(uint8_t tx_id[32]) {};
void block_export_input_vout(uint8_t vout[4]) {};
void block_export_script_sig_size(uint64_t script_sig_size)
{
    SCRIPT_SIG_SIZE = script_sig_size;
};
void block_export_script_sig(uint8_t *script_sig)
{
    if (BLOCK_ROW_WAITING) write_detailed_block_row(script_sig, SCRIPT_SIG_SIZE);
};
void block_export_tx_in_sequence(uint8_t tx_in_sequence[4]) {};

// Transaction output
void block_export_tx_out_count(uint64_t tx_out_count)
{
    LAST_OUT_INDEX = 0;
    OUTPUTS = malloc(tx_out_count * sizeof(out));
    if (OUTPUTS == NULL)
    {
        perror("Error assigning memory for outputs.");
        exit(1);
    }
};

void block_export_amount(uint8_t amount[8])
{
    uint64_t amt = amount[7];
    amt = amt << 8 | amount[6];
    amt = amt << 8 | amount[5];
    amt = amt << 8 | amount[4];
    amt = amt << 8 | amount[3];
    amt = amt << 8 | amount[2];
    amt = amt << 8 | amount[1];
    amt = amt << 8 | amount[0];

    OUTPUTS[LAST_OUT_INDEX].amount = amt;
};

void block_export_pub_key_size(uint64_t pub_key_size)
{
    OUTPUTS[LAST_OUT_INDEX].pub_key_size = pub_key_size;
};

void block_export_script_pub_key(uint8_t *script_pub_key)
{
    OUTPUTS[LAST_OUT_INDEX].script_pub_key = malloc(
        OUTPUTS[LAST_OUT_INDEX].pub_key_size * sizeof(uint8_t));

    if (OUTPUTS[LAST_OUT_INDEX].script_pub_key == NULL)
    {
        perror("Error allocating memory to OUTPUTS.");
        exit(1);
    }

    memcpy(OUTPUTS[LAST_OUT_INDEX].script_pub_key,
           script_pub_key,
           OUTPUTS[LAST_OUT_INDEX].pub_key_size);

    LAST_OUT_INDEX++;
};

// Transaction witness
void block_export_stack_items_count(uint64_t stack_items) {};
void block_export_stack_item_size(uint64_t size) {};
void block_export_to_stack(uint8_t *to_stack) {};
void block_export_witness(uint8_t *witness, uint64_t witness_size) {};
void block_export_lock_time(uint8_t lock_time[4]) {};

void block_export_tx_size(uint64_t size, uint64_t weight)
{
    TX_SIZE = size;
    TX_WEIGHT = weight;
};

static void write_detailed_tx_row(uint8_t tx_hash[32])
{
    char *command = "insert into tx (block_hash, hash, size, weight) values (X'";
    size_t command_len = strlen(command);
    _resize_block(command_len + 64 + 5 + 64 + 3 + 20 + 2 + 20 + 3);
    _append_char(command, command_len);
    _append_hex(BLOCK_HASH, 32);
    _append_char("', X'", 5);
    _append_hex(tx_hash, 32);
    _append_char("', ", 3);
    _append_int(TX_SIZE);
    _append_char(", ", 2);
    _append_int(TX_WEIGHT);
    _append_char(");\n", 3);
}

static void write_tx_row(uint8_t tx_hash[32])
{
    _resize_block(295);
    char *message = "insert into tx (block_hash, hash) values (X'";
    _append_char(message, 44);
    _append_hex(BLOCK_HASH, 32);
    _append_char("', X'", 5);
    _append_hex(tx_hash, 32);
    _append_char("');\n", 4);
}

void block_export_tx_hash(uint8_t tx_hash[32])
{
    if (DETAILS) write_detailed_tx_row(tx_hash);
    else write_tx_row(tx_hash);

    for (size_t i = 0; i < LAST_OUT_INDEX; i++)
    {
        _resize_block(60 + 64 + 3 + 20 + 2 + 20 + 4 + (2 * OUTPUTS[i].pub_key_size) + 4);

        char *command = "insert into out (tx_hash, count, amount, pub_key) values (X'";
        _append_char(command, 60);
        _append_hex(tx_hash, 32);
        _append_char("', ", 3);
        _append_int(i);
        _append_char(", ", 2);
        _append_int(OUTPUTS[i].amount);
        _append_char(", X'", 4);
        _append_hex(OUTPUTS[i].script_pub_key,
                    OUTPUTS[i].pub_key_size);
        _append_char("');\n", 4);
    }

    for (size_t i = 0; i < LAST_OUT_INDEX; i++)
    {
        free(OUTPUTS[i].script_pub_key);
        OUTPUTS[i].script_pub_key = NULL;
    }
    free(OUTPUTS);
    OUTPUTS = NULL;

    if (PARSED_BLOCK_INDEX >= FLUSH_THRESHOLD)
    {
        _write_output();
        _reset();
    }
};

void block_export_flush(void)
{
    if (PARSED_BLOCK_INDEX == 0) return;
    _write_output();
    _reset();
}

// An update and not a column of the insert: undo data can be written after the
// block, so a second reading of a file may bring it for a block already stored.
void block_export_block_undo(const uint8_t block_hash[32])
{
    if (!DETAILS) return;
    char *command = "update block set undo = 1 where hash = X'";
    size_t command_len = strlen(command);
    _resize_block(command_len + 64 + 3);
    _append_char(command, command_len);
    _append_hex((uint8_t *) block_hash, 32);
    _append_char("';\n", 3);
}

// A spent coin, from the paired rev file. The table mirrors `out`: the
// same amount and pub_key columns under the same names, so a consumer can
// join spent.prev_tx_hash = out.tx_hash and spent.prev_vout = out.count
// and check the undo data against the output it claims to restore. The
// height and coinbase flag are the spent output's, not the spender's:
// they are what makes coin age and maturity answerable downstream.
void block_export_spent_coin(const spent_coin_export_t *coin)
{
    char *command = "insert into spent (block_hash, tx_hash, tx_index, input_index, "
                    "prev_tx_hash, prev_vout, amount, pub_key, height, coinbase) values (X'";
    size_t command_len = strlen(command);
    _resize_block(command_len + 64 + 5 + 64 + 2 + 20 + 2 + 20 + 5 + 64 + 2 + 20
                  + 2 + 20 + 4 + (2 * coin->script_pub_key_size) + 2 + 20 + 2 + 20 + 3);
    _append_char(command, command_len);
    _append_hex((uint8_t *) coin->block_hash, 32);
    _append_char("', X'", 5);
    _append_hex((uint8_t *) coin->tx_hash, 32);
    _append_char("', ", 3);
    _append_int(coin->tx_index);
    _append_char(", ", 2);
    _append_int(coin->input_index);
    _append_char(", X'", 4);
    _append_hex((uint8_t *) coin->prev_tx_hash, 32);
    _append_char("', ", 3);
    _append_int(coin->prev_vout);
    _append_char(", ", 2);
    _append_int(coin->amount);
    _append_char(", X'", 4);
    _append_hex((uint8_t *) coin->script_pub_key, coin->script_pub_key_size);
    _append_char("', ", 3);
    _append_int(coin->height);
    _append_char(", ", 2);
    _append_int(coin->coinbase ? 1 : 0);
    _append_char(");\n", 3);

    if (PARSED_BLOCK_INDEX >= FLUSH_THRESHOLD)
    {
        _write_output();
        _reset();
    }
}
