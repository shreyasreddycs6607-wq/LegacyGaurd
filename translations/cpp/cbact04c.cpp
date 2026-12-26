// C++ translation of CBACT04C, the monthly interest calculator.
// Each argument is a folder holding TCATBALF, XREFFILE, DISCGRP and ACCTFILE, one fixed-width record per line.
// Writes OUT.TRANSACT, OUT.ACCTFILE and RC (the return code) there. All amounts are whole cents.
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <map>
#include <optional>
#include <set>
#include <stdexcept>
#include <string>

namespace fs = std::filesystem;
using std::string;
using Records = std::map<string, string>; // by key, in key order

const string PARM_DATE = "2022071800";
const string PLUS = "{ABCDEFGHI", MINUS = "}JKLMNOPQR"; // the last digit carries the sign

long long number(string s) {
    size_t plus = PLUS.find(s.back()), minus = MINUS.find(s.back());
    if (plus != string::npos) s.back() = char('0' + plus);
    if (minus != string::npos) s.back() = char('0' + minus);
    if (s.find_first_not_of("0123456789") != string::npos) throw std::invalid_argument("not a number: " + s);
    long long n = std::stoll(s);
    return minus != string::npos ? -n : n;
}

string pad(string s, size_t width) { s.resize(width, ' '); return s; }

string digits(long long value, size_t width) {
    string s = std::to_string(value);
    return string(width - s.size(), '0') + s;
}

string signed_digits(long long value, size_t width) {
    string s = digits(std::llabs(value), width);
    s.back() = (value < 0 ? MINUS : PLUS)[s.back() - '0'];
    return s;
}

long long monthly_interest(long long balance, long long rate) {
    return balance * rate / 120000; // whole-number division cuts the rest off, like COMPUTE without ROUNDED
}

// An indexed file refuses a second record with the same key. Empty: no such file.
std::optional<Records> load(const fs::path& file, size_t key_length) {
    std::ifstream in(file, std::ios::binary);
    if (!in) return std::nullopt;
    Records records;
    for (string r; std::getline(in, r);)
        if (!r.empty()) records.emplace(r.substr(0, key_length), r);
    return records;
}

// The card of each account. Neither may repeat, so the first record in the file wins.
std::optional<Records> load_cards(const fs::path& file) {
    std::ifstream in(file, std::ios::binary);
    if (!in) return std::nullopt;
    Records card_of;
    std::set<string> seen;
    for (string r; std::getline(in, r);)
        if (!r.empty() && !card_of.count(r.substr(25, 11)) && seen.insert(r.substr(0, 16)).second) card_of[r.substr(25, 11)] = r.substr(0, 16);
    return card_of;
}

void post(Records& accounts, const string& id, long long total) {
    string& a = accounts.at(id);
    long long balance = (number(a.substr(12, 12)) + total) % 1000000000000;
    a.replace(12, 12, signed_digits(balance, 12));
    a.replace(78, 24, signed_digits(0, 12) + signed_digits(0, 12));
}

int calculate(const Records& balances, const Records& card_of, const Records& rates, Records& accounts, string& out) {
    string account;
    long long total = 0;
    int count = 0;
    for (const auto& [key, b] : balances) {
        const string id = b.substr(0, 11), kind = b.substr(11, 6);
        if (id != account) {
            if (!account.empty()) post(accounts, account, total);
            account = id;
            total = 0;
            if (!accounts.count(id) || !card_of.count(id)) return 16;
        }
        auto r = rates.find(accounts.at(id).substr(112, 10) + kind);
        if (r == rates.end()) r = rates.find("DEFAULT   " + kind);
        if (r == rates.end()) return 16;
        const long long rate = number(r->second.substr(16, 6));
        if (rate == 0) continue;
        const long long interest = monthly_interest(number(b.substr(17, 11)), rate) % 100000000000;
        total = (total + interest) % 100000000000; // S9(9)V99: a longer result loses its leading digits
        out += PARM_DATE + digits(++count, 6) + "010005" + pad("System", 10) + pad("Int. for a/c " + id, 100)
             + signed_digits(interest, 11) + digits(0, 9) + pad("", 110) + card_of.at(id) + pad("", 72) + "\n";
    }
    return 0; // as in the original, the last account is never updated: its loop ends first
}

void run(const fs::path& dir) {
    auto balances = load(dir / "TCATBALF", 17), cards = load_cards(dir / "XREFFILE");
    auto rates = load(dir / "DISCGRP", 16), accounts = load(dir / "ACCTFILE", 11);
    int rc = 16; // a file that cannot be opened stops the program
    if (balances && cards && rates && accounts && !fs::is_directory(dir / "OUT.TRANSACT")) {
        string out;
        rc = calculate(*balances, *cards, *rates, *accounts, out);
        std::ofstream(dir / "OUT.TRANSACT", std::ios::binary) << out;
    }
    if (accounts) {
        std::ofstream file(dir / "OUT.ACCTFILE", std::ios::binary);
        for (const auto& [id, a] : *accounts) file << a << "\n";
    }
    std::ofstream(dir / "RC") << rc;
}

int main(int argc, char** argv) {
    for (int i = 1; i < argc; i++) run(argv[i]);
}
