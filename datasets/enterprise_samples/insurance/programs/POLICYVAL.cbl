       IDENTIFICATION DIVISION.
       PROGRAM-ID. POLICYVAL.
      * Fictional demonstration program. Not a real company's rules.
      * Checks an application for a new policy. Reads age and policy
      * type, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY POLICY.
           COPY CUSTOMER.
           COPY INSCONST.
       01  IN-AGE                      PIC X(15).
       01  APPLICATION-STATUS          PIC X(16).
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT IN-AGE
           ACCEPT POLICY-TYPE
           COMPUTE CUSTOMER-AGE = FUNCTION NUMVAL(IN-AGE)
           PERFORM 1000-CHECK-APPLICANT
           DISPLAY "STATUS: " APPLICATION-STATUS
           GOBACK.
       1000-CHECK-APPLICANT.
           IF CUSTOMER-AGE < MIN-ELIGIBLE-AGE
               MOVE "AGE-LOW" TO APPLICATION-STATUS
           ELSE
               IF CUSTOMER-AGE > MAX-ELIGIBLE-AGE
                   MOVE "AGE-HIGH" TO APPLICATION-STATUS
               ELSE
                   IF POLICY-TYPE = "S" OR POLICY-TYPE = "P"
                       MOVE "ACCEPTED" TO APPLICATION-STATUS
                   ELSE
                       MOVE "TYPE-INVALID" TO APPLICATION-STATUS
                   END-IF
               END-IF
           END-IF.
