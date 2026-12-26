// Go translation of CBACT04C, the monthly interest calculator.
// Each argument is a folder holding TCATBALF, XREFFILE, DISCGRP and ACCTFILE, one fixed-width record per line.
// Writes OUT.TRANSACT, OUT.ACCTFILE and RC (the return code) there. All amounts are whole cents.
package main

import (
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
)

const parmDate = "2022071800"
const plus, minus = "{ABCDEFGHI", "}JKLMNOPQR" // the last digit carries the sign

type file struct {
	keys    []string // in key order
	records map[string]string
}

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func number(s string) int64 {
	last, sign := len(s)-1, int64(1)
	if i := strings.IndexByte(plus, s[last]); i >= 0 {
		s = s[:last] + strconv.Itoa(i)
	} else if i := strings.IndexByte(minus, s[last]); i >= 0 {
		s, sign = s[:last]+strconv.Itoa(i), -1
	}
	n, err := strconv.ParseInt(s, 10, 64)
	check(err)
	return sign * n
}

func signed(value int64, width int) string {
	signs := plus
	if value < 0 {
		value, signs = -value, minus
	}
	s := fmt.Sprintf("%0*d", width, value)
	return s[:width-1] + string(signs[s[width-1]-'0'])
}

func monthlyInterest(balance, rate int64) int64 {
	return balance * rate / 120_000 // whole-number division cuts the rest off, like COMPUTE without ROUNDED
}

// load reads records by key. An indexed file refuses a second record with the same key. Nil: no such file.
func load(path string, keyLength int) *file {
	data, err := os.ReadFile(path)
	if os.IsNotExist(err) {
		return nil
	}
	check(err)
	f := &file{records: map[string]string{}}
	for _, r := range strings.Split(string(data), "\n") {
		if r == "" {
			continue
		}
		key := r[:keyLength]
		if _, seen := f.records[key]; !seen {
			f.keys = append(f.keys, key)
			f.records[key] = r
		}
	}
	sort.Strings(f.keys)
	return f
}

// loadCards reads the card of each account. Neither may repeat, so the first record in the file wins.
func loadCards(path string) map[string]string {
	data, err := os.ReadFile(path)
	if os.IsNotExist(err) {
		return nil
	}
	check(err)
	cardOf, seen := map[string]string{}, map[string]bool{}
	for _, r := range strings.Split(string(data), "\n") {
		if r != "" && !seen[r[:16]] && cardOf[r[25:36]] == "" {
			seen[r[:16]] = true
			cardOf[r[25:36]] = r[:16]
		}
	}
	return cardOf
}

func calculate(balances, rates, accounts *file, cardOf map[string]string, out *strings.Builder) int {
	account, total, count := "", int64(0), 0
	for _, key := range balances.keys {
		b := balances.records[key]
		id, kind := b[:11], b[11:17]
		if id != account {
			if account != "" {
				post(accounts, account, total)
			}
			account, total = id, 0
			if accounts.records[id] == "" || cardOf[id] == "" {
				return 16
			}
		}
		r, found := rates.records[accounts.records[id][112:122]+kind]
		if !found {
			if r, found = rates.records["DEFAULT   "+kind]; !found {
				return 16
			}
		}
		rate := number(r[16:22])
		if rate == 0 {
			continue
		}
		interest := monthlyInterest(number(b[17:28]), rate) % 100_000_000_000
		total = (total + interest) % 100_000_000_000 // S9(9)V99: a longer result loses its leading digits
		count++
		fmt.Fprintf(out, "%s%06d010005%-10s%-100s%s%09d%110s%s%72s\n", parmDate, count, "System",
			"Int. for a/c "+id, signed(interest, 11), 0, "", cardOf[id], "")
	}
	return 0 // as in the original, the last account is never updated: its loop ends first
}

func post(accounts *file, id string, total int64) {
	a := accounts.records[id]
	balance := (number(a[12:24]) + total) % 1_000_000_000_000
	accounts.records[id] = a[:12] + signed(balance, 12) + a[24:78] + signed(0, 12) + signed(0, 12) + a[102:]
}

func run(dir string) {
	path := func(name string) string { return filepath.Join(dir, name) }
	balances, cards := load(path("TCATBALF"), 17), loadCards(path("XREFFILE"))
	rates, accounts := load(path("DISCGRP"), 16), load(path("ACCTFILE"), 11)
	info, err := os.Stat(path("OUT.TRANSACT"))
	blocked := err == nil && info.IsDir()
	rc := 16 // a file that cannot be opened stops the program
	if balances != nil && cards != nil && rates != nil && accounts != nil && !blocked {
		var out strings.Builder
		rc = calculate(balances, rates, accounts, cards, &out)
		check(os.WriteFile(path("OUT.TRANSACT"), []byte(out.String()), 0o644))
	}
	if accounts != nil {
		var out strings.Builder
		for _, key := range accounts.keys {
			out.WriteString(accounts.records[key] + "\n")
		}
		check(os.WriteFile(path("OUT.ACCTFILE"), []byte(out.String()), 0o644))
	}
	check(os.WriteFile(path("RC"), []byte(strconv.Itoa(rc)), 0o644))
}

func main() {
	for _, dir := range os.Args[1:] {
		run(dir)
	}
}
