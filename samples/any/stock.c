/* Stock levels. Input lines: IN item count, OUT item count, or PRICE item cents. Prints each item in the order first seen. */
#include <stdio.h>
#include <string.h>

#define MOST 50

struct item { char name[9]; int count; int cents; };

int main(void) {
    struct item items[MOST];
    char what[8], name[32];
    int used = 0, number, refused = 0;
    while (scanf("%7s %31s %d", what, name, &number) == 3) {
        int i;
        name[8] = '\0'; /* names are kept to eight characters */
        for (i = 0; i < used && strcmp(items[i].name, name) != 0; i++)
            ;
        if (i == used) {
            if (used == MOST) { refused++; continue; }
            strcpy(items[used].name, name);
            items[used].count = items[used].cents = 0;
            used++;
        }
        if (strcmp(what, "IN") == 0) items[i].count += number;
        else if (strcmp(what, "OUT") == 0) {
            if (number > items[i].count) refused++;
            else items[i].count -= number;
        }
        else if (strcmp(what, "PRICE") == 0) items[i].cents = number;
        else refused++;
    }
    long total = 0;
    for (int i = 0; i < used; i++) {
        long worth = (long)items[i].count * items[i].cents;
        total += worth;
        printf("%-8s %6d %10ld.%02ld\n", items[i].name, items[i].count, worth / 100, worth % 100);
    }
    printf("worth %ld.%02ld, refused %d\n", total / 100, total % 100, refused);
    return refused > 0 ? 2 : 0;
}
