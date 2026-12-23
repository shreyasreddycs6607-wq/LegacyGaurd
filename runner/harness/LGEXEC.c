/* Bridge from a COBOL program to LegacyGuard's stand-in for CICS, DB2, IMS and MQ (runner/region.py).
   Every parameter of the CALL goes to the Python side over a pipe; the answer says which parameters to
   overwrite and what the program should do next (the return value). Nothing is decided here. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <libcob.h>

static void all(int fd, void *buf, size_t n, int writing) {
    char *p = buf;
    while (n) {
        ssize_t k = writing ? write(fd, p, n) : read(fd, p, n);
        if (k <= 0) _exit(97);  /* the Python side is gone */
        p += k; n -= (size_t)k;
    }
}

static int fd_of(const char *name) { const char *v = getenv(name); if (!v) _exit(96); return atoi(v); }

static int bridge(const char *entry) {
    static int in = -1, out = -1;
    if (in < 0) { in = fd_of("LG_FD_IN"); out = fd_of("LG_FD_OUT"); }
    int32_t n = cob_get_num_params(), act = 0, changes = 0;
    char name[8] = {0};
    strncpy(name, entry, 8);
    all(out, name, 8, 1);
    all(out, &n, 4, 1);
    for (int i = 1; i <= n; i++) {
        int32_t head[3] = {cob_get_param_type(i), cob_get_param_scale(i), cob_get_param_size(i)};
        int numeric = (head[0] & 0x10) && head[0] != COB_TYPE_NUMERIC_EDITED;
        int64_t v = numeric ? cob_get_s64_param(i) : 0;
        all(out, head, 12, 1);
        all(out, &v, 8, 1);
        all(out, cob_get_param_data(i), (size_t)head[2], 1);
    }
    all(in, &act, 4, 0);
    all(in, &changes, 4, 0);
    while (changes-- > 0) {
        int32_t head[3];  /* parameter, 1 for a number, bytes */
        all(in, head, 12, 0);
        if (head[1]) {
            int64_t v;
            all(in, &v, 8, 0);
            cob_put_s64_param(head[0], v);
        } else {
            char *b = malloc((size_t)head[2] + 1);
            all(in, b, (size_t)head[2], 0);
            int size = cob_get_param_size(head[0]);
            memcpy(cob_get_param_data(head[0]), b, (size_t)(head[2] < size ? head[2] : size));
            free(b);
        }
    }
    return act;
}

int LGEXEC(void) { return bridge("LGEXEC"); }
int CBLTDLI(void) { return bridge("CBLTDLI"); }
int DSNTIAC(void) { return bridge("DSNTIAC"); }
int MQOPEN(void) { return bridge("MQOPEN"); }
int MQGET(void) { return bridge("MQGET"); }
int MQPUT(void) { return bridge("MQPUT"); }
int MQPUT1(void) { return bridge("MQPUT1"); }
int MQCLOSE(void) { return bridge("MQCLOSE"); }
