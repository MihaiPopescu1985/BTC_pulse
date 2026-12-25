// Pairing blk blocks with rev undo records.
//
// Why matching needs both shape and checksum: a rev record names no
// block, and its checksum is keyed on the *parent* block's hash, so every
// sibling block shares the checksum key. Shape alone (transaction count
// and per-transaction input counts) is not identity either -- two blocks
// can spend through the same shape. Together they are: a record is
// attributed only when exactly one block fits its shape and verifies its
// checksum, and the assignment is one-to-one. Order is never used as
// evidence, only to choose where a search starts. Records are usually in the order their blocks were connected,
// which is not the order blocks sit in the blk file once a reorg has
// happened, so order is exactly the thing that cannot be trusted here.

#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "blk_dat_parser.h"
#include "export_block.h"
#include "paired_parse.h"
#include "rev_dat_parser.h"

// --- The block index, built by the first walk --------------------------------

typedef struct {
    uint8_t hash_display[32];
    uint8_t prev_internal[32];
    uint64_t tx_count;
    size_t *input_counts;   // tx_count entries, coinbase included
    long matched_record;    // index into the rev records, or -1
} block_entry_t;

typedef struct {
    block_entry_t *blocks;
    size_t count;
    size_t capacity;
    int failed;
} index_ctx_t;

static void index_block_begin(void *ctx, const uint8_t hash_display[32],
                              const uint8_t prev_internal[32])
{
    index_ctx_t *index = ctx;
    if (index->count == index->capacity) {
        size_t new_capacity = index->capacity == 0 ? 256 : index->capacity * 2;
        block_entry_t *grown = realloc(index->blocks,
                                       new_capacity * sizeof(block_entry_t));
        if (grown == NULL) {
            index->failed = 1;
            return;
        }
        index->blocks = grown;
        index->capacity = new_capacity;
    }
    block_entry_t *block = &index->blocks[index->count++];
    memset(block, 0, sizeof(*block));
    memcpy(block->hash_display, hash_display, 32);
    memcpy(block->prev_internal, prev_internal, 32);
    block->matched_record = -1;
}

static void index_tx_begin(void *ctx, uint64_t tx_index, uint64_t input_count)
{
    index_ctx_t *index = ctx;
    if (index->count == 0) return;
    block_entry_t *block = &index->blocks[index->count - 1];
    if (tx_index >= block->tx_count) {
        size_t *grown = realloc(block->input_counts,
                                (tx_index + 1) * sizeof(size_t));
        if (grown == NULL) {
            index->failed = 1;
            return;
        }
        block->input_counts = grown;
        block->tx_count = tx_index + 1;
    }
    block->input_counts[tx_index] = (size_t) input_count;
}

static void free_index(index_ctx_t *index)
{
    for (size_t i = 0; i < index->count; i++) {
        free(index->blocks[i].input_counts);
    }
    free(index->blocks);
    memset(index, 0, sizeof(*index));
}

// --- Matching ------------------------------------------------------------------

// A record fits a block's shape when it holds one CTxUndo per
// non-coinbase transaction and one coin per input of each.
static int shape_fits(const rev_record_t *record, const block_entry_t *block)
{
    if (block->tx_count == 0) return 0;
    if (record->tx_count != block->tx_count - 1) return 0;
    for (size_t tx = 0; tx < record->tx_count; tx++) {
        if (record->input_counts[tx] != block->input_counts[tx + 1]) return 0;
    }
    return 1;
}

void *(*paired_parse_realloc)(void *pointer, size_t size) = realloc;
size_t paired_parse_checksum_checks = 0;

static int record_fits(const rev_record_t *record, const block_entry_t *block)
{
    if (!shape_fits(record, block)) return 0;
    paired_parse_checksum_checks++;
    return rev_record_matches_prev(record, block->prev_internal);
}

// The nearest block to `start` that fits the record, or block_count when
// none does. The search widens in both directions until every block has
// been tried, so `start` decides how long it takes and never whether a
// block is found.
static size_t find_fitting_block(const rev_record_t *record,
                                 const block_entry_t *blocks, size_t block_count,
                                 size_t start)
{
    for (size_t distance = 0; distance < block_count; distance++) {
        if (start + distance < block_count
            && record_fits(record, &blocks[start + distance])) {
            return start + distance;
        }
        if (distance > 0 && distance <= start
            && record_fits(record, &blocks[start - distance])) {
            return start - distance;
        }
    }
    return block_count;
}

// Blocks sorted by parent hash, so that siblings sit next to each other.
typedef struct {
    const uint8_t *prev_internal;
    size_t block;
} parent_entry_t;

