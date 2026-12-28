      * An insurance policy. POLICY-TYPE is S or P.
       01  POLICY-DATA.
           05  POLICY-ID               PIC X(8).
           05  POLICY-TYPE             PIC X.
           05  POLICY-STATUS           PIC X.
           05  POLICY-START-DATE       PIC 9(8).
           05  POLICY-END-DATE         PIC 9(8).
           05  COVERAGE-LIMIT          PIC S9(9)V99.
           05  USED-COVERAGE           PIC S9(9)V99.
           05  PREMIUM-STATUS          PIC X.
