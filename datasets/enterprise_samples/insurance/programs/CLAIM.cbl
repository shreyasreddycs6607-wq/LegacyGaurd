       IDENTIFICATION DIVISION.
       PROGRAM-ID. CLAIM.
      * Fictional demonstration program. Not a real company's rules.
      * Settles a claim. Reads policy status, premium status, policy
      * type, excluded flag, policy start, policy end, incident date,
      * claim date, amount, total cover and used cover, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY POLICY.
           COPY CLAIMREC.
           COPY COVERREC.
           COPY INSCONST.
       01  IN-START                    PIC X(15).
       01  IN-END                      PIC X(15).
       01  IN-INCIDENT                 PIC X(15).
       01  IN-CLAIM                    PIC X(15).
       01  IN-AMOUNT                   PIC X(15).
       01  IN-TOTAL                    PIC X(15).
       01  IN-USED                     PIC X(15).
       01  AFTER-DEDUCTIBLE            PIC S9(9)V99.
       01  SHOWN-AMOUNT                PIC -(11)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           PERFORM 1000-READ-CLAIM
           PERFORM 2000-CHECK-POLICY
           PERFORM 6000-SHOW-CLAIM
           GOBACK.
       1000-READ-CLAIM.
           ACCEPT POLICY-STATUS
           ACCEPT PREMIUM-STATUS
           ACCEPT POLICY-TYPE
           ACCEPT EXCLUDED-CLAIM-FLAG
           ACCEPT IN-START
           ACCEPT IN-END
           ACCEPT IN-INCIDENT
           ACCEPT IN-CLAIM
           ACCEPT IN-AMOUNT
           ACCEPT IN-TOTAL
           ACCEPT IN-USED
           COMPUTE POLICY-START-DATE = FUNCTION NUMVAL(IN-START)
           COMPUTE POLICY-END-DATE = FUNCTION NUMVAL(IN-END)
           COMPUTE INCIDENT-DATE = FUNCTION NUMVAL(IN-INCIDENT)
           COMPUTE CLAIM-DATE = FUNCTION NUMVAL(IN-CLAIM)
           COMPUTE CLAIM-AMOUNT = FUNCTION NUMVAL(IN-AMOUNT)
           COMPUTE TOTAL-COVERAGE = FUNCTION NUMVAL(IN-TOTAL)
           COMPUTE USED-COVERAGE = FUNCTION NUMVAL(IN-USED)
           MOVE 0 TO SETTLEMENT-AMOUNT DEDUCTIBLE-AMOUNT
           MOVE SPACES TO REJECTION-REASON
           MOVE "REJECTED" TO CLAIM-STATUS.
       2000-CHECK-POLICY.
           IF IN-AMOUNT = SPACES OR INCIDENT-DATE = 0 OR CLAIM-DATE = 0
               MOVE "INFO-REQUIRED" TO CLAIM-STATUS
               MOVE "DETAILS-MISSING" TO REJECTION-REASON
           ELSE
               IF POLICY-STATUS NOT = "A"
                   MOVE "POLICY-INACTIVE" TO REJECTION-REASON
               ELSE
                   IF PREMIUM-STATUS NOT = "P"
                       MOVE "PREMIUM-UNPAID" TO REJECTION-REASON
                   ELSE
                       PERFORM 3000-CHECK-INCIDENT
                   END-IF
               END-IF
           END-IF.
       3000-CHECK-INCIDENT.
           IF INCIDENT-DATE < POLICY-START-DATE
              OR INCIDENT-DATE > POLICY-END-DATE
               MOVE "OUTSIDE-PERIOD" TO REJECTION-REASON
           ELSE
               IF CLAIM-DATE < INCIDENT-DATE
                   MOVE "DATE-INVALID" TO REJECTION-REASON
               ELSE
                   IF CLAIM-AMOUNT <= 0
                       MOVE "AMOUNT-INVALID" TO REJECTION-REASON
                   ELSE
                       IF EXCLUDED-CLAIM-FLAG = "Y"
                           MOVE "EXCLUDED" TO REJECTION-REASON
                       ELSE
                           PERFORM 4000-SET-DEDUCTIBLE
                       END-IF
                   END-IF
               END-IF
           END-IF.
       4000-SET-DEDUCTIBLE.
           EVALUATE POLICY-TYPE
               WHEN "S"
                   MOVE STANDARD-DEDUCTIBLE TO DEDUCTIBLE-AMOUNT
                   PERFORM 5000-SETTLE
               WHEN "P"
                   MOVE PREMIUM-DEDUCTIBLE TO DEDUCTIBLE-AMOUNT
                   PERFORM 5000-SETTLE
               WHEN OTHER
                   MOVE "TYPE-INVALID" TO REJECTION-REASON
           END-EVALUATE.
       5000-SETTLE.
           IF CLAIM-AMOUNT > MANUAL-REVIEW-LIMIT
               MOVE "MANUAL-REVIEW" TO CLAIM-STATUS
           ELSE
               MOVE "APPROVED" TO CLAIM-STATUS
               COMPUTE AVAILABLE-COVERAGE =
                   TOTAL-COVERAGE - USED-COVERAGE
               COMPUTE AFTER-DEDUCTIBLE =
                   CLAIM-AMOUNT - DEDUCTIBLE-AMOUNT
               PERFORM 5100-LIMIT-SETTLEMENT
               ADD SETTLEMENT-AMOUNT TO USED-COVERAGE
           END-IF.
       5100-LIMIT-SETTLEMENT.
           IF AFTER-DEDUCTIBLE <= 0 OR AVAILABLE-COVERAGE <= 0
               MOVE 0 TO SETTLEMENT-AMOUNT
           ELSE
               IF AFTER-DEDUCTIBLE > AVAILABLE-COVERAGE
                   MOVE AVAILABLE-COVERAGE TO SETTLEMENT-AMOUNT
               ELSE
                   MOVE AFTER-DEDUCTIBLE TO SETTLEMENT-AMOUNT
               END-IF
           END-IF.
       6000-SHOW-CLAIM.
           DISPLAY "STATUS: " CLAIM-STATUS
           DISPLAY "REASON: " REJECTION-REASON
           MOVE SETTLEMENT-AMOUNT TO SHOWN-AMOUNT
           DISPLAY "SETTLEMENT: " SHOWN-AMOUNT
           MOVE USED-COVERAGE TO SHOWN-AMOUNT
           DISPLAY "USED: " SHOWN-AMOUNT.
