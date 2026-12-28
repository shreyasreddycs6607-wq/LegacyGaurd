       IDENTIFICATION DIVISION.
       PROGRAM-ID. INTEREST.
      * Fictional demonstration program. Not a real company's rules.
      * Simple interest on a savings account, on a 365-day year. Reads
      * account type, balance and days, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY ACCOUNT.
           COPY BANKCONST.
       01  IN-BALANCE                  PIC X(15).
       01  IN-DAYS                     PIC X(15).
       01  INTEREST-DAYS               PIC 9(4).
       01  INT-RT                      PIC 9(2)V99.
       01  INT-AMT                     PIC S9(9)V99.
       01  RESULT-STATUS               PIC X(16).
       01  SHOWN-INTEREST              PIC -(9)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT ACCOUNT-TYPE
           ACCEPT IN-BALANCE
           ACCEPT IN-DAYS
           COMPUTE ACCOUNT-BALANCE = FUNCTION NUMVAL(IN-BALANCE)
           COMPUTE INTEREST-DAYS = FUNCTION NUMVAL(IN-DAYS)
           MOVE 0 TO INT-AMT
           PERFORM 1000-CHOOSE-RATE
           PERFORM 2000-CALCULATE
           MOVE INT-AMT TO SHOWN-INTEREST
           DISPLAY "STATUS: " RESULT-STATUS
           DISPLAY "INTEREST: " SHOWN-INTEREST
           GOBACK.
       1000-CHOOSE-RATE.
           MOVE "OK" TO RESULT-STATUS
           EVALUATE ACCOUNT-TYPE
               WHEN "S"
                   MOVE STANDARD-INTEREST-RATE TO INT-RT
               WHEN "P"
                   MOVE PREMIUM-INTEREST-RATE TO INT-RT
               WHEN OTHER
                   MOVE 0 TO INT-RT
                   MOVE "TYPE-INVALID" TO RESULT-STATUS
           END-EVALUATE.
       2000-CALCULATE.
           IF ACCOUNT-BALANCE > 0
               COMPUTE INT-AMT ROUNDED =
                   ACCOUNT-BALANCE * INT-RT * INTEREST-DAYS / 36500
           END-IF.
