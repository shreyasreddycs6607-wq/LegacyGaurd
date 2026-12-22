/* Makes one kind of file operation fail, so a program's own I/O error handling can be tested. The COBOL
   is not changed: this library is preloaded (LD_PRELOAD) and answers instead of libcob.
   LG_IO_FAULT="<SELECT name>:<OPEN|READ|WRITE|REWRITE|START|DELETE|CLOSE>:<two-character file status>[:<n>]". Every such
   operation on that file fails, or with n only the nth different statement in the program that does it. A failed CLOSE still closes the file first, so what was written is kept.
   The file io_fault_fired in the working folder says that the operation really happened. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <libcob.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int fails(cob_file *f, cob_field *st, const char *op, void *statement) {
    static void *seen[64];
    static int nseen;
    const char *want = getenv("LG_IO_FAULT");
    char head[128];
    int n, i;
    if (!want || !f || !st || !f->select_name) return 0;   /* st is NULL when libcob closes files at exit */
    n = snprintf(head, sizeof head, "%s:%s:", f->select_name, op);
    if (n >= (int)sizeof head || strncmp(want, head, n) || strlen(want + n) < 2) return 0;
    if (want[n + 2] != ':') return 1;
    for (i = 0; i < nseen && seen[i] != statement; i++) ;
    if (i == nseen && nseen < 64) seen[nseen++] = statement;
    return i + 1 == atoi(want + n + 3);
}

static void fail(cob_file *f, cob_field *st) {
    const char *status = strchr(strchr(getenv("LG_IO_FAULT"), ':') + 1, ':') + 1;
    FILE *mark = fopen("io_fault_fired", "w");
    if (mark) fclose(mark);
    cob_set_exception(COB_EC_I_O_PERMANENT_ERROR);
    cob_get_global_ptr()->cob_error_file = f;
    if (f->file_status) memcpy(f->file_status, status, 2);
    memcpy(st->data, status, 2);
}

#define REAL(name, args) static void (*real) args; if (!real) *(void **)&real = dlsym(RTLD_NEXT, #name)

void cob_open(cob_file *f, const int mode, const int share, cob_field *st) {
    REAL(cob_open, (cob_file *, const int, const int, cob_field *));
    if (fails(f, st, "OPEN", __builtin_return_address(0))) fail(f, st); else real(f, mode, share, st);
}
void cob_close(cob_file *f, cob_field *st, const int opt, const int remfil) {
    REAL(cob_close, (cob_file *, cob_field *, const int, const int));
    real(f, st, opt, remfil);
    if (fails(f, st, "CLOSE", __builtin_return_address(0))) fail(f, st);
}
void cob_read(cob_file *f, cob_field *key, cob_field *st, const int opts) {
    REAL(cob_read, (cob_file *, cob_field *, cob_field *, const int));
    if (fails(f, st, "READ", __builtin_return_address(0))) fail(f, st); else real(f, key, st, opts);
}
void cob_read_next(cob_file *f, cob_field *st, const int opts) {
    REAL(cob_read_next, (cob_file *, cob_field *, const int));
    if (fails(f, st, "READ", __builtin_return_address(0))) fail(f, st); else real(f, st, opts);
}
void cob_write(cob_file *f, cob_field *rec, const int opt, cob_field *st, const unsigned int eop) {
    REAL(cob_write, (cob_file *, cob_field *, const int, cob_field *, const unsigned int));
    if (fails(f, st, "WRITE", __builtin_return_address(0))) fail(f, st); else real(f, rec, opt, st, eop);
}
void cob_rewrite(cob_file *f, cob_field *rec, const int opt, cob_field *st) {
    REAL(cob_rewrite, (cob_file *, cob_field *, const int, cob_field *));
    if (fails(f, st, "REWRITE", __builtin_return_address(0))) fail(f, st); else real(f, rec, opt, st);
}
void cob_start(cob_file *f, const int cond, cob_field *key, cob_field *size, cob_field *st) {
    REAL(cob_start, (cob_file *, const int, cob_field *, cob_field *, cob_field *));
    if (fails(f, st, "START", __builtin_return_address(0))) fail(f, st); else real(f, cond, key, size, st);
}
void cob_delete(cob_file *f, cob_field *st) {
    REAL(cob_delete, (cob_file *, cob_field *));
    if (fails(f, st, "DELETE", __builtin_return_address(0))) fail(f, st); else real(f, st);
}
