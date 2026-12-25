// Tests for reading a rev file on its own.
//
// The records are byte strings with the expected text written out beside
// them, so the output is held to the file format and not to the parser.

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "rev_debug.h"

static int failures = 0;

#define CHECK(condition, label) do { \
    if (!(condition)) { \
        fprintf(stderr, "[FAIL] %s (%s:%d)\n", label, __FILE__, __LINE__); \
        failures++; \
    } \
} while (0)

#define FAKE_CHECKSUM "000102030405060708090A0B0C0D0E0F101112131415161718191A1B1C1D1E1F"

// Main chain block 170: the first spend, of block 9's coinbase output.
#define FIRST_SPEND_KEY_X "11DB93E1DCDB8A016B49840F8C53BC1EB68A382E97B1482ECAD7B148A6909A5C"
#define FIRST_SPEND_KEY_Y "B2E0EADDFB84CCF9744464F82E160BFA9B8B64F9D4C03F999B8643F656B412A3"
#define FIRST_SPEND_CHECKSUM "1825EE89BB31DD49E9D16073ED103186680543E17BBA9E5DA7B32D449FFF94F4"
static const char FIRST_SPEND[] =
    "F9BEB4D9" "26000000" "01" "01" "13" "00" "32" "05" FIRST_SPEND_KEY_X FIRST_SPEND_CHECKSUM;
static const char FIRST_SPEND_TEXT[] =
    "Parsed magic number: F9BEB4D9\n"
    "Parsed undo size: 26000000\n"
    "Parsed undo transaction count: 00000000000000000001\n"
    "Parsed spent coin count: 00000000000000000001\n"
    "Parsed height and coinbase code: 13\n"
    "Decoded height: 00000000000000000009\n"
    "Decoded coinbase: 00000000000000000001\n"
    "Parsed version dummy: 00\n"
    "Parsed compressed amount: 32\n"
    "Decoded amount: 00000000005000000000\n"
    "Parsed script type: 05\n"
    "Parsed compressed script: " FIRST_SPEND_KEY_X "\n"
    "Decoded public key size: 00000000000000000067\n"
    "Decoded script public key: 4104" FIRST_SPEND_KEY_X FIRST_SPEND_KEY_Y "AC\n"
    "Parsed undo checksum: " FIRST_SPEND_CHECKSUM "\n";

// A block with only a coinbase transaction spends nothing.
static const char EMPTY[] = "F9BEB4D9" "01000000" "00" FAKE_CHECKSUM;
static const char EMPTY_TEXT[] =
    "Parsed magic number: F9BEB4D9\n"
    "Parsed undo size: 01000000\n"
    "Parsed undo transaction count: 00000000000000000000\n"
    "Parsed undo checksum: " FAKE_CHECKSUM "\n";

// Two transactions: a coin whose code and amount take several bytes, then a
// coin from height 0, which stores no dummy, holding a one-byte raw script.
#define HASH160 "B8DA78F3B1A02948D050FA6FFDFE5C960F6AA527"
static const char MIXED[] =
    "F9BEB4D9" "22000000" "02"
    "01" "86CE00" "00" "8048" "00" HASH160
    "01" "00" "00" "07" "51"
    FAKE_CHECKSUM;
static const char MIXED_TEXT[] =
    "Parsed magic number: F9BEB4D9\n"
    "Parsed undo size: 22000000\n"
    "Parsed undo transaction count: 00000000000000000002\n"
    "Parsed spent coin count: 00000000000000000001\n"
    "Parsed height and coinbase code: 86CE00\n"
    "Decoded height: 00000000000000062400\n"
    "Decoded coinbase: 00000000000000000000\n"
    "Parsed version dummy: 00\n"
    "Parsed compressed amount: 8048\n"
    "Decoded amount: 00000000020000000000\n"
    "Parsed script type: 00\n"
    "Parsed compressed script: " HASH160 "\n"
    "Decoded public key size: 00000000000000000025\n"
    "Decoded script public key: 76A914" HASH160 "88AC\n"
    "Parsed spent coin count: 00000000000000000001\n"
    "Parsed height and coinbase code: 00\n"
    "Decoded height: 00000000000000000000\n"
    "Decoded coinbase: 00000000000000000000\n"
    "Parsed compressed amount: 00\n"
    "Decoded amount: 00000000000000000000\n"
    "Parsed script type: 07\n"
    "Parsed compressed script: 51\n"
    "Decoded public key size: 00000000000000000001\n"
    "Decoded script public key: 51\n"
    "Parsed undo checksum: " FAKE_CHECKSUM "\n";

static void put_hex(FILE *file, const char *hex)
{
    for (size_t i = 0; hex[i] != '\0'; i += 2) {
        unsigned int byte = 0;
        sscanf(hex + i, "%2x", &byte);
        fputc((int) byte, file);
    }
}

// Parse with stdout captured, because the text goes straight to fd 1.
static char *run(FILE *rev, int *result)
{
    rewind(rev);
    fflush(stdout);
    int saved = dup(STDOUT_FILENO);
    FILE *captured = tmpfile();
    dup2(fileno(captured), STDOUT_FILENO);
    *result = parse_rev_file(rev);
    dup2(saved, STDOUT_FILENO);
    close(saved);
    fclose(rev);

    fseek(captured, 0, SEEK_END);
    long size = ftell(captured);
    rewind(captured);
    char *text = calloc(1, (size_t) size + 1);
    CHECK(fread(text, 1, (size_t) size, captured) == (size_t) size, "captured output is readable");
    fclose(captured);
    return text;
}

static void test_every_field_in_file_order(void)
{
    char expected[8192];
    snprintf(expected, sizeof(expected), "%s%s%s", EMPTY_TEXT, FIRST_SPEND_TEXT, MIXED_TEXT);

    FILE *rev = tmpfile();
    put_hex(rev, EMPTY);
    put_hex(rev, FIRST_SPEND);
    put_hex(rev, MIXED);
    for (int i = 0; i < 64; i++) fputc(0, rev); // preallocated tail
    int result;
    char *text = run(rev, &result);
    CHECK(result == 0, "a whole file is read without an error");
    CHECK(strcmp(text, expected) == 0, "every field is printed, in file order");
    free(text);
}

static void test_truncated_file_fails(void)
{
    char cut[sizeof(FIRST_SPEND)];
    strcpy(cut, FIRST_SPEND);
    cut[strlen(cut) - 2] = '\0';
    FILE *rev = tmpfile();
    put_hex(rev, cut);
    int result;
    char *text = run(rev, &result);
    CHECK(result != 0, "a truncated file is an error");
    CHECK(text[0] == '\0', "a truncated record is not printed");
    free(text);
}

static void test_failed_write_is_reported(void)
{
    FILE *rev = tmpfile();
    put_hex(rev, FIRST_SPEND);
    rewind(rev);
    fflush(stdout);
    int saved = dup(STDOUT_FILENO);
    close(STDOUT_FILENO);
    int result = parse_rev_file(rev);
    dup2(saved, STDOUT_FILENO);
    close(saved);
    fclose(rev);
    CHECK(result != 0, "output that cannot be written is an error");
}

int main(void)
{
    test_every_field_in_file_order();
    test_truncated_file_fails();
    test_failed_write_is_reported();

    if (failures > 0) {
        fprintf(stderr, "test_rev_debug: %d failure(s)\n", failures);
        return 1;
    }
    printf("test_rev_debug: all tests passed\n");
    return 0;
}
