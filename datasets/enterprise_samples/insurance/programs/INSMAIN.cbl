       IDENTIFICATION DIVISION.
       PROGRAM-ID. INSMAIN.
      * Fictional demonstration program. Not a real company's rules.
      * Entry program of the insurer. Reads a service code, then the
      * lines of that service.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  SERVICE-CODE                PIC X.
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT SERVICE-CODE
           EVALUATE SERVICE-CODE
               WHEN "C"
                   CALL "CLAIM"
               WHEN "P"
                   CALL "PREMIUM"
               WHEN "V"
                   CALL "COVERAGE"
               WHEN "R"
                   CALL "RENEWAL"
               WHEN "A"
                   CALL "POLICYVAL"
               WHEN OTHER
                   DISPLAY "STATUS: UNKNOWN-SERVICE"
           END-EVALUATE
           GOBACK.
