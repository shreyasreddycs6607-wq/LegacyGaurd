      * Written for LegacyGuard: only the names the CardDemo programs use, with IBM's published values.
       01 SQLCA.
          05 SQLCAID                 PIC X(8) VALUE 'SQLCA'.
          05 SQLCABC                 PIC S9(9) COMP VALUE 136.
          05 SQLCODE                 PIC S9(9) COMP VALUE 0.
          05 SQLERRM.
             49 SQLERRML             PIC S9(4) COMP VALUE 0.
             49 SQLERRMC             PIC X(70) VALUE SPACES.
          05 SQLERRP                 PIC X(8) VALUE SPACES.
          05 SQLERRD                 PIC S9(9) COMP OCCURS 6 TIMES.
          05 SQLWARN                 PIC X(11) VALUE SPACES.
          05 SQLSTATE                PIC X(5) VALUE '00000'.
