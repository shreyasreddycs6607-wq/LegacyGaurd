# Meridian Community Bank: Data dictionary

- Policy ID: BANK-POL-007
- Version: 1.0
- Effective date: 2026-01-01
- Status: approved
- Domain: banking

This company is made up. These are demonstration policies, not real banking, employment, tax or insurance rules.

## Objective

List every field of the copybooks.

## Fields

| Field | Picture | Copybook | Fixed value |
| --- | --- | --- | --- |
| ACCOUNT-ID | X(8) | ACCOUNT.cpy |  |
| ACCOUNT-TYPE | X | ACCOUNT.cpy |  |
| ACCOUNT-BALANCE | S9(9)V99 | ACCOUNT.cpy |  |
| ACCOUNT-STATUS | X | ACCOUNT.cpy |  |
| DAILY-WITHDRAWN | S9(9)V99 | ACCOUNT.cpy |  |
| DAILY-TRANSFERRED | S9(9)V99 | ACCOUNT.cpy |  |
| MIN-LOAN-AGE | 9(3) | BANKCONST.cpy | 21 |
| MAX-LOAN-AGE | 9(3) | BANKCONST.cpy | 60 |
| MIN-MONTHLY-INCOME | 9(9)V99 | BANKCONST.cpy | 30000.00 |
| MIN-CREDIT-SCORE | 9(3) | BANKCONST.cpy | 700 |
| INCOME-MULTIPLE | 9(3) | BANKCONST.cpy | 20 |
| DAILY-WITHDRAWAL-LIMIT | 9(9)V99 | BANKCONST.cpy | 50000.00 |
| DAILY-TRANSFER-LIMIT | 9(9)V99 | BANKCONST.cpy | 100000.00 |
| MINIMUM-BALANCE | 9(9)V99 | BANKCONST.cpy | 1000.00 |
| STANDARD-INTEREST-RATE | 9(2)V99 | BANKCONST.cpy | 4.00 |
| PREMIUM-INTEREST-RATE | 9(2)V99 | BANKCONST.cpy | 5.00 |
| STANDARD-TRANSFER-FEE | 9(3)V99 | BANKCONST.cpy | 10.00 |
| CUSTOMER-ID | X(8) | CUSTOMER.cpy |  |
| CUSTOMER-NAME | X(30) | CUSTOMER.cpy |  |
| CUSTOMER-AGE | 9(3) | CUSTOMER.cpy |  |
| CUSTOMER-TYPE | X | CUSTOMER.cpy |  |
| MONTHLY-INCOME | S9(9)V99 | CUSTOMER.cpy |  |
| CREDIT-SCORE | 9(3) | CUSTOMER.cpy |  |
| KYC-STATUS | X | CUSTOMER.cpy |  |
| LOAN-ID | X(8) | LOAN.cpy |  |
| LOAN-AMOUNT | S9(9)V99 | LOAN.cpy |  |
| LOAN-TENURE | 9(3) | LOAN.cpy |  |
| LOAN-RATE | 9(2)V99 | LOAN.cpy |  |
| LOAN-STATUS | X(12) | LOAN.cpy |  |
| REJECTION-REASON | X(16) | LOAN.cpy |  |
| TRANSACTION-ID | X(8) | TRANSACTION.cpy |  |
| TRANSACTION-TYPE | X | TRANSACTION.cpy |  |
| TRANSACTION-AMOUNT | S9(9)V99 | TRANSACTION.cpy |  |
| TRANSACTION-FEE | S9(5)V99 | TRANSACTION.cpy |  |
| TRANSACTION-STATUS | X(16) | TRANSACTION.cpy |  |
