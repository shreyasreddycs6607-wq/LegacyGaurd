       IDENTIFICATION DIVISION.
       PROGRAM-ID. RENEWAL.
      * Fictional demonstration program. Not a real company's rules.
      * Renews a policy. Reads the end date and the request date as
      * YYYYMMDD, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY POLICY.
           COPY INSCONST.
       01  IN-END                      PIC X(15).
       01  IN-REQUEST                  PIC X(15).
       01  REQUEST-DATE                PIC 9(8).
       01  DAYS-LATE                   PIC S9(7).
       01  RENEWAL-STATUS              PIC X(16).
       01  SHOWN-DAYS                  PIC -(7)9.
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT IN-END
           ACCEPT IN-REQUEST
           COMPUTE POLICY-END-DATE = FUNCTION NUMVAL(IN-END)
           COMPUTE REQUEST-DATE = FUNCTION NUMVAL(IN-REQUEST)
           COMPUTE DAYS-LATE =
               FUNCTION INTEGER-OF-DATE(REQUEST-DATE)
               - FUNCTION INTEGER-OF-DATE(POLICY-END-DATE)
           PERFORM 1000-CHECK-GRACE
           MOVE DAYS-LATE TO SHOWN-DAYS
           DISPLAY "STATUS: " RENEWAL-STATUS
           DISPLAY "DAYS-LATE: " SHOWN-DAYS
           GOBACK.
       1000-CHECK-GRACE.
           IF DAYS-LATE > RENEWAL-GRACE-DAYS
               MOVE "MANUAL-REVIEW" TO RENEWAL-STATUS
           ELSE
               MOVE "RENEWED" TO RENEWAL-STATUS
           END-IF.
