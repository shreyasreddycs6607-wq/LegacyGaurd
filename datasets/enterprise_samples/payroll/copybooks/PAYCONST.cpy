      * The rates and limits of the payroll.
       01  PAYCONST-DATA.
           05  HOUSE-ALLOWANCE-RATE    PIC 9V99 VALUE 0.20.
           05  TRAVEL-ALLOWANCE-AMOUNT PIC 9(5)V99 VALUE 2000.00.
           05  OVERTIME-MULTIPLIER     PIC 9V99 VALUE 1.50.
           05  HOURS-PER-DAY           PIC 9(2) VALUE 8.
           05  RETIREMENT-RATE         PIC 9V99 VALUE 0.12.
           05  INSURANCE-AMOUNT        PIC 9(5)V99 VALUE 500.00.
           05  MAX-OVERTIME-HOURS      PIC 9(3) VALUE 40.
           05  MAX-PAID-LEAVE          PIC 9(2) VALUE 2.
           05  MIN-BONUS-SERVICE       PIC 9(2) VALUE 1.
