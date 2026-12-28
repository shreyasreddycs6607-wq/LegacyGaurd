"""The fictional policies as plain Python, written from the policy text. For evaluation only.

It says what each sample program should print. The app never imports or reads this folder; tests/test_samples.py
checks that. Exact decimals throughout; amounts round half up to cents.
"""
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal as D

CENT = D("0.01")


def cents(x):
    return D(x).quantize(CENT, ROUND_HALF_UP)


def money(x):
    return f"{cents(x):f}" if cents(x) else "0.00"


def when(text):
    return datetime.strptime(text, "%Y%m%d").date()


# --- banking ---

def loanelig(age, income, score, kyc, amount):
    age, income, score, amount = int(age), D(income), int(score), D(amount)
    most = income * 20
    checks = [(age < 21, "AGE-LOW"), (age > 60, "AGE-HIGH"), (kyc != "Y", "KYC-MISSING"), (income < 30000, "LOW-INCOME"), (score < 700, "LOW-CREDIT"),
              (amount <= 0, "AMOUNT-INVALID"), (amount > most, "AMOUNT-HIGH")]
    why = next((w for bad, w in checks if bad), "")
    return {"STATUS": "REJECTED" if why else "APPROVED", "REASON": why, "MAXIMUM": money(most)}


def withdraw(kind, status, balance, today, amount):
    balance, today, amount = D(balance), D(today), D(amount)
    checks = [(status != "A", "NOT-ACTIVE"), (amount <= 0, "AMOUNT-INVALID"), (amount > balance, "NO-FUNDS"), (today + amount > 50000, "DAILY-LIMIT"),
              (kind == "S" and balance - amount < 1000, "MINIMUM-BALANCE")]
    why = next((w for bad, w in checks if bad), None)
    return {"STATUS": why or "APPROVED", "BALANCE": money(balance if why else balance - amount)}


def interest(kind, balance, days):
    rate = {"S": 4, "P": 5}.get(kind)
    balance = D(balance)
    return {"STATUS": "OK" if rate else "TYPE-INVALID", "INTEREST": money(balance * (rate or 0) * int(days) / 100 / 365 if balance > 0 else 0)}


def transfer(customer, source, target, target_status, balance, today, amount):
    balance, today, amount = D(balance), D(today), D(amount)
    fee = D(0) if customer == "P" else D(10)
    checks = [(amount <= 0, "AMOUNT-INVALID"), (source == target, "SAME-ACCOUNT"), (target_status != "A", "TARGET-INACTIVE"), (today + amount > 100000, "DAILY-LIMIT"),
              (amount + fee > balance, "NO-FUNDS")]
    why = next((w for bad, w in checks if bad), None)
    return {"STATUS": why or "APPROVED", "FEE": money(fee), "BALANCE": money(balance if why else balance - amount - fee)}


def custvalid(kind, kyc):
    name = {"P": "PREMIUM", "S": "STANDARD"}.get(kind, "UNKNOWN")
    return {"STATUS": "TYPE-INVALID" if name == "UNKNOWN" else "VALID" if kyc == "Y" else "KYC-MISSING", "CATEGORY": name}


# --- payroll ---

def salary(kind, status, basic, days, present):
    basic, days, present = D(basic), int(days), int(present)
    why = next((w for bad, w in [(status != "A", "NOT-ACTIVE"), (basic <= 0, "SALARY-INVALID"), (days == 0, "DAYS-INVALID"), (present > days, "ATTENDANCE-INVALID")] if bad), None)
    house, travel = (cents(basic * D("0.20")), D(2000)) if kind == "P" and not why else (D(0), D(0))
    return {"STATUS": why or "PAID", "HOUSE": money(house), "TRAVEL": money(travel), "GROSS": money(0 if why else basic + house + travel)}