static int compare_parents(const void *left, const void *right)
{
    const parent_entry_t *a = left;
    const parent_entry_t *b = right;
    int order = memcmp(a->prev_internal, b->prev_internal, 32);
    if (order != 0) return order;
    return (a->block > b->block) - (a->block < b->block);
}

static size_t first_with_parent(const parent_entry_t *parents, size_t count,
                                const uint8_t prev_internal[32])
{
    size_t low = 0;
    size_t high = count;
    while (low < high) {
        size_t middle = low + (high - low) / 2;
        if (memcmp(parents[middle].prev_internal, prev_internal, 32) < 0) {
            low = middle + 1;
        } else {
            high = middle;
        }
    }
    return low;
}

typedef struct {
    size_t *candidates;     // block indices this record could belong to
    size_t candidate_count;
    long matched_block;     // or -1
    // Set when the candidate list could not be completed. A short list is
    // not a smaller problem than a wrong one: drop the block a record
    // belonged to and what is left can look like a unique match, which is
    // the one thing this file refuses to print.
    int candidates_incomplete;
} record_match_t;

// List every block each record could belong to, then assign one-to-one,
// unique matches first. A record with several candidates may become unique
// once its rivals are taken; what is left after no unique assignment
// remains is genuinely ambiguous (sibling blocks, or a duplicated record)
// and is reported, not guessed.
//
// Trying every record against every block would be enough, but the early
// chain is mostly coinbase-only blocks: tens of thousands of records and
// blocks share one shape, and billions of checksums would be computed. So
// the search for a record starts beside the previous record's block, and
// stops at the first block that verifies. That block fixes the parent the
// checksum was keyed on, so any other candidate is its sibling, and
// siblings are looked up by parent rather than searched for.
//
// Returns 0, or -1 when there is no memory to sort the blocks.
static int match_records(rev_record_t *records, size_t record_count,
                         block_entry_t *blocks, size_t block_count,
                         record_match_t *matches)
{
    parent_entry_t *parents = malloc((block_count == 0 ? 1 : block_count)
                                     * sizeof(parent_entry_t));
    if (parents == NULL) return -1;
    for (size_t b = 0; b < block_count; b++) {
        parents[b].prev_internal = blocks[b].prev_internal;
        parents[b].block = b;
    }
    qsort(parents, block_count, sizeof(parent_entry_t), compare_parents);

    size_t start = 0;
    time_t last_report = time(NULL);
    for (size_t r = 0; r < record_count; r++) {
        matches[r].matched_block = -1;
        time_t now = time(NULL);
        if (now - last_report >= 5) {
            fprintf(stderr, "Rev pairing: %zu of %zu records searched.\n",
                    r, record_count);
            last_report = now;
        }

        size_t found = find_fitting_block(&records[r], blocks, block_count, start);
        if (found == block_count) continue;
        start = found + 1 < block_count ? found + 1 : found;

        const uint8_t *parent = blocks[found].prev_internal;
        for (size_t i = first_with_parent(parents, block_count, parent);
             i < block_count && memcmp(parents[i].prev_internal, parent, 32) == 0;
             i++) {
            size_t b = parents[i].block;
            if (!shape_fits(&records[r], &blocks[b])) continue;
            size_t *grown = paired_parse_realloc(
                matches[r].candidates,
                (matches[r].candidate_count + 1) * sizeof(size_t));
            if (grown == NULL) {
                // Stop listing this record's candidates and say so. Going
                // on would leave a list that looks complete and is not.
                matches[r].candidates_incomplete = 1;
                break;
            }
            matches[r].candidates = grown;
            matches[r].candidates[matches[r].candidate_count++] = b;
        }
    }
    free(parents);

    int progress = 1;
    while (progress) {
        progress = 0;
        for (size_t r = 0; r < record_count; r++) {
            if (matches[r].matched_block >= 0) continue;
            // A list that was cut short cannot make anything unique.
            if (matches[r].candidates_incomplete) continue;
            long only = -1;
            size_t available = 0;
            for (size_t i = 0; i < matches[r].candidate_count; i++) {
                size_t b = matches[r].candidates[i];
                if (blocks[b].matched_record < 0) {
                    only = (long) b;
                    available++;
                }
            }
            if (available == 1) {
                matches[r].matched_block = only;
                blocks[only].matched_record = (long) r;
                progress = 1;
            }
        }
    }
    return 0;
}

// --- The second walk: print, with spent coins ----------------------------------

typedef struct {
    uint8_t prev_txid_internal[32];
    uint32_t prev_vout;
} input_entry_t;

