// C# translation of CBACT04C, the monthly interest calculator.
// Each argument is a folder holding TCATBALF, XREFFILE, DISCGRP and ACCTFILE, one fixed-width record per line.
// Writes OUT.TRANSACT, OUT.ACCTFILE and RC (the return code) there. All amounts are whole cents.
using System.Text;
using Records = System.Collections.Generic.SortedDictionary<string, string>;

const string ParmDate = "2022071800";
const string Plus = "{ABCDEFGHI", Minus = "}JKLMNOPQR"; // the last digit carries the sign

foreach (var dir in args) Run(dir);

static long Number(string s)
{
    char last = s[^1];
    if (Plus.Contains(last)) return long.Parse(s[..^1] + Plus.IndexOf(last));
    if (Minus.Contains(last)) return -long.Parse(s[..^1] + Minus.IndexOf(last));
    return long.Parse(s);
}

static string Signed(long value, int width)
{
    string s = Math.Abs(value).ToString().PadLeft(width, '0');
    return s[..^1] + (value < 0 ? Minus : Plus)[s[^1] - '0'];
}

static long MonthlyInterest(long balance, long rate)
{
    return balance * rate / 120_000; // whole-number division cuts the rest off, like COMPUTE without ROUNDED
}

// Records by key, in key order. An indexed file refuses a second record with the same key. Null: no such file.
static Records? Load(string file, int keyLength)
{
    if (!File.Exists(file)) return null;
    var records = new Records(StringComparer.Ordinal);
    foreach (var r in File.ReadAllText(file, Encoding.Latin1).Split('\n'))
        if (r.Length > 0) records.TryAdd(r[..keyLength], r);
    return records;
}

// The card of each account. Neither may repeat, so the first record in the file wins.
static Dictionary<string, string>? LoadCards(string file)
{
    if (!File.Exists(file)) return null;
    var cardOf = new Dictionary<string, string>();
    var seen = new HashSet<string>();
    foreach (var r in File.ReadAllText(file, Encoding.Latin1).Split('\n'))
        if (r.Length > 0 && !cardOf.ContainsKey(r[25..36]) && seen.Add(r[..16])) cardOf[r[25..36]] = r[..16];
    return cardOf;
}

static int Calculate(Records balances, Dictionary<string, string> cardOf, Records rates, Records accounts, StringBuilder output)
{
    string account = "";
    long total = 0;
    int count = 0;
    foreach (var b in balances.Values)
    {
        string id = b[..11], kind = b[11..17];
        if (id != account)
        {
            if (account != "") Post(accounts, account, total);
            account = id;
            total = 0;
            if (!accounts.ContainsKey(id) || !cardOf.ContainsKey(id)) return 16;
        }
        if (!rates.TryGetValue(accounts[id][112..122] + kind, out var r) && !rates.TryGetValue("DEFAULT   " + kind, out r)) return 16;
        long rate = Number(r[16..22]);
        if (rate == 0) continue;
        long interest = MonthlyInterest(Number(b[17..28]), rate) % 100_000_000_000;
        total = (total + interest) % 100_000_000_000; // S9(9)V99: a longer result loses its leading digits
        count++;
        output.Append($"{ParmDate}{count:D6}010005{"System",-10}{"Int. for a/c " + id,-100}{Signed(interest, 11)}{0:D9}{"",110}{cardOf[id]}{"",72}\n");
    }
    return 0; // as in the original, the last account is never updated: its loop ends first
}

static void Post(Records accounts, string id, long total)
{
    string a = accounts[id];
    long balance = (Number(a[12..24]) + total) % 1_000_000_000_000;
    accounts[id] = a[..12] + Signed(balance, 12) + a[24..78] + Signed(0, 12) + Signed(0, 12) + a[102..];
}

static void Run(string dir)
{
    string Named(string name) => Path.Combine(dir, name);
    var balances = Load(Named("TCATBALF"), 17);
    var cards = LoadCards(Named("XREFFILE"));
    var rates = Load(Named("DISCGRP"), 16);
    var accounts = Load(Named("ACCTFILE"), 11);
    int rc = 16; // a file that cannot be opened stops the program
    if (balances != null && cards != null && rates != null && accounts != null && !Directory.Exists(Named("OUT.TRANSACT")))
    {
        var output = new StringBuilder();
        rc = Calculate(balances, cards, rates, accounts, output);
        File.WriteAllText(Named("OUT.TRANSACT"), output.ToString(), Encoding.Latin1);
    }
    if (accounts != null) File.WriteAllText(Named("OUT.ACCTFILE"), string.Concat(accounts.Values.Select(r => r + "\n")), Encoding.Latin1);
    File.WriteAllText(Named("RC"), rc.ToString());
}
