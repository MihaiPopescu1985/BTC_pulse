#ifndef PAIRED_PARSE_H
#define PAIRED_PARSE_H

#include <stddef.h>
#include <stdio.h>

// Parse a blk file together with its rev file, attributing every spent
// coin to the block, transaction and input that spent it.
//
// The blk file is walked twice. The first walk prints nothing and only
// indexes each block's hash, parent hash and transaction/input shape;
// the rev records are then matched against that index, and only a record
// whose shape fits a block *and* whose checksum verifies against the
// block's parent hash is attributed to it. The second walk prints exactly
// what an unpaired crawl prints, with each block's spent coins following
// its transactions. Two walks are the price of never printing an
// attribution that has not been verified, and of holding only shapes --
// not every input of every block -- in memory.
//
// A record that matches no block, or that matches two blocks equally
// (siblings share a parent, so the checksum cannot separate them), is
// reported on stderr and not attributed: guessing would put wrong coins
// in a dataset that exists to be checked. Blocks with no record are not
// an error -- a block Core never connected has no undo data, and the
// genesis block never had any.
//
// Returns 0 when every record was attributed, 2 when some record was
// left unattributed (unless allow_unattributed downgrades that to a
// warning), and 1 on a parse or I/O error. Both files are rewound by the
// caller between walks; they must be seekable, as xor_reader's are.
int parse_blk_rev_files(FILE *blk_file, FILE *rev_file, int allow_unattributed);

// How the candidate lists are grown, named so a test can make it fail.
// An allocation failure there is the one way a record's candidates can be
// fewer than the blocks that actually fit it, and a short list is worse
// than no list: it can leave a wrong block looking like the only one. The
// behaviour is worth proving rather than asserting, and the failure cannot
// be reached from outside -- every other allocation here is a different
// call that a linker interposer could not tell apart by size.
extern void *(*paired_parse_realloc)(void *pointer, size_t size);

// How many checksums matching has computed, counted so a test can hold the
// cost of pairing down without timing it. Never reset here.
extern size_t paired_parse_checksum_checks;

#endif