typedef struct {
    uint8_t hash_display[32];
    input_entry_t *inputs;
    size_t input_count;
} tx_entry_t;

typedef struct {
    const block_entry_t *blocks;
    size_t block_count;
    const rev_record_t *records;
    size_t block_cursor;    // blocks are met again in index order
    tx_entry_t *txs;        // the current block's transactions
    size_t tx_capacity;
    int failed;
} emit_ctx_t;

static void emit_tx_begin(void *ctx, uint64_t tx_index, uint64_t input_count)
{
    emit_ctx_t *emit = ctx;
    if (tx_index >= emit->tx_capacity) {
        size_t new_capacity = emit->tx_capacity == 0 ? 1024 : emit->tx_capacity;
        while (new_capacity <= tx_index) new_capacity *= 2;
        tx_entry_t *grown = realloc(emit->txs, new_capacity * sizeof(tx_entry_t));
        if (grown == NULL) {
            emit->failed = 1;
            return;
        }
        memset(grown + emit->tx_capacity, 0,
               (new_capacity - emit->tx_capacity) * sizeof(tx_entry_t));
        emit->txs = grown;
        emit->tx_capacity = new_capacity;
    }
    tx_entry_t *tx = &emit->txs[tx_index];
    free(tx->inputs);
    tx->inputs = calloc(input_count == 0 ? 1 : (size_t) input_count,
                        sizeof(input_entry_t));
    if (tx->inputs == NULL) {
        emit->failed = 1;
        return;
    }
    tx->input_count = (size_t) input_count;
    memset(tx->hash_display, 0, 32);
}

static void emit_tx_input(void *ctx, uint64_t tx_index, uint64_t input_index,
                          const uint8_t prev_txid_internal[32], uint32_t prev_vout)
{
    emit_ctx_t *emit = ctx;
    if (tx_index >= emit->tx_capacity) return;
    tx_entry_t *tx = &emit->txs[tx_index];
    if (input_index >= tx->input_count) return;
    memcpy(tx->inputs[input_index].prev_txid_internal, prev_txid_internal, 32);
    tx->inputs[input_index].prev_vout = prev_vout;
}

static void emit_tx_end(void *ctx, uint64_t tx_index,
                        const uint8_t tx_hash_display[32])
{
    emit_ctx_t *emit = ctx;
    if (tx_index >= emit->tx_capacity) return;
    memcpy(emit->txs[tx_index].hash_display, tx_hash_display, 32);
}

static void reverse32(uint8_t out[32], const uint8_t in[32])
{
    for (int i = 0; i < 32; i++) out[i] = in[31 - i];
}

static void emit_block_end(void *ctx, uint64_t tx_count)
{
    emit_ctx_t *emit = ctx;
    size_t block_index = emit->block_cursor++;
    if (block_index >= emit->block_count) {
        emit->failed = 1;
        return;
    }
    const block_entry_t *block = &emit->blocks[block_index];
    if (block->matched_record < 0) return;

    const rev_record_t *record = &emit->records[block->matched_record];
    rev_tx_undo_t *tx_undos = NULL;
    size_t undo_count = 0;
    if (rev_decode_record(record, &tx_undos, &undo_count) != 0) {
        fprintf(stderr, "Rev record at byte %llu stopped decoding.\n",
                (unsigned long long) record->offset);
        emit->failed = 1;
        return;
    }

    // The shape was matched before anything was printed, so these counts
    // agree by construction; checking again costs nothing and turns a
    // future refactor's mistake into a loud failure instead of wrong rows.
    if (undo_count + 1 != tx_count) {
        fprintf(stderr, "Rev record at byte %llu no longer fits its block.\n",
                (unsigned long long) record->offset);
        emit->failed = 1;
        rev_free_tx_undos(tx_undos, undo_count);
        return;
    }

    for (size_t tx = 0; tx < undo_count; tx++) {
        const tx_entry_t *entry = &emit->txs[tx + 1];
        if (tx_undos[tx].coin_count != entry->input_count) {
            emit->failed = 1;
            break;
        }
        for (size_t input = 0; input < entry->input_count; input++) {
            const rev_coin_t *coin = &tx_undos[tx].coins[input];
            spent_coin_export_t spent;
            memset(&spent, 0, sizeof(spent));
            memcpy(spent.block_hash, block->hash_display, 32);
            memcpy(spent.tx_hash, entry->hash_display, 32);
            spent.tx_index = tx + 1;
            spent.input_index = input;
            reverse32(spent.prev_tx_hash, entry->inputs[input].prev_txid_internal);
            spent.prev_vout = entry->inputs[input].prev_vout;
            spent.amount = coin->amount;
            spent.script_pub_key = coin->script;
            spent.script_pub_key_size = coin->script_size;
            spent.height = coin->height;
            spent.coinbase = coin->coinbase;
            export_spent_coin(&spent);
        }
    }
    if (!emit->failed) export_block_undo(block->hash_display);
    rev_free_tx_undos(tx_undos, undo_count);
}

