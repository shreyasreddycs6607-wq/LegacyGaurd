       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOANELIG.
      * Fictional demonstration program. Not a real company's rules.
      * Decides on a personal loan. Reads age, income, credit score,
      * KYC status and amount, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY CUSTOMER.
           COPY LOAN.
           COPY BANKCONST.
       01  IN-AGE                      PIC X(15).
       01  IN-INCOME                   PIC X(15).
       01  IN-SCORE                    PIC X(15).
       01  IN-AMOUNT                   PIC X(15).
       01  MAX-LOAN-AMOUNT             PIC S9(11)V99.
       01  SHOWN-MAXIMUM               PIC -(11)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           PERFORM 1000-READ-APPLICATION
           PERFORM 2000-CHECK-ELIGIBILITY
           PERFORM 3000-SHOW-DECISION
           GOBACK.
       1000-READ-APPLICATION.
           ACCEPT IN-AGE
           ACCEPT IN-INCOME
           ACCEPT IN-SCORE
           ACCEPT KYC-STATUS
           ACCEPT IN-AMOUNT
           COMPUTE CUSTOMER-AGE = FUNCTION NUMVAL(IN-AGE)
           COMPUTE MONTHLY-INCOME = FUNCTION NUMVAL(IN-INCOME)
           COMPUTE CREDIT-SCORE = FUNCTION NUMVAL(IN-SCORE)
           COMPUTE LOAN-AMOUNT = FUNCTION NUMVAL(IN-AMOUNT)
           MOVE SPACES TO REJECTION-REASON.
       2000-CHECK-ELIGIBILITY.
           COMPUTE MAX-LOAN-AMOUNT = MONTHLY-INCOME * INCOME-MULTIPLE
           MOVE "REJECTED" TO LOAN-STATUS
           IF CUSTOMER-AGE < MIN-LOAN-AGE
               MOVE "AGE-LOW" TO REJECTION-REASON
           ELSE
               IF CUSTOMER-AGE > MAX-LOAN-AGE
                   MOVE "AGE-HIGH" TO REJECTION-REASON
               ELSE
                   IF KYC-STATUS NOT = "Y"
                       MOVE "KYC-MISSING" TO REJECTION-REASON
                   ELSE
                       IF MONTHLY-INCOME < MIN-MONTHLY-INCOME
                           MOVE "LOW-INCOME" TO REJECTION-REASON
                       ELSE
                           IF CREDIT-SCORE < MIN-CREDIT-SCORE
                               MOVE "LOW-CREDIT" TO REJECTION-REASON
                           ELSE
                               PERFORM 2100-CHECK-AMOUNT
                           END-IF
                       END-IF
                   END-IF
               END-IF
           END-IF.
       2100-CHECK-AMOUNT.
           IF LOAN-AMOUNT <= 0
               MOVE "AMOUNT-INVALID" TO REJECTION-REASON
           ELSE
               IF LOAN-AMOUNT > MAX-LOAN-AMOUNT
                   MOVE "AMOUNT-HIGH" TO REJECTION-REASON
               ELSE
                   MOVE "APPROVED" TO LOAN-STATUS
               END-IF
           END-IF.
       3000-SHOW-DECISION.
           MOVE MAX-LOAN-AMOUNT TO SHOWN-MAXIMUM
           DISPLAY "STATUS: " LOAN-STATUS
           DISPLAY "REASON: " REJECTION-REASON
           DISPLAY "MAXIMUM: " SHOWN-MAXIMUM.
