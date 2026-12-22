       IDENTIFICATION DIVISION.
       PROGRAM-ID. CEE3ABD.
      *> Stub for IBM LE abend service: print the code, end with RC 16.
      *> Some programs (CBSTM03A) call it with no parameters.
       DATA DIVISION.
       LINKAGE SECTION.
       01 ABCODE PIC S9(9) BINARY.
       01 TIMING PIC S9(9) BINARY.
       PROCEDURE DIVISION USING ABCODE TIMING.
           IF ADDRESS OF ABCODE = NULL
               DISPLAY 'CEE3ABD: ABEND (NO CODE GIVEN)'
           ELSE
               DISPLAY 'CEE3ABD: ABEND CODE ' ABCODE
           END-IF
           MOVE 16 TO RETURN-CODE
           STOP RUN.
