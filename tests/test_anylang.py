"""Programs in any supported language: compiled, run on standard input and files, kept apart from the server, compared."""
import os

import pytest

from runner import anylang
from runner.anylang import BuildError, Program, difference
from runner.paths import ROOT

# The same small program ten times: add up the numbers it reads, write the count to a file, stop with 3 on a bad line.
SUM = {
    "cobol": """IDENTIFICATION DIVISION.
PROGRAM-ID. MAIN.
ENVIRONMENT DIVISION.
INPUT-OUTPUT SECTION.
FILE-CONTROL.
    SELECT KEYS ASSIGN TO KEYBOARD ORGANIZATION LINE SEQUENTIAL.
    SELECT N ASSIGN TO "count.txt" ORGANIZATION LINE SEQUENTIAL.
DATA DIVISION.
FILE SECTION.
FD KEYS. 01 KEY-LINE PIC X(80).
FD N. 01 N-LINE PIC 9.
WORKING-STORAGE SECTION.
01 DONE PIC X VALUE "N".
01 TOTAL PIC 9(5) VALUE 0.
01 HOW-MANY PIC 9 VALUE 0.
01 SHOWN PIC Z(4)9.
PROCEDURE DIVISION.
    OPEN INPUT KEYS
    PERFORM UNTIL DONE = "Y"
        READ KEYS AT END MOVE "Y" TO DONE
        NOT AT END
            IF FUNCTION TEST-NUMVAL(KEY-LINE) NOT = 0
                MOVE 3 TO RETURN-CODE
                STOP RUN
            END-IF
            COMPUTE TOTAL = TOTAL + FUNCTION NUMVAL(KEY-LINE)
            ADD 1 TO HOW-MANY
        END-READ
    END-PERFORM
    MOVE TOTAL TO SHOWN
    DISPLAY FUNCTION TRIM(SHOWN)
    OPEN OUTPUT N
    WRITE N-LINE FROM HOW-MANY
    CLOSE N
    STOP RUN.
""",
    "python": "import sys\ntry: n = [int(l) for l in sys.stdin]\nexcept ValueError: sys.exit(3)\nprint(sum(n))\nopen('count.txt','w').write(str(len(n)))\n",
    "java": """import java.io.*; import java.nio.file.*;
public class Main { public static void main(String[] a) throws IOException {
  var r = new BufferedReader(new InputStreamReader(System.in)); int t = 0, n = 0; String l;
  try { while ((l = r.readLine()) != null) { t += Integer.parseInt(l); n++; } } catch (NumberFormatException e) { System.exit(3); }
  System.out.println(t); Files.writeString(Path.of("count.txt"), "" + n); } }""",
    "javascript": """const fs = require('fs'); const n = fs.readFileSync(0, 'utf8').split('\\n').filter(Boolean).map(Number)
if (n.some(Number.isNaN)) process.exit(3)
console.log(n.reduce((a, b) => a + b, 0)); fs.writeFileSync('count.txt', String(n.length))""",
    "typescript": """import { readFileSync, writeFileSync } from 'node:fs'
const n: number[] = readFileSync(0, 'utf8').split('\\n').filter(Boolean).map(Number)
if (n.some(Number.isNaN)) process.exit(3)
console.log(n.reduce((a: number, b: number) => a + b, 0)); writeFileSync('count.txt', String(n.length))""",
    "go": """package main
import ("bufio"; "fmt"; "os"; "strconv")
func main() { t, n := 0, 0; s := bufio.NewScanner(os.Stdin)
 for s.Scan() { v, err := strconv.Atoi(s.Text()); if err != nil { os.Exit(3) }; t += v; n++ }
 fmt.Println(t); os.WriteFile("count.txt", []byte(strconv.Itoa(n)), 0o644) }""",
    "rust": """use std::io::{self, BufRead};
fn main() { let (mut t, mut n) = (0i64, 0);
 for l in io::stdin().lock().lines() { match l.unwrap().parse::<i64>() { Ok(v) => { t += v; n += 1 } Err(_) => std::process::exit(3) } }
 println!("{t}"); std::fs::write("count.txt", n.to_string()).unwrap(); }""",
    "c": """#include <stdio.h>
#include <stdlib.h>
int main(void) { char l[99], *e; long t = 0; int n = 0;
 while (fgets(l, 99, stdin)) { long v = strtol(l, &e, 10); if (e == l) return 3; t += v; n++; }
 printf("%ld\\n", t); FILE *f = fopen("count.txt", "w"); fprintf(f, "%d", n); fclose(f); return 0; }""",
    "cpp": """#include <fstream>
#include <iostream>
#include <string>
int main() { std::string l; long t = 0; int n = 0;
 while (std::getline(std::cin, l)) { try { t += std::stol(l); n++; } catch (...) { return 3; } }
 std::cout << t << "\\n"; std::ofstream("count.txt") << n; }""",
    "csharp": """string? l; long t = 0; int n = 0;
while ((l = Console.ReadLine()) != null) { if (!long.TryParse(l, out var v)) return 3; t += v; n++; }
Console.WriteLine(t); File.WriteAllText("count.txt", n.ToString()); return 0;""",
}


