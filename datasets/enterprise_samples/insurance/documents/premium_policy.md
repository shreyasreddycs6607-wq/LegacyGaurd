# Aster Shield Insurance: Premium policy

- Policy ID: INS-POL-003
- Version: 1.0
- Effective date: 2026-01-01
- Status: approved
- Domain: insurance
- Program: PREMIUM

This company is made up. These are demonstration policies, not real banking, employment, tax or insurance rules.

## Objective

Set the yearly premium from the risk.

## Words and codes

- **RISK-CATEGORY L, M, H**: low, medium and high risk
- **PRM-AMT**: the premium

## Policy

- Every policy starts from the base premium.
- Medium risk multiplies it by 1.2 and high risk by 1.5.
- Someone with no earlier claims gets the discount after the risk is applied.

## Limits

| Limit | Value | Name in the program |
| --- | --- | --- |
| Base premium | 10,000 | BASE-PREMIUM |
| Factor for medium risk | 1.2 | MEDIUM-RISK-FACTOR |
| Factor for high risk | 1.5 | HIGH-RISK-FACTOR |
| Discount without earlier claims | 0.10 | NO-CLAIM-DISCOUNT |

## Example

High risk without earlier claims costs 13,500.
