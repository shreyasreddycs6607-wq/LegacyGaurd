// Java translation of CBACT04C, the monthly interest calculator.
// Each argument is a folder holding TCATBALF, XREFFILE, DISCGRP and ACCTFILE, one fixed-width record per line.
// Writes OUT.TRANSACT, OUT.ACCTFILE and RC (the return code) there. All amounts are whole cents.
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.TreeMap;

public final class Cbact04c {
    static final String PARM_DATE = "2022071800";
    static final String PLUS = "{ABCDEFGHI", MINUS = "}JKLMNOPQR"; // the last digit carries the sign

    static long number(String s) {
        int last = s.length() - 1;
        char c = s.charAt(last);
        if (PLUS.indexOf(c) >= 0) return Long.parseLong(s.substring(0, last) + PLUS.indexOf(c));
        if (MINUS.indexOf(c) >= 0) return -Long.parseLong(s.substring(0, last) + MINUS.indexOf(c));
        return Long.parseLong(s);
    }

    static String signed(long value, int width) {
        String s = String.format("%0" + width + "d", Math.abs(value));
        int digit = s.charAt(width - 1) - '0';
        return s.substring(0, width - 1) + (value < 0 ? MINUS : PLUS).charAt(digit);
    }

    static long monthlyInterest(long balance, long rate) {
        return balance * rate / 120_000; // whole-number division cuts the rest off, like COMPUTE without ROUNDED
    }

    /** Records by key, in key order. An indexed file refuses a second record with the same key. Null: no such file. */
    static TreeMap<String, String> load(Path file, int keyLength) throws IOException {
        if (!Files.exists(file)) return null;
        var records = new TreeMap<String, String>();
        for (String r : Files.readString(file, StandardCharsets.ISO_8859_1).split("\n"))
            if (!r.isEmpty()) records.putIfAbsent(r.substring(0, keyLength), r);
        return records;
    }

    /** The card of each account. Neither may repeat, so the first record in the file wins. */
    static Map<String, String> loadCards(Path file) throws IOException {
        if (!Files.exists(file)) return null;
        var cardOf = new HashMap<String, String>();
        var seen = new HashSet<String>();
        for (String r : Files.readString(file, StandardCharsets.ISO_8859_1).split("\n"))
            if (!r.isEmpty() && !cardOf.containsKey(r.substring(25, 36)) && seen.add(r.substring(0, 16))) cardOf.put(r.substring(25, 36), r.substring(0, 16));
        return cardOf;
    }

    static int calculate(TreeMap<String, String> balances, Map<String, String> cardOf, TreeMap<String, String> rates,
                         TreeMap<String, String> accounts, StringBuilder out) {
        String account = null;
        long total = 0;
        int count = 0;
        for (String b : balances.values()) {
            String id = b.substring(0, 11);
            if (!id.equals(account)) {
                if (account != null) post(accounts, account, total);
                account = id;
                total = 0;
                if (!accounts.containsKey(id) || !cardOf.containsKey(id)) return 16;
            }
            String group = accounts.get(id).substring(112, 122), kind = b.substring(11, 17);
            String r = rates.getOrDefault(group + kind, rates.get("DEFAULT   " + kind));
            if (r == null) return 16;
            long rate = number(r.substring(16, 22));
            if (rate == 0) continue;
            long interest = monthlyInterest(number(b.substring(17, 28)), rate) % 100_000_000_000L;
            total = (total + interest) % 100_000_000_000L; // S9(9)V99: a longer result loses its leading digits
            count++;
            out.append(String.format("%s%06d010005%-10s%-100s%s%09d%-110s%s%-72s%n", PARM_DATE, count, "System",
                "Int. for a/c " + id, signed(interest, 11), 0, "", cardOf.get(id), ""));
        }
        return 0; // as in the original, the last account is never updated: its loop ends first
    }

    static void post(TreeMap<String, String> accounts, String id, long total) {
        String a = accounts.get(id);
        long balance = (number(a.substring(12, 24)) + total) % 1_000_000_000_000L;
        accounts.put(id, a.substring(0, 12) + signed(balance, 12) + a.substring(24, 78) + signed(0, 12) + signed(0, 12) + a.substring(102));
    }

    static void run(Path dir) throws IOException {
        var balances = load(dir.resolve("TCATBALF"), 17);
        var cards = loadCards(dir.resolve("XREFFILE"));
        var rates = load(dir.resolve("DISCGRP"), 16);
        var accounts = load(dir.resolve("ACCTFILE"), 11);
        Path transactions = dir.resolve("OUT.TRANSACT");
        var out = new StringBuilder();
        int rc = 16; // a file that cannot be opened stops the program
        if (balances != null && cards != null && rates != null && accounts != null && !Files.isDirectory(transactions)) {
            rc = calculate(balances, cards, rates, accounts, out);
            Files.writeString(transactions, out, StandardCharsets.ISO_8859_1);
        }
        if (accounts != null) Files.writeString(dir.resolve("OUT.ACCTFILE"), String.join("\n", accounts.values()) + "\n", StandardCharsets.ISO_8859_1);
        Files.writeString(dir.resolve("RC"), String.valueOf(rc));
    }

    public static void main(String[] args) throws IOException {
        for (String dir : args) run(Path.of(dir));
    }
}
