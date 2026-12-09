       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOADTYPE.
      *> Loads trantype.txt -> TRANTYPE indexed and trancatg.txt -> TRANCATG indexed.
      *> TRANTYPE key = 2-char type code. TRANCATG key = 6-char (type+cat).
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT TTYPE-IN  ASSIGN TO TTYPEIN  ORGANIZATION IS LINE SEQUENTIAL.
           SELECT TCAT-IN2  ASSIGN TO TCATIN2  ORGANIZATION IS LINE SEQUENTIAL.
           SELECT TTYPE-OUT ASSIGN TO TRANTYPE
                  ORGANIZATION IS INDEXED ACCESS MODE IS RANDOM
                  RECORD KEY IS TT-KEY FILE STATUS IS WS-ST.
           SELECT TCAT-OUT2 ASSIGN TO TRANCATG
                  ORGANIZATION IS INDEXED ACCESS MODE IS RANDOM
                  RECORD KEY IS TC-KEY FILE STATUS IS WS-ST.
       DATA DIVISION.
       FILE SECTION.
       FD TTYPE-IN.
       01 TTI-REC PIC X(60).
       FD TCAT-IN2.
       01 TCI-REC PIC X(60).
       FD TTYPE-OUT.
       01 TT-REC.
          05 TT-KEY PIC X(02).
          05 FILLER PIC X(58).
       FD TCAT-OUT2.
       01 TC-REC.
          05 TC-KEY PIC X(06).
          05 FILLER PIC X(54).
       WORKING-STORAGE SECTION.
       01 WS-ST  PIC XX.
       01 WS-EOF PIC X VALUE 'N'.
       PROCEDURE DIVISION.
           OPEN INPUT TTYPE-IN OUTPUT TTYPE-OUT
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL WS-EOF = 'Y'
              READ TTYPE-IN
                 AT END MOVE 'Y' TO WS-EOF
                 NOT AT END
                    WRITE TT-REC FROM TTI-REC
                    IF WS-ST NOT = '00'
                       DISPLAY 'LOADTYPE TRANTYPE SKIP ' WS-ST
                    END-IF
              END-READ
           END-PERFORM
           CLOSE TTYPE-IN TTYPE-OUT

           OPEN INPUT TCAT-IN2 OUTPUT TCAT-OUT2
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL WS-EOF = 'Y'
              READ TCAT-IN2
                 AT END MOVE 'Y' TO WS-EOF
                 NOT AT END
                    WRITE TC-REC FROM TCI-REC
                    IF WS-ST NOT = '00'
                       DISPLAY 'LOADTYPE TRANCATG SKIP ' WS-ST
                    END-IF
              END-READ
           END-PERFORM
           CLOSE TCAT-IN2 TCAT-OUT2
           STOP RUN.
