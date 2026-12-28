       identification division.
       program-id. WITHDRAW.
       data division.
       working-storage section.
       copy BANKREC.
       procedure division.
       CHECK-FUNDS.
           accept ACCOUNT-BALANCE
           accept WITHDRAWAL-AMOUNT
           if ACCOUNT-BALANCE >= WITHDRAWAL-AMOUNT
               subtract WITHDRAWAL-AMOUNT from ACCOUNT-BALANCE
               move "SUCCESS" to TRANSACTION-STATUS
           else
               move "INSUFFICIENT FUNDS" to TRANSACTION-STATUS
           end-if
           display ACCOUNT-BALANCE " " TRANSACTION-STATUS
           stop run.
