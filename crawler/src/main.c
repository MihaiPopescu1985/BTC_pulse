#include <stdlib.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>

#include "blk_dat_parser.h"
#include "export_block.h"
#include "paired_parse.h"
#include "rev_debug.h"
#include "xor_reader.h"

// Parse a hex string like "92790676bfcf3f03" into bytes. Returns the number of
// bytes written, or -1 on a malformed string.
static int parse_hex_key(const char *hex, uint8_t *out, size_t out_cap)
{
    size_t len = strlen(hex);
    if (len % 2 != 0) return -1;
    size_t nbytes = len / 2;
    if (nbytes > out_cap) return -1;

    for (size_t i = 0; i < nbytes; i++) {
        char c1 = hex[2 * i];
        char c2 = hex[2 * i + 1];
        int hi, lo;
        if      (c1 >= '0' && c1 <= '9') hi = c1 - '0';
        else if (c1 >= 'a' && c1 <= 'f') hi = c1 - 'a' + 10;
        else if (c1 >= 'A' && c1 <= 'F') hi = c1 - 'A' + 10;
        else return -1;
        if      (c2 >= '0' && c2 <= '9') lo = c2 - '0';
        else if (c2 >= 'a' && c2 <= 'f') lo = c2 - 'a' + 10;
        else if (c2 >= 'A' && c2 <= 'F') lo = c2 - 'A' + 10;
        else return -1;
        out[i] = (uint8_t) ((hi << 4) | lo);
    }
    return (int) nbytes;
}

// Core's own naming, revNNNNN.dat, is what tells the two kinds of file
// apart: both start with the same magic number.
static int is_rev_path(const char *path)
{
    const char *base = strrchr(path, '/');
    base = base == NULL ? path : base + 1;
    return strncmp(base, "rev", 3) == 0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr,
            "Usage: %s <path-to-dat-file> [sql|debug|stats] [--xor <hexkey>|--no-xor] "
            "[--rev <rev-file>|--rev-auto] [--rev-allow-orphans] [--details]\n"
            "       %s <path-to-rev-file> debug [--xor <hexkey>|--no-xor]\n",
            argv[0], argv[0]);
        return 1;
    }

    const char *export_mode = getenv("CRAWL_EXPORT_MODE");
    if (argc >= 3 && argv[2][0] != '-') export_mode = argv[2];
    if (export_set_mode_from_string(export_mode) != 0) {
        fprintf(stderr, "Unsupported export mode '%s'. Use sql, debug or stats.\n", export_mode);
        return 1;
    }

    // Determine the obfuscation key.
    //   default : auto-load from blocks/xor.dat next to the .dat file
    //   --xor H : use the explicit hex key H
    //   --no-xor: force no de-obfuscation (read the file as-is)
    uint8_t key[64];
    size_t key_len = 0;
    int force_no_xor = 0;
    const char *explicit_hex = NULL;

    // Rev pairing is opt-in, and stays opt-in even when the rev file sits
    // beside the blk file: datagen's invocations must keep producing the
    // output they produce today, byte for byte, until datagen asks for
    // spent coins on purpose. --rev-auto only saves typing the path.
    const char *rev_path = NULL;
    int rev_auto = 0;
    int rev_allow_orphans = 0;
    int details = 0;
    char derived_rev_path[4096];

    for (int i = 2; i < argc; i++) {
        if (strcmp(argv[i], "--no-xor") == 0) {
            force_no_xor = 1;
        } else if (strcmp(argv[i], "--xor") == 0 && i + 1 < argc) {
            explicit_hex = argv[i + 1];
            i++;
        } else if (strcmp(argv[i], "--rev") == 0 && i + 1 < argc) {
            rev_path = argv[i + 1];
            i++;
        } else if (strcmp(argv[i], "--rev-auto") == 0) {
            rev_auto = 1;
        } else if (strcmp(argv[i], "--rev-allow-orphans") == 0) {
            rev_allow_orphans = 1;
        } else if (strcmp(argv[i], "--details") == 0) {
            details = 1;
        }
    }

    if (details && export_get_mode() != EXPORT_MODE_SQL) {
        fprintf(stderr, "--details adds columns to the sql output and means nothing in another mode.\n");
        return 1;
    }
    export_set_details(details);

    int rev_alone = is_rev_path(argv[1]);
    if (rev_alone && (rev_path != NULL || rev_auto)) {
        fprintf(stderr, "'%s' is a rev file. To pair it, give the blk file first.\n", argv[1]);
        return 1;
    }
    if (rev_alone && export_get_mode() != EXPORT_MODE_DEBUG) {
        // A row or a bucket needs the block and transaction, and a rev
        // file on its own names neither.
        fprintf(stderr, "A rev file on its own can only be read in debug mode. "
                        "For sql or stats, give the blk file and --rev.\n");
        return 1;
    }

    if (rev_auto && rev_path == NULL) {
        // blkNNNNN.dat -> revNNNNN.dat in the same directory: Core numbers
        // the pair together, so the name is the pairing it intends.
        const char *base = strrchr(argv[1], '/');
        base = base == NULL ? argv[1] : base + 1;
        size_t dir_len = (size_t) (base - argv[1]);
        if (strncmp(base, "blk", 3) != 0 || dir_len + strlen(base) + 1 > sizeof(derived_rev_path)) {
            fprintf(stderr, "--rev-auto needs a blkNNNNN.dat path, got '%s'.\n", argv[1]);
            return 1;
        }
        memcpy(derived_rev_path, argv[1], dir_len);
        memcpy(derived_rev_path + dir_len, "rev", 3);
        strcpy(derived_rev_path + dir_len + 3, base + 3);
        rev_path = derived_rev_path;
    }

    if (force_no_xor) {
        key_len = 0;
    } else if (explicit_hex != NULL) {
        int n = parse_hex_key(explicit_hex, key, sizeof(key));
        if (n < 0) {
            fprintf(stderr, "Invalid --xor hex key '%s'.\n", explicit_hex);
            return 1;
        }
        key_len = (size_t) n;
    } else {
        // Auto-load from blocks/xor.dat. Absent file => no obfuscation.
        key_len = sizeof(key);
        int rc = xor_load_key_for(argv[1], key, &key_len);
        if (rc < 0) {
            fprintf(stderr, "Failed to read xor.dat key.\n");
            return 1;
        }
        // rc == 1 (no xor.dat) leaves key_len = 0 => passthrough.
    }

    // Open the file through the transparent de-obfuscating wrapper.
    FILE *dat_file = xor_fopen(argv[1], key_len > 0 ? key : NULL, key_len);
    if (dat_file == NULL) {
        fprintf(stderr, "Dat file could not be opened\n");
        return 1;
    }

    int result;
    if (rev_alone) {
        result = parse_rev_file(dat_file);
    } else if (rev_path != NULL) {
        // The rev file is obfuscated with the same key as the blk file:
        // Core applies one xor.dat to the whole blocks directory.
        FILE *rev_file = xor_fopen(rev_path, key_len > 0 ? key : NULL, key_len);
        if (rev_file == NULL) {
            fprintf(stderr, "Rev file '%s' could not be opened\n", rev_path);
            fclose(dat_file);
            return 1;
        }
        result = parse_blk_rev_files(dat_file, rev_file, rev_allow_orphans);
        fclose(rev_file);
    } else {
        result = parse_dat_file(dat_file);
    }
    fclose(dat_file);

    if (result != 0) fprintf(stderr, "Parsing failed. Error code %d\n", result);
    return result;
}
