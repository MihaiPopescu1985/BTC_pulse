// Every field of a rev file as text, one per line.
//
// Two prefixes keep apart what the file says and what was worked out from
// it. "Parsed" is what the file stores: byte fields in hex, in file order,
// and counts as numbers, as the blk debug output prints them. "Decoded" is
// the meaning of the compressed fields above it, and appears nowhere in the
// file.

#include <stdint.h>
#include <string.h>
#include <unistd.h>

#include "block_common.h"
#include "rev_debug.h"
#include "rev_dat_parser.h"

static int write_all(const char *buffer, size_t length)
{
    size_t offset = 0;
    while (offset < length) {
        ssize_t written = write(STDOUT_FILENO, buffer + offset, length - offset);
        if (written <= 0) return -1;
        offset += (size_t) written;
    }
    return 0;
}

static void line_hex(const char *label, const uint8_t *bytes, size_t size)
{
    size_t label_size = strlen(label);
    _resize_block(label_size + 2 * size + 1);
    _append_char((char *) label, label_size);
    _append_hex((uint8_t *) bytes, size);
    _append_char("\n", 1);
}

static void line_int(const char *label, uint64_t number)
{
    size_t label_size = strlen(label);
    _resize_block(label_size + 20 + 1);
    _append_char((char *) label, label_size);
    _append_int(number);
    _append_char("\n", 1);
}

static void print_coin(const rev_coin_t *coin)
{
    const rev_stored_coin_t *stored = &coin->stored;

    line_hex("Parsed height and coinbase code: ", stored->code.bytes, stored->code.size);
    line_int("Decoded height: ", coin->height);
    line_int("Decoded coinbase: ", coin->coinbase ? 1 : 0);
    // Absent, not zero, for a coin created at height 0.
    if (stored->version_dummy.size > 0) {
        line_hex("Parsed version dummy: ", stored->version_dummy.bytes, stored->version_dummy.size);
    }
    line_hex("Parsed compressed amount: ", stored->amount.bytes, stored->amount.size);
    line_int("Decoded amount: ", coin->amount);
    line_hex("Parsed script type: ", stored->script_type.bytes, stored->script_type.size);
    line_hex("Parsed compressed script: ", stored->script.bytes, stored->script.size);
    line_int("Decoded public key size: ", coin->script_size);
    line_hex("Decoded script public key: ", coin->script, coin->script_size);
}

static int print_record(const rev_record_t *record)
{
    rev_tx_undo_t *tx_undos = NULL;
    size_t tx_count = 0;
    if (rev_decode_record(record, &tx_undos, &tx_count) != 0) return -1;

    _reset();
    line_hex("Parsed magic number: ", record->magic, sizeof(record->magic));
    line_hex("Parsed undo size: ", record->size_field, sizeof(record->size_field));
    line_int("Parsed undo transaction count: ", tx_count);
    for (size_t tx = 0; tx < tx_count; tx++) {
        line_int("Parsed spent coin count: ", tx_undos[tx].coin_count);
        for (size_t i = 0; i < tx_undos[tx].coin_count; i++) {
            print_coin(&tx_undos[tx].coins[i]);
        }
    }
    line_hex("Parsed undo checksum: ", record->checksum, sizeof(record->checksum));
    rev_free_tx_undos(tx_undos, tx_count);

    int result = write_all(PARSED_BLOCK, (size_t) PARSED_BLOCK_INDEX);
    _reset();
    if (result != 0) perror("Writing the rev fields failed");
    return result;
}

int parse_rev_file(FILE *rev_file)
{
    rev_record_t *records = NULL;
    size_t count = 0;
    if (rev_load_records(rev_file, &records, &count) != 0) return 1;

    int result = 0;
    for (size_t i = 0; i < count && result == 0; i++) {
        if (print_record(&records[i]) != 0) result = 1;
    }
    rev_free_records(records, count);
    return result;
}
