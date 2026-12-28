# Three made-up companies

A bank, a payroll department and an insurer. Every company, policy and number here is fictional and made for LegacyGuard.

| Folder | What is in it |
| --- | --- |
| `programs/` | Six COBOL programs: an entry program and the five it calls |
| `copybooks/` | Record layouts, and one copybook with the limits and rates |
| `documents/` | Business policies in plain words. A `Limits` table names the field of each limit |
| `revisions/` | Proposed policies that differ from the code on purpose |
| `test_data/test_suite.json` | Test inputs, without expected results |

Fixed-format COBOL for GnuCOBOL 3.1. Each program reads one value per line from standard input and prints `NAME: value`.
Every program runs on its own; the entry program reads a service code first and needs the others as modules.

```
cobc -x -std=ibm -I banking/copybooks -o WITHDRAW banking/programs/WITHDRAW.cbl
printf 'S\nA\n1500.00\n0.00\n500.00\n' | ./WITHDRAW

cobc -m -std=ibm -I banking/copybooks -o modules/WITHDRAW.so banking/programs/WITHDRAW.cbl
cobc -x -std=ibm -I banking/copybooks -o BANKMAIN banking/programs/BANKMAIN.cbl
printf 'W\nS\nA\n1500.00\n0.00\n500.00\n' | COB_LIBRARY_PATH=modules ./BANKMAIN
```

The expected results and the expected rules are in `../evaluation_only/`. The app never reads that folder.
