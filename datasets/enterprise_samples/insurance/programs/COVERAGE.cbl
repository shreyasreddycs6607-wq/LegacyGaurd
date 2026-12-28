       IDENTIFICATION DIVISION.
       PROGRAM-ID. COVERAGE.
      * Fictional demonstration program. Not a real company's rules.
      * Cover that is left. Reads total cover, used cover and the
      * amount asked for, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY POLICY.
           COPY COVERREC.
       01  IN-TOTAL                    PIC X(15).
       01  IN-USED                     PIC X(15).
       01  IN-ASKED                    PIC X(15).
       01  ASKED-AMOUNT                PIC S9(9)V99.
       01  COVER-STATUS                PIC X(16).
       01  SHOWN-AMOUNT                PIC -(11)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT IN-TOTAL
           ACCEPT IN-USED
           ACCEPT IN-ASKED
           COMPUTE TOTAL-COVERAGE = FUNCTION NUMVAL(IN-TOTAL)
           COMPUTE USED-COVERAGE = FUNCTION NUMVAL(IN-USED)
           COMPUTE ASKED-AMOUNT = FUNCTION NUMVAL(IN-ASKED)
           PERFORM 1000-WORK-OUT-COVER
           DISPLAY "STATUS: " COVER-STATUS
           MOVE AVAILABLE-COVERAGE TO SHOWN-AMOUNT
           DISPLAY "AVAILABLE: " SHOWN-AMOUNT
           MOVE APPROVED-COVERAGE TO SHOWN-AMOUNT
           DISPLAY "APPROVED: " SHOWN-AMOUNT
           GOBACK.
       1000-WORK-OUT-COVER.
           COMPUTE AVAILABLE-COVERAGE = TOTAL-COVERAGE - USED-COVERAGE
           IF AVAILABLE-COVERAGE <= 0
               MOVE "EXHAUSTED" TO COVER-STATUS
               MOVE 0 TO APPROVED-COVERAGE
           ELSE
               IF ASKED-AMOUNT > AVAILABLE-COVERAGE
                   MOVE "PARTIAL" TO COVER-STATUS
                   MOVE AVAILABLE-COVERAGE TO APPROVED-COVERAGE
               ELSE
                   MOVE "FULL" TO COVER-STATUS
                   MOVE ASKED-AMOUNT TO APPROVED-COVERAGE
               END-IF
           END-IF.
