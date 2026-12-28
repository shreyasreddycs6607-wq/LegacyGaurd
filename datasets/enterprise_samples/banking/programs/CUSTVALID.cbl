       IDENTIFICATION DIVISION.
       PROGRAM-ID. CUSTVALID.
      * Fictional demonstration program. Not a real company's rules.
      * Checks a customer record. Reads customer type and KYC status,
      * one per line. CUST-CAT is the category shown to staff.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY CUSTOMER.
       01  CUST-CAT                    PIC X(12).
       01  RESULT-STATUS               PIC X(16).
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT CUSTOMER-TYPE
           ACCEPT KYC-STATUS
           PERFORM 1000-SET-CATEGORY
           PERFORM 2000-CHECK-IDENTITY
           DISPLAY "STATUS: " RESULT-STATUS
           DISPLAY "CATEGORY: " CUST-CAT
           GOBACK.
       1000-SET-CATEGORY.
           EVALUATE CUSTOMER-TYPE
               WHEN "P"
                   MOVE "PREMIUM" TO CUST-CAT
               WHEN "S"
                   MOVE "STANDARD" TO CUST-CAT
               WHEN OTHER
                   MOVE "UNKNOWN" TO CUST-CAT
           END-EVALUATE.
       2000-CHECK-IDENTITY.
           IF CUST-CAT = "UNKNOWN"
               MOVE "TYPE-INVALID" TO RESULT-STATUS
           ELSE
               IF KYC-STATUS = "Y"
                   MOVE "VALID" TO RESULT-STATUS
               ELSE
                   MOVE "KYC-MISSING" TO RESULT-STATUS
               END-IF
           END-IF.
