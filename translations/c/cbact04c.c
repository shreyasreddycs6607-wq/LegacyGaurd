/* C translation of CBACT04C, the monthly interest calculator.
   Each argument is a folder holding TCATBALF, XREFFILE, DISCGRP and ACCTFILE, one fixed-width record per line.
   Writes OUT.TRANSACT, OUT.ACCTFILE and RC (the return code) there. All amounts are whole cents. */
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PARM_DATE "2022071800"
static const char PLUS[] = "{ABCDEFGHI", MINUS[] = "}JKLMNOPQR"; /* the last digit carries the sign */

typedef struct { char *text; int order; } Record;
typedef struct { Record *rows; int count, width, key; } File; /* rows in key order; no rows pointer: no such file */

static void stop(const char *why) { fprintf(stderr, "%s\n", why); exit(2); }

static long long number(const char *s, int width) {
    long long n = 0;
    for (int i = 0; i < width - 1; i++) {
        if (!isdigit((unsigned char)s[i])) stop("not a number");
        n = n * 10 + (s[i] - '0');
    }
    char last = s[width - 1];
    const char *plus = last ? strchr(PLUS, last) : NULL, *minus = last ? strchr(MINUS, last) : NULL;
    if (plus) return n * 10 + (plus - PLUS);
    if (minus) return -(n * 10 + (minus - MINUS));
    if (!isdigit((unsigned char)last)) stop("not a number");
    return n * 10 + (last - '0');
}

static void put_signed(char *to, long long value, int width) {
    char s[32];
    snprintf(s, sizeof s, "%0*lld", width, llabs(value));
    s[width - 1] = (value < 0 ? MINUS : PLUS)[s[width - 1] - '0'];
    memcpy(to, s, width);
}

static long long monthly_interest(long long balance, long long rate) {
    return balance * rate / 120000; /* whole-number division cuts the rest off, like COMPUTE without ROUNDED */
}

static int sort_key;
static int by_key(const void *a, const void *b) {
    const Record *x = a, *y = b;
    int c = memcmp(x->text, y->text, sort_key);
    return c ? c : x->order - y->order;
}

static File load(const char *dir, const char *name, int width, int key) {
    char path[4096];
    File f = {NULL, 0, width, key};
    snprintf(path, sizeof path, "%s/%s", dir, name);
    FILE *in = fopen(path, "rb");
    if (!in) return f;
    int room = 64;
    f.rows = malloc(room * sizeof *f.rows);
    for (;;) {
        char *text = malloc(width + 1);
        if (!text || !f.rows) stop("out of memory");
        if (fread(text, 1, width + 1, in) != (size_t)width + 1) { free(text); break; }
        if (text[width] != '\n') stop("record of the wrong length");
        if (f.count == room) f.rows = realloc(f.rows, (room *= 2) * sizeof *f.rows);
        f.rows[f.count] = (Record){text, f.count};
        f.count++;
    }
    fclose(in);
    sort_key = key;
    qsort(f.rows, f.count, sizeof *f.rows, by_key);
    int kept = 0; /* an indexed file refuses a second record with the same key */
    for (int i = 0; i < f.count; i++) {
        if (kept && !memcmp(f.rows[kept - 1].text, f.rows[i].text, key)) free(f.rows[i].text);
        else f.rows[kept++] = f.rows[i];
    }
    f.count = kept;
    return f;
}

static void drop(File *f) {
    for (int i = 0; i < f->count; i++) free(f->rows[i].text);
    free(f->rows);
}

static char *find(const File *f, const char *key) {
    int low = 0, high = f->count - 1;
    while (low <= high) {
        int mid = (low + high) / 2, c = memcmp(f->rows[mid].text, key, f->key);
        if (!c) return f->rows[mid].text;
        if (c < 0) low = mid + 1; else high = mid - 1;
    }
    return NULL;
}

/* Neither a card nor its account may repeat, so the first record in the file wins. */
static int by_order(const void *a, const void *b) { return ((const Record *)a)->order - ((const Record *)b)->order; }

static const char *card_of(const File *cards, const char *id) {
    for (int i = 0; i < cards->count; i++)
        if (!memcmp(cards->rows[i].text + 25, id, 11)) return cards->rows[i].text;
    return NULL;
}

static void post(char *a, long long total) {
    put_signed(a + 12, (number(a + 12, 12) + total) % 1000000000000LL, 12);
    put_signed(a + 78, 0, 12);
    put_signed(a + 90, 0, 12);
}

static int calculate(const File *balances, const File *cards, const File *rates, const File *accounts, FILE *out) {
    char *account = NULL;
    const char *card = NULL;
    long long total = 0;
    int count = 0;
    for (int i = 0; i < balances->count; i++) {
        const char *b = balances->rows[i].text;
        if (!account || memcmp(account, b, 11)) {
            if (account) post(account, total);
            total = 0;
            account = find(accounts, b);
            card = card_of(cards, b);
            if (!account || !card) return 16;
        }
        char key[17], text[32], amount[12] = "";
        snprintf(key, sizeof key, "%.10s%.6s", account + 112, b + 11);
        const char *r = find(rates, key);
        if (!r) {
            memcpy(key, "DEFAULT   ", 10);
            if (!(r = find(rates, key))) return 16;
        }
        long long rate = number(r + 16, 6);
        if (rate == 0) continue;
        long long interest = monthly_interest(number(b + 17, 11), rate) % 100000000000LL;
        total = (total + interest) % 100000000000LL; /* S9(9)V99: a longer result loses its leading digits */
        put_signed(amount, interest, 11);
        snprintf(text, sizeof text, "Int. for a/c %.11s", b);
        fprintf(out, "%s%06d010005%-10s%-100s%s%09d%110s%.16s%72s\n", PARM_DATE, ++count, "System", text, amount, 0, "", card, "");
    }
    return 0; /* as in the original, the last account is never updated: its loop ends first */
}

static FILE *create(const char *dir, const char *name) {
    char path[4096];
    snprintf(path, sizeof path, "%s/%s", dir, name);
    return fopen(path, "wb");
}

static void run(const char *dir) {
    File balances = load(dir, "TCATBALF", 50, 17), cards = load(dir, "XREFFILE", 50, 16);
    File rates = load(dir, "DISCGRP", 50, 16), accounts = load(dir, "ACCTFILE", 300, 11);
    if (cards.rows) qsort(cards.rows, cards.count, sizeof *cards.rows, by_order);
    FILE *out = create(dir, "OUT.TRANSACT");
    int rc = 16; /* a file that cannot be opened stops the program */
    if (balances.rows && cards.rows && rates.rows && accounts.rows && out)
        rc = calculate(&balances, &cards, &rates, &accounts, out);
    if (out) fclose(out);
    if (accounts.rows) {
        FILE *f = create(dir, "OUT.ACCTFILE");
        if (!f) stop("cannot write OUT.ACCTFILE");
        for (int i = 0; i < accounts.count; i++) fprintf(f, "%.300s\n", accounts.rows[i].text);
        fclose(f);
    }
    drop(&balances); drop(&cards); drop(&rates); drop(&accounts);
    FILE *f = create(dir, "RC");
    if (!f) stop("cannot write RC");
    fprintf(f, "%d", rc);
    fclose(f);
}

int main(int argc, char **argv) {
    for (int i = 1; i < argc; i++) run(argv[i]);
    return 0;
}
