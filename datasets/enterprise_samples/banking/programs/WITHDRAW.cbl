       IDENTIFICATION DIVISION.
       PROGRAM-ID. WITHDRAW.
      * Fictional demonstration program. Not a real company's rules.
      * Takes cash out of an account. Reads account type, account
      * status, balance, taken out today and amount, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY ACCOUNT.
           COPY TRANSACTION.
           COPY BANKCONST.
       01  IN-BALANCE                  PIC X(15).
       01  IN-TODAY                    PIC X(15).
       01  IN-AMOUNT                   PIC X(15).
       01  DAY-TOTAL                   PIC S9(11)V99.
       01  BALANCE-LEFT                PIC S9(11)V99.
       01  SHOWN-BALANCE               PIC -(11)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           PERFORM 1000-READ-REQUEST
           PERFORM 2000-CHECK-REQUEST
           PERFORM 4000-SHOW-RESULT
           GOBACK.
       1000-READ-REQUEST.
           ACCEPT ACCOUNT-TYPE
           ACCEPT ACCOUNT-STATUS
           ACCEPT IN-BALANCE
           ACCEPT IN-TODAY
           ACCEPT IN-AMOUNT
           COMPUTE ACCOUNT-BALANCE = FUNCTION NUMVAL(IN-BALANCE)
           COMPUTE DAILY-WITHDRAWN = FUNCTION NUMVAL(IN-TODAY)
           COMPUTE TRANSACTION-AMOUNT = FUNCTION NUMVAL(IN-AMOUNT).
       2000-CHECK-REQUEST.
           COMPUTE DAY-TOTAL = DAILY-WITHDRAWN + TRANSACTION-AMOUNT
           COMPUTE BALANCE-LEFT = ACCOUNT-BALANCE - TRANSACTION-AMOUNT
           IF ACCOUNT-STATUS NOT = "A"
               MOVE "NOT-ACTIVE" TO TRANSACTION-STATUS
           ELSE
               IF TRANSACTION-AMOUNT <= 0
                   MOVE "AMOUNT-INVALID" TO TRANSACTION-STATUS
               ELSE
                   IF TRANSACTION-AMOUNT > ACCOUNT-BALANCE
                       MOVE "NO-FUNDS" TO TRANSACTION-STATUS
                   ELSE
                       IF DAY-TOTAL > DAILY-WITHDRAWAL-LIMIT
                           MOVE "DAILY-LIMIT" TO TRANSACTION-STATUS
                       ELSE
                           PERFORM 3000-CHECK-MINIMUM
                       END-IF
                   END-IF
               END-IF
           END-IF.
       3000-CHECK-MINIMUM.
           IF ACCOUNT-TYPE = "S" AND BALANCE-LEFT < MINIMUM-BALANCE
               MOVE "MINIMUM-BALANCE" TO TRANSACTION-STATUS
           ELSE
               SUBTRACT TRANSACTION-AMOUNT FROM ACCOUNT-BALANCE
               MOVE "APPROVED" TO TRANSACTION-STATUS
           END-IF.
       4000-SHOW-RESULT.
           MOVE ACCOUNT-BALANCE TO SHOWN-BALANCE
           DISPLAY "STATUS: " TRANSACTION-STATUS
           DISPLAY "BALANCE: " SHOWN-BALANCE.
