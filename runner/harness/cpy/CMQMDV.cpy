      * Written for LegacyGuard: only the names the CardDemo programs use, with IBM's published values.
          05 MQMD-STRUCID            PIC X(4)
             VALUE 'MD  '.
          05 MQMD-VERSION            PIC S9(9) BINARY
             VALUE 1.
          05 MQMD-REPORT             PIC S9(9) BINARY
             VALUE 0.
          05 MQMD-MSGTYPE            PIC S9(9) BINARY
             VALUE 8.
          05 MQMD-EXPIRY             PIC S9(9) BINARY
             VALUE -1.
          05 MQMD-FEEDBACK           PIC S9(9) BINARY
             VALUE 0.
          05 MQMD-ENCODING           PIC S9(9) BINARY
             VALUE 785.
          05 MQMD-CODEDCHARSETID     PIC S9(9) BINARY
             VALUE 0.
          05 MQMD-FORMAT             PIC X(8)
             VALUE SPACES.
          05 MQMD-PRIORITY           PIC S9(9) BINARY
             VALUE -1.
          05 MQMD-PERSISTENCE        PIC S9(9) BINARY
             VALUE 2.
          05 MQMD-MSGID              PIC X(24)
             VALUE LOW-VALUES.
          05 MQMD-CORRELID           PIC X(24)
             VALUE LOW-VALUES.
          05 MQMD-BACKOUTCOUNT       PIC S9(9) BINARY
             VALUE 0.
          05 MQMD-REPLYTOQ           PIC X(48)
             VALUE SPACES.
          05 MQMD-REPLYTOQMGR        PIC X(48)
             VALUE SPACES.
