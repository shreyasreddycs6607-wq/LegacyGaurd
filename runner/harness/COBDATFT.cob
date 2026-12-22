       IDENTIFICATION DIVISION.
       PROGRAM-ID. COBDATFT.
      *> Stand-in for CardDemo's COBDATFT assembler date formatter (record layout: CODATECN).
      *> Input type 1 = YYYYMMDD, 2 = YYYY-MM-DD. Output type 1 = YYYY-MM-DD, 2 = YYYYMMDD.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-Y PIC X(4).
       01 WS-M PIC XX.
       01 WS-D PIC XX.
       LINKAGE SECTION.
       01 LS-REC.
          05 LS-IN-TYPE  PIC X.
          05 LS-IN-DATE  PIC X(20).
          05 LS-OUT-TYPE PIC X.
          05 LS-OUT-DATE PIC X(20).
          05 LS-ERROR    PIC X(38).
       PROCEDURE DIVISION USING LS-REC.
           MOVE SPACES TO LS-OUT-DATE LS-ERROR
           EVALUATE LS-IN-TYPE
             WHEN '1'
               MOVE LS-IN-DATE(1:4) TO WS-Y
               MOVE LS-IN-DATE(5:2) TO WS-M
               MOVE LS-IN-DATE(7:2) TO WS-D
             WHEN '2'
               MOVE LS-IN-DATE(1:4) TO WS-Y
               MOVE LS-IN-DATE(6:2) TO WS-M
               MOVE LS-IN-DATE(9:2) TO WS-D
             WHEN OTHER
               MOVE 'INVALID INPUT DATE TYPE' TO LS-ERROR
               EXIT PROGRAM
           END-EVALUATE
           EVALUATE LS-OUT-TYPE
             WHEN '1'
               STRING WS-Y '-' WS-M '-' WS-D DELIMITED BY SIZE INTO LS-OUT-DATE
             WHEN '2'
               STRING WS-Y WS-M WS-D DELIMITED BY SIZE INTO LS-OUT-DATE
             WHEN OTHER
               MOVE 'INVALID OUTPUT DATE TYPE' TO LS-ERROR
           END-EVALUATE
           EXIT PROGRAM.
