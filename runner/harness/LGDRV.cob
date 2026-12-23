       IDENTIFICATION DIVISION.
       PROGRAM-ID. LGDRV.
      * Runs one online, IMS or DB2 program under runner/region.py. An
      * online program is called once per screen the test fills in, with
      * fresh WORKING-STORAGE and the COMMAREA it returned, as in CICS.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       COPY LGEIB.
       01 LG-VERB PIC X(5) VALUE 'START'.
       01 LG-PGM  PIC X(8).
       01 LG-NEXT PIC S9(9) COMP VALUE 0.
       01 LG-RC   PIC S9(9) COMP VALUE 0.
       01 LG-AREA PIC X(32767).
       01 LG-PCB1 PIC X(400).
       01 LG-PCB2 PIC X(400).
       01 LG-PCB3 PIC X(400).
       PROCEDURE DIVISION.
           PERFORM ASK-REGION
           PERFORM UNTIL LG-NEXT = 9
               IF LG-NEXT = 5
                   CALL LG-PGM USING LG-PCB1 LG-PCB2 LG-PCB3
                   MOVE RETURN-CODE TO LG-RC
               ELSE
                   CALL LG-PGM USING LG-AREA
               END-IF
               CANCEL LG-PGM
               MOVE 'NEXT' TO LG-VERB
               PERFORM ASK-REGION
           END-PERFORM
           MOVE LG-RC TO RETURN-CODE
           STOP RUN.
       ASK-REGION.
           CALL 'LGEXEC' USING LG-VERB LG-PGM LG-AREA EIBCALEN EIBAID
               EIBTRNID EIBDATE EIBTIME LG-RC LG-PCB1 LG-PCB2 LG-PCB3
               RETURNING LG-NEXT.
