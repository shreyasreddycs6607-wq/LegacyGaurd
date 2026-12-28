# Aster Shield Insurance: Data dictionary

- Policy ID: INS-POL-007
- Version: 1.0
- Effective date: 2026-01-01
- Status: approved
- Domain: insurance

This company is made up. These are demonstration policies, not real banking, employment, tax or insurance rules.

## Objective

List every field of the copybooks.

## Fields

| Field | Picture | Copybook | Fixed value |
| --- | --- | --- | --- |
| CLAIM-ID | X(8) | CLAIMREC.cpy |  |
| CLAIM-AMOUNT | S9(9)V99 | CLAIMREC.cpy |  |
| CLAIM-DATE | 9(8) | CLAIMREC.cpy |  |
| INCIDENT-DATE | 9(8) | CLAIMREC.cpy |  |
| CLAIM-STATUS | X(16) | CLAIMREC.cpy |  |
| SETTLEMENT-AMOUNT | S9(9)V99 | CLAIMREC.cpy |  |
| DEDUCTIBLE-AMOUNT | S9(7)V99 | CLAIMREC.cpy |  |
| REJECTION-REASON | X(18) | CLAIMREC.cpy |  |
| TOTAL-COVERAGE | S9(9)V99 | COVERREC.cpy |  |
| AVAILABLE-COVERAGE | S9(9)V99 | COVERREC.cpy |  |
| APPROVED-COVERAGE | S9(9)V99 | COVERREC.cpy |  |
| EXCLUDED-CLAIM-FLAG | X | COVERREC.cpy |  |
| POLICYHOLDER-ID | X(8) | CUSTOMER.cpy |  |
| CUSTOMER-AGE | 9(3) | CUSTOMER.cpy |  |
| RISK-CATEGORY | X | CUSTOMER.cpy |  |
| PREVIOUS-CLAIMS | 9(2) | CUSTOMER.cpy |  |
| MIN-ELIGIBLE-AGE | 9(3) | INSCONST.cpy | 18 |
| MAX-ELIGIBLE-AGE | 9(3) | INSCONST.cpy | 65 |
| STANDARD-DEDUCTIBLE | 9(7)V99 | INSCONST.cpy | 5000.00 |
| PREMIUM-DEDUCTIBLE | 9(7)V99 | INSCONST.cpy | 2000.00 |
| MANUAL-REVIEW-LIMIT | 9(9)V99 | INSCONST.cpy | 200000.00 |
| BASE-PREMIUM | 9(7)V99 | INSCONST.cpy | 10000.00 |
| MEDIUM-RISK-FACTOR | 9V99 | INSCONST.cpy | 1.20 |
| HIGH-RISK-FACTOR | 9V99 | INSCONST.cpy | 1.50 |
| NO-CLAIM-DISCOUNT | 9V99 | INSCONST.cpy | 0.10 |
| RENEWAL-GRACE-DAYS | 9(3) | INSCONST.cpy | 30 |
| POLICY-ID | X(8) | POLICY.cpy |  |
| POLICY-TYPE | X | POLICY.cpy |  |
| POLICY-STATUS | X | POLICY.cpy |  |
| POLICY-START-DATE | 9(8) | POLICY.cpy |  |
| POLICY-END-DATE | 9(8) | POLICY.cpy |  |
| COVERAGE-LIMIT | S9(9)V99 | POLICY.cpy |  |
| USED-COVERAGE | S9(9)V99 | POLICY.cpy |  |
| PREMIUM-STATUS | X | POLICY.cpy |  |
