# What ranks, finds and detects, measured

Made by `python eval_ml.py` on 2026-12-28. Every number is from the made-up sample programs in this repository. It is no evidence about real mainframe code.

## Which test to look at first (a trained model)

16 programs, 401 tests, 253 single changes to the COBOL that some test notices. Each program was ranked by a model that had not seen it.

| Order | APFD (1 is best) | Changes found by the first quarter of the tests |
| --- | ---: | ---: |
| random | 0.819 | 75.5% |
| as made | 0.874 | 83.3% |
| one per field | 0.872 | 83.2% |
| one per result | 0.868 | 84.0% |
| learned | 0.824 | 74.5% |

Against the best simple order (as made) the model gains -0.050 APFD (95% interval -0.072 to -0.026); better on 2 programs, worse on 13. So the app does not use it: tests keep the order they were made in.

| Program | Tests | Changes noticed | Random | As made | One per field | One per result | Learned |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| pipeline/WITHDRAW | 23 | 12 of 12 | 0.866 | 0.928 | 0.924 | 0.924 | 0.841 |
| banking/CUSTVALID | 4 | 10 of 10 | 0.683 | 0.675 | 0.650 | 0.675 | 0.700 |
| banking/INTEREST | 18 | 11 of 15 | 0.841 | 0.927 | 0.922 | 0.932 | 0.922 |
| banking/LOANELIG | 44 | 23 of 24 | 0.782 | 0.846 | 0.857 | 0.762 | 0.729 |
| banking/TRANSFER | 34 | 24 of 25 | 0.786 | 0.914 | 0.918 | 0.888 | 0.844 |
| banking/WITHDRAW | 36 | 22 of 22 | 0.788 | 0.875 | 0.874 | 0.857 | 0.819 |
| payroll/BONUS | 22 | 16 of 18 | 0.651 | 0.795 | 0.795 | 0.750 | 0.688 |
| payroll/DEDUCT | 17 | 9 of 10 | 0.965 | 0.971 | 0.971 | 0.971 | 0.971 |
| payroll/LEAVE | 21 | 11 of 13 | 0.859 | 0.829 | 0.881 | 0.920 | 0.872 |
| payroll/OVERTIME | 25 | 16 of 17 | 0.849 | 0.910 | 0.895 | 0.900 | 0.815 |
| payroll/SALARY | 27 | 23 of 24 | 0.868 | 0.927 | 0.917 | 0.917 | 0.856 |
| insurance/CLAIM | 66 | 36 of 40 | 0.861 | 0.873 | 0.902 | 0.896 | 0.818 |
| insurance/COVERAGE | 29 | 12 of 13 | 0.836 | 0.934 | 0.865 | 0.908 | 0.836 |
| insurance/POLICYVAL | 14 | 10 of 10 | 0.751 | 0.764 | 0.800 | 0.779 | 0.750 |
| insurance/PREMIUM | 9 | 13 of 14 | 0.802 | 0.885 | 0.859 | 0.885 | 0.842 |
| insurance/RENEWAL | 12 | 5 of 6 | 0.912 | 0.925 | 0.925 | 0.925 | 0.875 |

Two versions were tried. The first knew only the input; the second also knows what the original printed and which test came first for its field and its result. Both reached 0.824. The generator already puts the ordinary case and both sides of every limit first, and a model trained on so few programs does not see that much.

## Finding the code for a rule (no training)

48 rules in the policies' words, over the three sample companies.

| Method | Right passage in the first 5 | MRR at 10 |
| --- | ---: | ---: |
| Words only (BM25) | 47.9% | 0.237 |
| Concept vectors only | 14.6% | 0.093 |
| Both, as the app searches | 27.1% | 0.158 |

For these questions the search by words alone is better than the mix that the app uses. The questions share many words with the code, which favours BM25, and there are few of them, so the default was left alone until there are questions from real users.

## Secrets and personal data (fixed patterns, no model)

400 made-up lines. Precision 100.0%, recall 81.8%. The 40 missed lines hold a password that nothing around it names as one. The lines were written by the same people as the patterns, so real code will do worse. Masking lowers the risk; it does not replace a private mode.
