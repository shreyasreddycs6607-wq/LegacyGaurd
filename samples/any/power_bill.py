"""Electricity bills. Each input line: customer, old meter reading, new meter reading."""
import sys

STEPS = [(100, 3.50), (200, 5.25), (None, 7.10)]  # units in the step, price of one unit


def energy(units):
    cost, left = 0.0, units
    for size, price in STEPS:
        used = left if size is None else min(left, size)
        cost += used * price
        left -= used
        if left <= 0:
            break
    return cost


def main():
    total = 0
    for number, line in enumerate(sys.stdin, 1):
        parts = line.split(",")
        if len(parts) != 3:
            print(f"line {number}: skipped")
            continue
        name, old, new = (p.strip() for p in parts)
        units = (int(new) - int(old)) % 100000  # a five-digit meter starts again at zero
        cost = energy(units)
        if cost > 1000:
            cost *= 1.045
        rounded = round(cost)
        total += rounded
        print(f"{name[:12]:<12}{units:>7}{rounded:>8}")
    print(f"{'Total':<12}{total:>15}")


main()
