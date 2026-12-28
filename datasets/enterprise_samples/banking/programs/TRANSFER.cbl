       IDENTIFICATION DIVISION.
       PROGRAM-ID. TRANSFER.
      * Fictional demonstration program. Not a real company's rules.
      * Moves money between two accounts. Reads customer type, source
      * account, target account, target status, balance, moved today
      * and amount, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY CUSTOMER.
           COPY ACCOUNT.
           COPY TRANSACTION.
           COPY BANKCONST.
       01  TARGET-ID                   PIC X(8).
       01  TARGET-STATUS               PIC X.
       01  IN-BALANCE                  PIC X(15).
       01  IN-TODAY                    PIC X(15).
       01  IN-AMOUNT                   PIC X(15).
       01  DAY-TOTAL                   PIC S9(11)V99.
       01  TOTAL-COST                  PIC S9(11)V99.
       01  SHOWN-FEE                   PIC -(5)9.99.
       01  SHOWN-BALANCE               PIC -(11)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           PERFORM 1000-READ-REQUEST
           PERFORM 2000-SET-FEE
           PERFORM 3000-CHECK-REQUEST
           PERFORM 5000-SHOW-RESULT
           GOBACK.
       1000-READ-REQUEST.
           ACCEPT CUSTOMER-TYPE
           ACCEPT ACCOUNT-ID
           ACCEPT TARGET-ID
           ACCEPT TARGET-STATUS
           ACCEPT IN-BALANCE
           ACCEPT IN-TODAY
           ACCEPT IN-AMOUNT
           COMPUTE ACCOUNT-BALANCE = FUNCTION NUMVAL(IN-BALANCE)
           COMPUTE DAILY-TRANSFERRED = FUNCTION NUMVAL(IN-TODAY)
           COMPUTE TRANSACTION-AMOUNT = FUNCTION NUMVAL(IN-AMOUNT).
       2000-SET-FEE.
           IF CUSTOMER-TYPE = "P"
               MOVE 0 TO TRANSACTION-FEE
           ELSE
               MOVE STANDARD-TRANSFER-FEE TO TRANSACTION-FEE
           END-IF.
       3000-CHECK-REQUEST.
           COMPUTE DAY-TOTAL = DAILY-TRANSFERRED + TRANSACTION-AMOUNT
           COMPUTE TOTAL-COST = TRANSACTION-AMOUNT + TRANSACTION-FEE
           IF TRANSACTION-AMOUNT <= 0
               MOVE "AMOUNT-INVALID" TO TRANSACTION-STATUS
           ELSE
               IF ACCOUNT-ID = TARGET-ID
                   MOVE "SAME-ACCOUNT" TO TRANSACTION-STATUS
               ELSE
                   IF TARGET-STATUS NOT = "A"
                       MOVE "TARGET-INACTIVE" TO TRANSACTION-STATUS
                   ELSE
                       PERFORM 4000-CHECK-LIMITS
                   END-IF
               END-IF
           END-IF.
       4000-CHECK-LIMITS.
           IF DAY-TOTAL > DAILY-TRANSFER-LIMIT
               MOVE "DAILY-LIMIT" TO TRANSACTION-STATUS
           ELSE
               IF TOTAL-COST > ACCOUNT-BALANCE
                   MOVE "NO-FUNDS" TO TRANSACTION-STATUS
               ELSE
                   SUBTRACT TOTAL-COST FROM ACCOUNT-BALANCE
                   MOVE "APPROVED" TO TRANSACTION-STATUS
               END-IF
           END-IF.
       5000-SHOW-RESULT.
           MOVE TRANSACTION-FEE TO SHOWN-FEE
           MOVE ACCOUNT-BALANCE TO SHOWN-BALANCE
           DISPLAY "STATUS: " TRANSACTION-STATUS
           DISPLAY "FEE: " SHOWN-FEE
           DISPLAY "BALANCE: " SHOWN-BALANCE.
