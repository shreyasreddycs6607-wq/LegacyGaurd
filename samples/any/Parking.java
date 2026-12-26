import java.util.Scanner;
import java.util.TreeMap;

/** Parking charges. Each input line: number plate, time in and time out as HHMM. */
public class Parking {
    static int minutes(int in, int out) {
        int m = (out / 100 * 60 + out % 100) - (in / 100 * 60 + in % 100);
        return m < 0 ? m + 24 * 60 : m; // left after midnight
    }

    static int charge(int minutes) {
        if (minutes <= 15) return 0;
        int hours = (minutes + 59) / 60;
        int price = 40 + (hours - 1) * 25;
        return Math.min(price, 300);
    }

    public static void main(String[] args) {
        var totals = new TreeMap<String, Integer>();
        try (var in = new Scanner(System.in)) {
            while (in.hasNext()) {
                String plate = in.next().toUpperCase();
                if (!in.hasNextInt()) { System.out.println(plate + " no times"); break; }
                int from = in.nextInt();
                if (!in.hasNextInt()) { System.out.println(plate + " still parked"); break; }
                int price = charge(minutes(from, in.nextInt()));
                totals.merge(plate, price, Integer::sum);
            }
        }
        int sum = 0;
        for (var e : totals.entrySet()) {
            System.out.printf("%-10s %5d%n", e.getKey(), e.getValue());
            sum += e.getValue();
        }
        System.out.printf("%-10s %5d%n", "ALL", sum);
        if (totals.isEmpty()) System.exit(1);
    }
}
