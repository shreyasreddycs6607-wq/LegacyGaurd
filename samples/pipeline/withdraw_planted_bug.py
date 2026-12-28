"""WITHDRAW in Python with ONE PLANTED MISTAKE. A testing fixture for the demonstration, never a real conversion."""
import re
import sys
from decimal import ROUND_DOWN, Decimal

LIMIT = Decimal(10) ** 7


# TRACE: COBOL L20-L24 (1000-READ-REQUEST)
def read_request(lines):
    balance, amount = ((lines + ["", ""])[i][:15] for i in range(2))
    return numval(balance), numval(amount)


def numval(text):
    """FUNCTION NUMVAL into PIC S9(7)V99: extra decimals are cut off, leading digits that do not fit are dropped."""
    m = re.fullmatch(r"\s*([+-]?)\s*(\d*\.?\d*)\s*", text)
    if not m or not re.search(r"\d", m[2]):
        return Decimal("0.00")
    value = Decimal(m[2]).quantize(Decimal("0.01"), rounding=ROUND_DOWN) % LIMIT
    return -value if m[1] == "-" and value else value


# TRACE: COBOL L25-L30 (2000-CHECK-REQUEST)
def check_request(balance, amount):
    if amount <= 0:
        return balance, "INVALID AMOUNT"
    return withdraw(balance, amount)


# TRACE: COBOL L31-L37 (3000-WITHDRAW)
def withdraw(balance, amount):
    if balance > amount:
        return balance - amount, "APPROVED"
    return balance, "INSUFFICIENT FUNDS"


# TRACE: COBOL L38-L41 (4000-SHOW-RESULT)
def show_result(balance, status):
    print(f"STATUS: {status:<20}")
    print(f"BALANCE: {balance:>11.2f}")


# TRACE: COBOL L15-L19 (0000-MAIN)
def main():
    balance, amount = read_request(sys.stdin.read().split("\n"))
    show_result(*check_request(balance, amount))


main()
