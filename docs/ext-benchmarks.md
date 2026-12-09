# External benchmarks for comparison

Assessed 9 Dec 2026. What this is, and what it is not: it checks LegacyGuard's **compiler setup** (`cobc -std=ibm -fsign=EBCDIC`) on public COBOL tasks. It does **not** evaluate test generation; Gemini and the Generate step are not involved.

## Licences (read before use)

| Benchmark | Source | Licence found | How checked |
|---|---|---|---|
| COBOL-JavaTrans (143 tasks, 807 test programs) | https://github.com/COBOL-Coder/COBOL-Coder, file `evaluation/data/COBOL-JavaTrans.jsonl` | Apache-2.0 (repo licence) | GitHub API on the repo, 9 Dec 2026 |
| COBOLCodeBench (46 tasks) | https://huggingface.co/datasets/harshini-kumar/CobolCodeBench | `apache-2.0` (dataset card) | Hugging Face API card data, 9 Dec 2026 |

Caveats: JavaTrans task ids look like `HumanEval/0`, so part of its content derives from the HumanEval set, whose own licence I did not check here. The paper (https://arxiv.org/abs/2604.03986) was not read. Neither dataset is committed to this repo: [`scripts/fetch_benchmarks.sh`](../scripts/fetch_benchmarks.sh) downloads them into `scripts/_fetched/benchmarks/` (git-ignored through `scripts/.gitignore`).

## What the data looks like (measured)

- **JavaTrans**: 143 rows. Each has a COBOL reference solution (a callable subprogram with LINKAGE arguments) and 1 to 26 test programs; each test program `CALL`s the solution and writes its answer to a `.TXT` file, with the expected value and type (Int, Bool, String, Float, or a list of these) given alongside. 807 tests in total.
- **COBOLCodeBench**: 46 rows. Each has a reference program that reads named input files and writes named output files, with the expected output text.

Neither is a batch file program from a legacy codebase, so neither goes through the Load, Analyze, Generate flow. They are small standalone tasks.

## How to run

```powershell
bash scripts/fetch_benchmarks.sh
python eval/external.py --n 10
```

Needs `cobc` 3.1.2 on PATH (WSL Ubuntu or Linux: `sudo apt install gnucobol3 gcc`). It uses the first N tasks of each file, so reruns are identical, and works offline once fetched. Output goes to `eval/external.json` and `eval/external.md`: tasks run, compiled, and passed their own tests. Passed for JavaTrans means every test program for that task matched its expected value; for COBOLCodeBench it means every expected output file matched after ignoring trailing spaces and line endings.

The flags are ours (`-std=ibm -fsign=EBCDIC`), not the benchmark authors' (the CobolEval script in that repo uses plain `cobc -w -fformat=variable -x`), so a lower pass rate than theirs can come from the stricter dialect, not a wrong answer. Change `FLAGS` at the top of `eval/external.py` to compare.

## Results

**Not run.** This machine has no `cobc` or `gcc` (WSL Ubuntu without sudo, Docker not running), so there are no numbers for the 10-task samples. `eval/external.json` and `eval/external.md` were deliberately not created. The helpers (value parsing, comparison, report formatting) are covered by `tests/test_external_bench.py` using a fake compiler, which proves the logic, not that any COBOL program compiles.
