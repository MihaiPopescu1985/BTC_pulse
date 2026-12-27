#ifndef REV_DEBUG_H
#define REV_DEBUG_H

#include <stdio.h>

// Print every field of a rev file, record by record, in file order. This
// needs no blk file, and so cannot say which block, transaction or input a
// record belongs to: the file does not. Returns 0 on success.
int parse_rev_file(FILE *rev_file);

#endif
