// Rust translation of CBACT04C, the monthly interest calculator.
// Each argument is a folder holding TCATBALF, XREFFILE, DISCGRP and ACCTFILE, one fixed-width record per line.
// Writes OUT.TRANSACT, OUT.ACCTFILE and RC (the return code) there. All amounts are whole cents.
use std::collections::{BTreeMap, HashMap, HashSet};
use std::{env, fs, path::Path};

type Records = BTreeMap<String, String>; // by key, in key order

const PARM_DATE: &str = "2022071800";
const PLUS: &str = "{ABCDEFGHI"; // the last digit carries the sign
const MINUS: &str = "}JKLMNOPQR";

fn number(s: &str) -> i64 {
    let (head, last) = s.split_at(s.len() - 1);
    let (digit, sign) = match (PLUS.find(last), MINUS.find(last)) {
        (Some(i), _) => (i.to_string(), 1),
        (_, Some(i)) => (i.to_string(), -1),
        _ => (last.to_string(), 1),
    };
    sign * (head.to_string() + &digit).parse::<i64>().expect("not a number")
}

fn signed(value: i64, width: usize) -> String {
    let s = format!("{:0width$}", value.abs());
    let digit: usize = s[width - 1..].parse().unwrap();
    let signs = if value < 0 { MINUS } else { PLUS };
    format!("{}{}", &s[..width - 1], &signs[digit..=digit])
}

fn monthly_interest(balance: i64, rate: i64) -> i64 {
    balance * rate / 120_000 // whole-number division cuts the rest off, like COMPUTE without ROUNDED
}

fn read(file: &Path) -> Option<String> {
    Some(fs::read(file).ok()?.iter().map(|&b| b as char).collect()) // Latin-1
}

/// The card of each account. Neither may repeat, so the first record in the file wins.
fn load_cards(file: &Path) -> Option<HashMap<String, String>> {
    let (mut card_of, mut seen) = (HashMap::new(), HashSet::new());
    for r in read(file)?.split('\n').filter(|r| !r.is_empty()) {
        if !card_of.contains_key(&r[25..36]) && seen.insert(r[..16].to_string()) {
            card_of.insert(r[25..36].to_string(), r[..16].to_string());
        }
    }
    Some(card_of)
}

/// An indexed file refuses a second record with the same key. None: no such file.
fn load(file: &Path, key_length: usize) -> Option<Records> {
    let text = read(file)?;
    let mut records = Records::new();
    for r in text.split('\n').filter(|r| !r.is_empty()) {
        records.entry(r[..key_length].to_string()).or_insert_with(|| r.to_string());
    }
    Some(records)
}

fn save(file: &Path, text: &str) {
    fs::write(file, text.chars().map(|c| c as u8).collect::<Vec<u8>>()).expect("cannot write");
}

fn calculate(balances: &Records, card_of: &HashMap<String, String>, rates: &Records, accounts: &mut Records, out: &mut String) -> i32 {
    let (mut account, mut total, mut count) = ("", 0i64, 0);
    for b in balances.values() {
        let (id, kind) = (&b[..11], &b[11..17]);
        if id != account {
            if !account.is_empty() {
                post(accounts, account, total);
            }
            account = id;
            total = 0;
            if !accounts.contains_key(id) || !card_of.contains_key(id) {
                return 16;
            }
        }
        let own = format!("{}{}", &accounts[id][112..122], kind);
        let Some(r) = rates.get(&own).or_else(|| rates.get(&format!("DEFAULT   {kind}"))) else {
            return 16;
        };
        let rate = number(&r[16..22]);
        if rate == 0 {
            continue;
        }
        let interest = monthly_interest(number(&b[17..28]), rate) % 100_000_000_000;
        total = (total + interest) % 100_000_000_000; // S9(9)V99: a longer result loses its leading digits
        count += 1;
        let about = format!("Int. for a/c {id}");
        out.push_str(&format!("{PARM_DATE}{count:06}010005{:<10}{about:<100}{}{:09}{:110}{}{:72}\n",
            "System", signed(interest, 11), 0, "", card_of[id], ""));
    }
    0 // as in the original, the last account is never updated: its loop ends first
}

fn post(accounts: &mut Records, id: &str, total: i64) {
    let a = &accounts[id];
    let balance = (number(&a[12..24]) + total) % 1_000_000_000_000;
    let new = [&a[..12], &signed(balance, 12), &a[24..78], &signed(0, 12), &signed(0, 12), &a[102..]].concat();
    accounts.insert(id.to_string(), new);
}

fn run(dir: &Path) {
    let balances = load(&dir.join("TCATBALF"), 17);
    let cards = load_cards(&dir.join("XREFFILE"));
    let rates = load(&dir.join("DISCGRP"), 16);
    let mut accounts = load(&dir.join("ACCTFILE"), 11);
    let transactions = dir.join("OUT.TRANSACT");
    let mut rc = 16; // a file that cannot be opened stops the program
    if let (Some(b), Some(c), Some(r), Some(a), false) = (&balances, &cards, &rates, &mut accounts, transactions.is_dir()) {
        let mut out = String::new();
        rc = calculate(b, c, r, a, &mut out);
        save(&transactions, &out);
    }
    if let Some(a) = &accounts {
        save(&dir.join("OUT.ACCTFILE"), &a.values().map(|r| format!("{r}\n")).collect::<String>());
    }
    save(&dir.join("RC"), &rc.to_string());
}

fn main() {
    for dir in env::args().skip(1) {
        run(Path::new(&dir));
    }
}
