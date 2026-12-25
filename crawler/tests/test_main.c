#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int g_parse_called = 0;
static int g_parse_return = 0;
static int g_mode_called = 0;
static char g_last_mode[32];

int parse_dat_file(FILE *dat_file)
{
    g_parse_called++;
    if (dat_file == NULL)
    {
        return 99;
    }
    return g_parse_return;
}

static int g_rev_parse_called = 0;

int parse_blk_rev_files(FILE *blk_file, FILE *rev_file, int allow_unattributed)
{
    (void) blk_file;
    (void) rev_file;
    (void) allow_unattributed;
    g_rev_parse_called++;
    return 0;
}

static int g_rev_alone_called = 0;

int parse_rev_file(FILE *rev_file)
{
    g_rev_alone_called++;
    return rev_file == NULL ? 99 : 0;
}

int export_set_mode_from_string(const char *mode)
{
    g_mode_called++;
    if (mode == NULL) {
        g_last_mode[0] = '\0';
    } else {
        strncpy(g_last_mode, mode, sizeof(g_last_mode) - 1);
        g_last_mode[sizeof(g_last_mode) - 1] = '\0';
    }
    return 0;
}

#include "../src/export_block.h"

export_mode_t export_get_mode(void)
{
    return strcmp(g_last_mode, "debug") == 0 ? EXPORT_MODE_DEBUG : EXPORT_MODE_SQL;
}

static int g_details = 0;

void export_set_details(int enabled)
{
    g_details = enabled;
}

#define main crawler_main
#include "../src/main.c"
#undef main

static int failures = 0;

static void expect_int(const char *label, int expected, int actual)
{
    if (expected != actual)
    {
        fprintf(stderr, "[FAIL] %s: expected %d got %d\n", label, expected, actual);
        failures++;
    }
}

static void test_main_without_arg(void)
{
    char *argv[] = {(char *) "crawl", NULL};
    g_parse_called = 0;
    g_parse_return = 0;
    g_mode_called = 0;
    g_last_mode[0] = '\0';

    expect_int("main without arg return", 1, crawler_main(1, argv));
    expect_int("main without arg parse call", 0, g_parse_called);
    expect_int("main without arg mode call", 0, g_mode_called);
}

static void test_main_with_missing_file(void)
{
    char *argv[] = {(char *) "crawl", (char *) "tests/does-not-exist.dat", NULL};
    g_parse_called = 0;
    g_parse_return = 0;
    g_mode_called = 0;
    g_last_mode[0] = '\0';

    expect_int("main missing file return", 1, crawler_main(2, argv));
    expect_int("main missing file parse call", 0, g_parse_called);
    expect_int("main missing file mode call", 1, g_mode_called);
}

static void test_main_with_existing_file(void)
{
    char *argv[] = {(char *) "crawl", (char *) "tests/blk01985.dat", NULL};
    g_parse_called = 0;
    g_parse_return = 7;
    g_mode_called = 0;
    g_last_mode[0] = '\0';

    expect_int("main existing file return", 7, crawler_main(2, argv));
    expect_int("main existing file parse call", 1, g_parse_called);
    expect_int("main existing file mode call", 1, g_mode_called);
}

static void test_main_with_explicit_mode(void)
{
    char *argv[] = {(char *) "crawl", (char *) "tests/blk01985.dat", (char *) "debug", NULL};
    g_parse_called = 0;
    g_parse_return = 0;
    g_mode_called = 0;
    g_last_mode[0] = '\0';

    expect_int("main explicit mode return", 0, crawler_main(3, argv));
    expect_int("main explicit mode parse call", 1, g_parse_called);
    expect_int("main explicit mode mode call", 1, g_mode_called);
    if (strcmp(g_last_mode, "debug") != 0) {
        fprintf(stderr, "[FAIL] main explicit mode value: expected debug got %s\n", g_last_mode);
        failures++;
    }
}

static void test_main_with_details(void)
{
    char *plain[] = {(char *) "crawl", (char *) "tests/blk01985.dat", (char *) "sql", NULL};
    char *sql[] = {(char *) "crawl", (char *) "tests/blk01985.dat", (char *) "sql", (char *) "--details", NULL};
    char *debug[] = {(char *) "crawl", (char *) "tests/blk01985.dat", (char *) "debug", (char *) "--details", NULL};
    g_parse_called = 0;
    g_parse_return = 0;

    expect_int("details in sql return", 0, crawler_main(4, sql));
    expect_int("details are asked for", 1, g_details);
    expect_int("plain sql return", 0, crawler_main(3, plain));
    expect_int("details are off by default", 0, g_details);
    expect_int("details in debug are refused", 1, crawler_main(4, debug));
    expect_int("the refused run reads nothing", 2, g_parse_called);
}

static void test_main_with_rev_file_alone(void)
{
    char dir[] = "/tmp/crawl-main-XXXXXX";
    char path[64];
    if (mkdtemp(dir) == NULL) {
        expect_int("temp dir", 0, 1);
        return;
    }
    snprintf(path, sizeof(path), "%s/rev00000.dat", dir);
    FILE *file = fopen(path, "wb");
    if (file != NULL) fclose(file);

    char *debug[] = {(char *) "crawl", path, (char *) "debug", (char *) "--no-xor", NULL};
    char *sql[] = {(char *) "crawl", path, (char *) "sql", (char *) "--no-xor", NULL};
    char *paired[] = {(char *) "crawl", path, (char *) "debug", (char *) "--rev", path, NULL};
    g_parse_called = 0;
    g_rev_parse_called = 0;
    g_rev_alone_called = 0;

    expect_int("rev alone in debug return", 0, crawler_main(4, debug));
    expect_int("rev alone in debug is read", 1, g_rev_alone_called);
    expect_int("rev alone in sql is refused", 1, crawler_main(4, sql));
    expect_int("rev in place of the blk is refused", 1, crawler_main(5, paired));
    expect_int("refused rev files are not read", 1, g_rev_alone_called);
    expect_int("rev file never reaches the blk parser", 0, g_parse_called + g_rev_parse_called);

    remove(path);
    remove(dir);
}

int main(void)
{
    test_main_without_arg();
    test_main_with_missing_file();
    test_main_with_existing_file();
    test_main_with_explicit_mode();
    test_main_with_details();
    test_main_with_rev_file_alone();

    if (failures != 0)
    {
        fprintf(stderr, "test_main: %d failure(s)\n", failures);
        return 1;
    }

    printf("test_main: all tests passed\n");
    return 0;
}
