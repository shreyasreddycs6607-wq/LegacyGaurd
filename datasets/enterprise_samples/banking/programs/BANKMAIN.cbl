       IDENTIFICATION DIVISION.
       PROGRAM-ID. BANKMAIN.
      * Fictional demonstration program. Not a real company's rules.
      * Entry program of the bank. Reads a service code, then the
      * lines of that service.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  SERVICE-CODE                PIC X.
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT SERVICE-CODE
           EVALUATE SERVICE-CODE
               WHEN "L"
                   CALL "LOANELIG"
               WHEN "W"
                   CALL "WITHDRAW"
               WHEN "I"
                   CALL "INTEREST"
               WHEN "T"
                   CALL "TRANSFER"
               WHEN "C"
                   CALL "CUSTVALID"
               WHEN OTHER
                   DISPLAY "STATUS: UNKNOWN-SERVICE"
           END-EVALUATE
           GOBACK.
