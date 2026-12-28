# Aster Shield Insurance: Claims policy

- Policy ID: INS-POL-002
- Version: 1.0
- Effective date: 2026-01-01
- Status: approved
- Domain: insurance
- Program: CLAIM

This company is made up. These are demonstration policies, not real banking, employment, tax or insurance rules.

## Objective

Pay fair claims and send large ones to a person.

## Words and codes

- **Deductible**: what the policyholder pays before the insurer pays
- **POLICY-TYPE S**: standard insurance policy
- **POLICY-TYPE P**: premium insurance policy

## Policy

- The policy is active, the premium is paid, and the incident falls in the policy period, first and last day included.
- The claim amount is above zero, and the claim is not dated before the incident.
- Excluded claims are refused. Missing details are asked for.
- The policyholder pays the deductible first. A claim within the deductible pays nothing.
- Claims above the review limit are not settled until a person has decided.
- A settlement is never more than the cover that is left.

## Limits

| Limit | Value | Name in the program |
| --- | --- | --- |
| Deductible, standard policy | 5,000 | STANDARD-DEDUCTIBLE |
| Deductible, premium policy | 2,000 | PREMIUM-DEDUCTIBLE |
| Claims above this go to a person | 200,000 | MANUAL-REVIEW-LIMIT |

## Order of the checks

Details, policy, premium, period, claim date, amount, exclusions, deductible, review limit.

## Example

A claim of 50,000 on a standard policy pays 45,000.

## Related policies

Coverage policy.