def need(lang):
    if tool := anylang.missing_tool(lang):
        pytest.skip(f"{tool} is not installed")


@pytest.mark.parametrize("lang", anylang.LANGS)
def test_every_language_reads_input_and_gives_output_files_and_an_exit_code(lang):
    need(lang)
    with Program(lang, SUM[lang]) as p:
        good, bad = p.run_all([{"stdin": "2\n40\n"}, {"stdin": "2\nx\n"}])
    assert (good["stdout"].strip(), good["files"]["count.txt"].strip(), good["exit_code"]) == ("42", "2", 0), good
    assert bad["exit_code"] == 3


@pytest.mark.parametrize("lang", ["cobol", "java", "go", "rust", "c", "cpp", "csharp"])
def test_a_program_that_does_not_compile_says_why(lang):
    need(lang)
    with pytest.raises(BuildError) as e:
        Program(lang, SUM[lang].replace("(", "((", 1).replace("PROCEDURE DIVISION.", "PROCEDURE DIVISION. MOVE NOWHERE TO TOTAL."))
    assert len(str(e.value)) > 20


def test_fixed_format_cobol_is_recognised():
    fixed = "\n".join("       " + l for l in SUM["cobol"].splitlines())
    assert not anylang.is_free_cobol(fixed) and anylang.is_free_cobol(SUM["cobol"])
    assert not anylang.is_free_cobol("000100 IDENTIFICATION DIVISION.\n")
    need("cobol")
    with Program("cobol", fixed) as p:
        assert p.run("1\n2\n")["stdout"].strip() == "3"


def test_a_program_that_never_ends_is_stopped(monkeypatch):
    monkeypatch.setattr(anylang, "RUN_SECONDS", 1)
    with Program("python", "while True: pass") as p:
        r = p.run()
    assert r["exit_code"] is None
    assert difference({"stdout": "", "files": {}, "exit_code": 0}, r)["where"] == "time"


def test_a_program_cannot_print_or_store_without_end():
    with Program("python", "import sys\nwhile True: sys.stdout.write('x' * 100000)") as p:
        r = p.run()
    assert r["exit_code"] != 0 and len(r["stdout"]) <= anylang.MAX_OUTPUT


def test_a_program_sees_neither_keys_nor_the_servers_memory(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "top-secret")
    code = f"""import os, pathlib
print('KEY' if 'GEMINI_API_KEY' in os.environ else 'no key')
try: print('READ' if pathlib.Path('/proc/{os.getpid()}/environ').read_bytes() else 'empty')
except OSError: print('refused')
os.symlink('/etc/hostname', 'link')"""
    with Program("python", code) as p:
        r = p.run()
    assert r["stdout"].split("\n")[0] == "no key" and "link" not in r["files"], r
    if anylang._root():
        assert "refused" in r["stdout"], r


@pytest.mark.skipif(not anylang._namespaces(), reason="this system gives a program no view of its own")
def test_a_program_has_no_network_and_does_not_see_the_project():
    code = f"""import os, socket
print(os.listdir({str(ROOT)!r}) if os.path.isdir({str(ROOT)!r}) else [])
try: socket.create_connection(('1.1.1.1', 53), 2); print('online')
except OSError: print('offline')"""
    with Program("python", code) as p:
        assert p.run()["stdout"].split() == ["[]", "offline"]


def test_differences_name_the_place_and_ignore_spaces_at_the_end():
    a = {"stdout": "one  \ntwo\n\n", "files": {"o.txt": "1"}, "exit_code": 0}
    assert difference(a, {"stdout": "one\r\ntwo", "files": {"o.txt": "1\n"}, "exit_code": 0}) is None
    assert difference(a, {**a, "stdout": "one\n2\n"}) == {"where": "output", "line": 2, "expected": "two", "actual": "2"}
    assert difference(a, {**a, "files": {}})["where"] == "o.txt"
    assert difference(a, {**a, "exit_code": 1})["where"] == "exit code"
