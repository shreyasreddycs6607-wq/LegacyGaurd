      * A claim and its outcome.
       01  CLAIMREC-DATA.
           05  CLAIM-ID                PIC X(8).
           05  CLAIM-AMOUNT            PIC S9(9)V99.
           05  CLAIM-DATE              PIC 9(8).
           05  INCIDENT-DATE           PIC 9(8).
           05  CLAIM-STATUS            PIC X(16).
           05  SETTLEMENT-AMOUNT       PIC S9(9)V99.
           05  DEDUCTIBLE-AMOUNT       PIC S9(7)V99.
           05  REJECTION-REASON        PIC X(18).