static void free_emit(emit_ctx_t *emit)
{
    for (size_t i = 0; i < emit->tx_capacity; i++) {
        free(emit->txs[i].inputs);
    }
    free(emit->txs);
    memset(emit, 0, sizeof(*emit));
}

// --- Orchestration ---------------------------------------------------------------

int parse_blk_rev_files(FILE *blk_file, FILE *rev_file, int allow_unattributed)
{
    rev_record_t *records = NULL;
    size_t record_count = 0;
    if (rev_load_records(rev_file, &records, &record_count) != 0) {
        return 1;
    }

    // First walk: index the blocks, print nothing. It says so on stderr,
    // because silence until the second walk reads as a hang.
    fprintf(stderr, "Rev pairing: %zu records loaded, indexing blocks before printing.\n",
            record_count);
    index_ctx_t index = {0};
    blk_observer_t index_observer = {
        .ctx = &index,
        .block_begin = index_block_begin,
        .tx_begin = index_tx_begin,
    };
    export_mode_t mode = export_get_mode();
    export_set_mode(EXPORT_MODE_NONE);
    blk_set_observer(&index_observer);
    int result = parse_dat_file(blk_file);
    blk_set_observer(NULL);
    export_set_mode(mode);
    if (result != 0 || index.failed) {
        free_index(&index);
        rev_free_records(records, record_count);
        return 1;
    }

    record_match_t *matches = calloc(record_count == 0 ? 1 : record_count,
                                     sizeof(record_match_t));
    if (matches == NULL) {
        free_index(&index);
        rev_free_records(records, record_count);
        return 1;
    }
    if (match_records(records, record_count, index.blocks, index.count, matches) != 0) {
        free(matches);
        free_index(&index);
        rev_free_records(records, record_count);
        return 1;
    }

    size_t unattributed = 0;
    for (size_t r = 0; r < record_count; r++) {
        if (matches[r].matched_block >= 0) continue;
        unattributed++;
        if (matches[r].candidates_incomplete) {
            fprintf(stderr,
                    "Rev record at byte %llu could not be matched: out of memory "
                    "while listing the blocks it could belong to. Left "
                    "unattributed rather than matched against a short list.\n",
                    (unsigned long long) records[r].offset);
        } else if (matches[r].candidate_count == 0) {
            fprintf(stderr,
                    "Rev record at byte %llu matches no block in the blk file "
                    "(orphan undo data, or the wrong rev file for this blk file).\n",
                    (unsigned long long) records[r].offset);
        } else {
            fprintf(stderr,
                    "Rev record at byte %llu fits %zu blocks equally and cannot "
                    "be attributed without guessing (sibling blocks share the "
                    "checksum key).\n",
                    (unsigned long long) records[r].offset,
                    matches[r].candidate_count);
        }
    }
    size_t blocks_without_undo = 0;
    for (size_t b = 0; b < index.count; b++) {
        if (index.blocks[b].matched_record < 0) blocks_without_undo++;
    }
    fprintf(stderr,
            "Rev pairing: %zu of %zu records attributed, %zu blocks without undo data.\n",
            record_count - unattributed, record_count, blocks_without_undo);

    // Second walk: print as an unpaired crawl does, spent coins included.
    if (fseek(blk_file, 0, SEEK_SET) != 0) {
        fprintf(stderr, "Blk file is not seekable; pairing needs two walks.\n");
        result = 1;
    } else {
        emit_ctx_t emit = {
            .blocks = index.blocks,
            .block_count = index.count,
            .records = records,
        };
        blk_observer_t emit_observer = {
            .ctx = &emit,
            .tx_begin = emit_tx_begin,
            .tx_input = emit_tx_input,
            .tx_end = emit_tx_end,
            .block_end = emit_block_end,
        };
        blk_set_observer(&emit_observer);
        result = parse_dat_file(blk_file);
        blk_set_observer(NULL);
        if (emit.failed) result = 1;
        free_emit(&emit);
    }

    for (size_t r = 0; r < record_count; r++) {
        free(matches[r].candidates);
    }
    free(matches);
    free_index(&index);
    rev_free_records(records, record_count);

    if (result != 0) return result;
    if (unattributed > 0 && !allow_unattributed) return 2;
    return 0;
}
