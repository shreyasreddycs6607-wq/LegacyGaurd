/* Stand-in for IBM Language Environment's CEEDAYS: date string + picture string -> Lilian day number.
   Feedback codes are the CEE2507-CEE2520 tokens that CSUTLDTC tests for. Supports the picture
   tokens YYYY, YY, MM, DD and DDD; any other character in the picture is a separator that the date
   must have in the same place. */
#include <string.h>

static const unsigned char OK[8] = {0, 0, 0, 0, 0, 0, 0, 0};
#define CEE(n) {0x00, 0x03, (n) >> 8, (n) & 0xFF, 0x59, 0xC3, 0xC5, 0xC5}
static const unsigned char INSUFFICIENT[8] = CEE(2507), BAD_VALUE[8] = CEE(2508), RANGE[8] = CEE(2513),
    BAD_MONTH[8] = CEE(2517), BAD_PIC[8] = CEE(2518), NON_NUMERIC[8] = CEE(2520);

static int vlen(const unsigned char *v) { int n = (v[0] << 8) | v[1]; return n < 0 || n > 256 ? 0 : n; }
static int trimmed(const unsigned char *s, int n) { while (n > 0 && (s[n - 1] == ' ' || s[n - 1] == 0)) n--; return n; }
static int leap(long y) { return (y % 4 == 0 && y % 100 != 0) || y % 400 == 0; }
static long days_from_civil(long y, long m, long d) {   /* days since 1970-01-01 */
    y -= m <= 2; long era = (y >= 0 ? y : y - 399) / 400; long yoe = y - era * 400;
    long doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1; long doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + doe - 719468;
}
static void set(unsigned char *fc, const unsigned char *tok) { memcpy(fc, tok, 8); memset(fc + 8, 0, 4); }

int CEEDAYS(unsigned char *date, unsigned char *pic, unsigned char *lilian, unsigned char *fc) {
    static const int mdays[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    const unsigned char *d = date + 2, *p = pic + 2;
    int dn = trimmed(d, vlen(date)), pn = trimmed(p, vlen(pic));
    long y = -1, m = -1, dd = -1, ddd = -1, out = 0;
    memset(lilian, 0, 4);
    if (pn == 0) { set(fc, BAD_PIC); return 0; }
    if (dn < pn) { set(fc, INSUFFICIENT); return 0; }
    for (int i = 0; i < pn;) {
        int w = 0; long *dst = 0;
        if (!strncmp((const char *)p + i, "YYYY", 4)) { w = 4; dst = &y; }
        else if (!strncmp((const char *)p + i, "DDD", 3)) { w = 3; dst = &ddd; }
        else if (!strncmp((const char *)p + i, "YY", 2)) { w = 2; dst = &y; }
        else if (!strncmp((const char *)p + i, "MM", 2)) { w = 2; dst = &m; }
        else if (!strncmp((const char *)p + i, "DD", 2)) { w = 2; dst = &dd; }
        else if ((p[i] >= 'A' && p[i] <= 'Z') || (p[i] >= 'a' && p[i] <= 'z')) { set(fc, BAD_PIC); return 0; }
        if (!w) { i++; continue; }
        long v = 0;
        for (int k = 0; k < w; k++) {
            if (d[i + k] < '0' || d[i + k] > '9') { set(fc, NON_NUMERIC); return 0; }
            v = v * 10 + (d[i + k] - '0');
        }
        if (w == 2 && dst == &y) v += v < 50 ? 2000 : 1900;
        *dst = v; i += w;
    }
    if (y < 0 || (m < 0 && ddd < 0) || (m >= 0 && dd < 0)) { set(fc, BAD_PIC); return 0; }
    if (ddd >= 0) {
        if (ddd < 1 || ddd > 365 + leap(y)) { set(fc, BAD_VALUE); return 0; }
        out = days_from_civil(y, 1, 1) + ddd - 1;
    } else {
        if (m < 1 || m > 12) { set(fc, BAD_MONTH); return 0; }
        if (dd < 1 || dd > mdays[m - 1] + (m == 2 && leap(y))) { set(fc, BAD_VALUE); return 0; }
        out = days_from_civil(y, m, dd);
    }
    out -= days_from_civil(1582, 10, 14);           /* Lilian day 1 is 15 October 1582 */
    if (out < 1 || y > 9999) { set(fc, RANGE); return 0; }
    lilian[0] = out >> 24; lilian[1] = out >> 16; lilian[2] = out >> 8; lilian[3] = out;
    set(fc, OK);
    return 0;
}