def overtime(basic, days, hours):
    basic, days, hours = D(basic), int(days), int(hours)
    why = next((w for bad, w in [(days == 0, "DAYS-INVALID"), (hours < 0, "HOURS-INVALID"), (hours > 40, "MANUAL-REVIEW")] if bad), None)
    return {"STATUS": why or "PAID", "OVERTIME": money(0 if why else basic * hours * D("1.5") / (days * 8))}


def bonus(kind, years, rating, basic):
    ok = kind == "P" and int(years) >= 1
    share = {5: D("0.15"), 4: D("0.10"), 3: D("0.05")}.get(int(rating), D(0)) if ok else D(0)
    return {"STATUS": "ELIGIBLE" if ok else "NOT-ELIGIBLE", "BONUS": money(D(basic) * share)}


def leave(basic, days, taken):
    basic, days, taken = D(basic), int(days), int(taken)
    if not days:
        return {"STATUS": "DAYS-INVALID", "PAID": "00", "UNPAID": "00", "DEDUCTION": "0.00"}
    paid = min(taken, 2)
    return {"STATUS": "OK", "PAID": f"{paid:02}", "UNPAID": f"{taken - paid:02}", "DEDUCTION": money(basic * (taken - paid) / days)}


def deduct(kind, basic, unpaid):
    retirement, insurance = (cents(D(basic) * D("0.12")), D(500)) if kind == "P" else (D(0), D(0))
    return {"RETIREMENT": money(retirement), "INSURANCE": money(insurance), "TOTAL": money(retirement + insurance + D(unpaid))}


def paymain(service, basic, allowances, extra, bonus_, deductions):
    gross = D(basic) + D(allowances) + D(extra) + D(bonus_)
    net = gross - D(deductions)
    return {"STATUS": "MANUAL-REVIEW" if net < 0 else "PAID", "GROSS": money(gross), "NET": money(net)}


# --- insurance ---

def claim(status, premium_, kind, excluded, start, end, incident, claimed, amount, total, used):
    total, used = D(total), D(used)
    out = lambda s, why="", pay=D(0): {"STATUS": s, "REASON": why, "SETTLEMENT": money(pay), "USED": money(used + pay)}
    if not amount or not int(incident or 0) or not int(claimed or 0):
        return out("INFO-REQUIRED", "DETAILS-MISSING")
    amount = D(amount)
    checks = [(status != "A", "POLICY-INACTIVE"), (premium_ != "P", "PREMIUM-UNPAID"), (not when(start) <= when(incident) <= when(end), "OUTSIDE-PERIOD"),
              (when(claimed) < when(incident), "DATE-INVALID"), (amount <= 0, "AMOUNT-INVALID"), (excluded == "Y", "EXCLUDED"), (kind not in "SP", "TYPE-INVALID")]
    if why := next((w for bad, w in checks if bad), None):
        return out("REJECTED", why)
    if amount > 200000:
        return out("MANUAL-REVIEW")
    return out("APPROVED", "", max(D(0), min(amount - (5000 if kind == "S" else 2000), total - used)))


def premium(risk, claims):
    factor = {"L": D(1), "M": D("1.2"), "H": D("1.5")}.get(risk)
    return {"STATUS": "OK" if factor else "RISK-INVALID", "PREMIUM": money(10000 * (factor or 0) * (D("0.9") if int(claims) == 0 else 1))}


def coverage(total, used, asked):
    left, asked = D(total) - D(used), D(asked)
    return {"STATUS": "EXHAUSTED" if left <= 0 else "PARTIAL" if asked > left else "FULL", "AVAILABLE": money(left), "APPROVED": money(max(D(0), min(asked, left)))}


def renewal(end, request):
    late = (when(request) - when(end)).days
    return {"STATUS": "MANUAL-REVIEW" if late > 30 else "RENEWED", "DAYS-LATE": str(late)}


def policyval(age, kind):
    age = int(age)
    return {"STATUS": "AGE-LOW" if age < 18 else "AGE-HIGH" if age > 65 else "ACCEPTED" if kind in ("S", "P") else "TYPE-INVALID"}


def expected(module, inputs):
    return globals()[module.lower()](*inputs)
