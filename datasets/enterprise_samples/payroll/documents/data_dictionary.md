# Northstar Manufacturing Services: Data dictionary

- Policy ID: PAY-POL-007
- Version: 1.0
- Effective date: 2026-01-01
- Status: approved
- Domain: payroll

This company is made up. These are demonstration policies, not real banking, employment, tax or insurance rules.

## Objective

List every field of the copybooks.

## Fields

| Field | Picture | Copybook | Fixed value |
| --- | --- | --- | --- |
| WORKING-DAYS | 9(2) | ATTENDANCE.cpy |  |
| DAYS-PRESENT | 9(2) | ATTENDANCE.cpy |  |
| LEAVE-DAYS | 9(2) | ATTENDANCE.cpy |  |
| PAID-LEAVE | 9(2) | ATTENDANCE.cpy |  |
| UNPAID-LEAVE | 9(2) | ATTENDANCE.cpy |  |
| OVERTIME-HOURS | S9(3) | ATTENDANCE.cpy |  |
| RETIREMENT-DEDUCTION | S9(7)V99 | DEDUCTION.cpy |  |
| INSURANCE-DEDUCTION | S9(7)V99 | DEDUCTION.cpy |  |
| UNPAID-LEAVE-DEDUCTION | S9(7)V99 | DEDUCTION.cpy |  |
| TOTAL-DEDUCTIONS | S9(8)V99 | DEDUCTION.cpy |  |
| EMPLOYEE-ID | X(8) | EMPLOYEE.cpy |  |
| EMPLOYEE-NAME | X(30) | EMPLOYEE.cpy |  |
| EMPLOYEE-TYPE | X | EMPLOYEE.cpy |  |
| EMPLOYEE-GRADE | X(2) | EMPLOYEE.cpy |  |
| EMPLOYEE-STATUS | X | EMPLOYEE.cpy |  |
| YEARS-OF-SERVICE | 9(2) | EMPLOYEE.cpy |  |
| PERFORMANCE-RATING | 9 | EMPLOYEE.cpy |  |
| HOUSE-ALLOWANCE-RATE | 9V99 | PAYCONST.cpy | 0.20 |
| TRAVEL-ALLOWANCE-AMOUNT | 9(5)V99 | PAYCONST.cpy | 2000.00 |
| OVERTIME-MULTIPLIER | 9V99 | PAYCONST.cpy | 1.50 |
| HOURS-PER-DAY | 9(2) | PAYCONST.cpy | 8 |
| RETIREMENT-RATE | 9V99 | PAYCONST.cpy | 0.12 |
| INSURANCE-AMOUNT | 9(5)V99 | PAYCONST.cpy | 500.00 |
| MAX-OVERTIME-HOURS | 9(3) | PAYCONST.cpy | 40 |
| MAX-PAID-LEAVE | 9(2) | PAYCONST.cpy | 2 |
| MIN-BONUS-SERVICE | 9(2) | PAYCONST.cpy | 1 |
| BASIC-SALARY | S9(7)V99 | SALARYREC.cpy |  |
| HOUSE-ALLOWANCE | S9(7)V99 | SALARYREC.cpy |  |
| TRAVEL-ALLOWANCE | S9(7)V99 | SALARYREC.cpy |  |
| GROSS-SALARY | S9(8)V99 | SALARYREC.cpy |  |
| NET-SALARY | S9(8)V99 | SALARYREC.cpy |  |
| BONUS-AMOUNT | S9(7)V99 | SALARYREC.cpy |  |
| OVERTIME-AMOUNT | S9(7)V99 | SALARYREC.cpy |  |
