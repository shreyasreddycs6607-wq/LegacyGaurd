"""Python translation of COUSR01C: Add a new Regular/Admin user to USRSEC file.

Written by rule by runner/cobol2py.py, not by hand and not by an AI: one function per paragraph, one statement per
statement. translations/_machine.py holds what the statements do. The commands to CICS, DB2, IMS and MQ go to
LegacyGuard's stand-in for them (runner/region.py), the same one the original runs on."""
from translations._machine import current_date, GoBack, LOW_VALUES, move, play, Program, SPACES, string_into, ZEROS

DATA = r"""
WORKING:
01 DFHEIBLK EXTERNAL
    05 EIBTIME PIC S9(7) COMP-3
    05 EIBDATE PIC S9(7) COMP-3
    05 EIBTRNID PIC X(4)
    05 EIBCALEN PIC S9(4) COMP
    05 EIBAID PIC X
    05 EIBRESP PIC S9(8) COMP
    05 EIBRESP2 PIC S9(8) COMP
    05 DIBSTAT PIC X(2)
    05 LG-ACT PIC S9(9) COMP
01 WS-VARIABLES
    05 WS-PGMNAME PIC X(08) VALUE 'COUSR01C'
    05 WS-TRANID PIC X(04) VALUE 'CU01'
    05 WS-MESSAGE PIC X(80) VALUE SPACES
    05 WS-USRSEC-FILE PIC X(08) VALUE 'USRSEC  '
    05 WS-ERR-FLG PIC X(01) VALUE 'N'
        88 ERR-FLG-ON VALUE 'Y'
        88 ERR-FLG-OFF VALUE 'N'
    05 WS-RESP-CD PIC S9(09) COMP VALUE ZEROS
    05 WS-REAS-CD PIC S9(09) COMP VALUE ZEROS
01 CARDDEMO-COMMAREA
    05 CDEMO-GENERAL-INFO
    10 CDEMO-FROM-TRANID PIC X(04)
    10 CDEMO-FROM-PROGRAM PIC X(08)
    10 CDEMO-TO-TRANID PIC X(04)
    10 CDEMO-TO-PROGRAM PIC X(08)
    10 CDEMO-USER-ID PIC X(08)
    10 CDEMO-USER-TYPE PIC X(01)
        88 CDEMO-USRTYP-ADMIN VALUE 'A'
        88 CDEMO-USRTYP-USER VALUE 'U'
    10 CDEMO-PGM-CONTEXT PIC 9(01)
        88 CDEMO-PGM-ENTER VALUE 0
        88 CDEMO-PGM-REENTER VALUE 1
    05 CDEMO-CUSTOMER-INFO
    10 CDEMO-CUST-ID PIC 9(09)
    10 CDEMO-CUST-FNAME PIC X(25)
    10 CDEMO-CUST-MNAME PIC X(25)
    10 CDEMO-CUST-LNAME PIC X(25)
    05 CDEMO-ACCOUNT-INFO
    10 CDEMO-ACCT-ID PIC 9(11)
    10 CDEMO-ACCT-STATUS PIC X(01)
    05 CDEMO-CARD-INFO
    10 CDEMO-CARD-NUM PIC 9(16)
    05 CDEMO-MORE-INFO
    10 CDEMO-LAST-MAP PIC X(7)
    10 CDEMO-LAST-MAPSET PIC X(7)
01 COUSR1AI
    02 FILLER PIC X(12)
    02 TRNNAMEL COMP PIC S9(4)
    02 TRNNAMEF PIC X
    02 FILLER REDEFINES TRNNAMEF
    03 TRNNAMEA PIC X
    02 FILLER PIC X(4)
    02 TRNNAMEI PIC X(4)
    02 TITLE01L COMP PIC S9(4)
    02 TITLE01F PIC X
    02 FILLER REDEFINES TITLE01F
    03 TITLE01A PIC X
    02 FILLER PIC X(4)
    02 TITLE01I PIC X(40)
    02 CURDATEL COMP PIC S9(4)
    02 CURDATEF PIC X
    02 FILLER REDEFINES CURDATEF
    03 CURDATEA PIC X
    02 FILLER PIC X(4)
    02 CURDATEI PIC X(8)
    02 PGMNAMEL COMP PIC S9(4)
    02 PGMNAMEF PIC X
    02 FILLER REDEFINES PGMNAMEF
    03 PGMNAMEA PIC X
    02 FILLER PIC X(4)
    02 PGMNAMEI PIC X(8)
    02 TITLE02L COMP PIC S9(4)
    02 TITLE02F PIC X
    02 FILLER REDEFINES TITLE02F
    03 TITLE02A PIC X
    02 FILLER PIC X(4)
    02 TITLE02I PIC X(40)
    02 CURTIMEL COMP PIC S9(4)
    02 CURTIMEF PIC X
    02 FILLER REDEFINES CURTIMEF
    03 CURTIMEA PIC X
    02 FILLER PIC X(4)
    02 CURTIMEI PIC X(8)
    02 FNAMEL COMP PIC S9(4)
    02 FNAMEF PIC X
    02 FILLER REDEFINES FNAMEF
    03 FNAMEA PIC X
    02 FILLER PIC X(4)
    02 FNAMEI PIC X(20)
    02 LNAMEL COMP PIC S9(4)
    02 LNAMEF PIC X
    02 FILLER REDEFINES LNAMEF
    03 LNAMEA PIC X
    02 FILLER PIC X(4)
    02 LNAMEI PIC X(20)
    02 USERIDL COMP PIC S9(4)
    02 USERIDF PIC X
    02 FILLER REDEFINES USERIDF
    03 USERIDA PIC X
    02 FILLER PIC X(4)
    02 USERIDI PIC X(8)
    02 PASSWDL COMP PIC S9(4)
    02 PASSWDF PIC X
    02 FILLER REDEFINES PASSWDF
    03 PASSWDA PIC X
    02 FILLER PIC X(4)
    02 PASSWDI PIC X(8)
    02 USRTYPEL COMP PIC S9(4)
    02 USRTYPEF PIC X
    02 FILLER REDEFINES USRTYPEF
    03 USRTYPEA PIC X
    02 FILLER PIC X(4)
    02 USRTYPEI PIC X(1)
    02 ERRMSGL COMP PIC S9(4)
    02 ERRMSGF PIC X
    02 FILLER REDEFINES ERRMSGF
    03 ERRMSGA PIC X
    02 FILLER PIC X(4)
    02 ERRMSGI PIC X(78)
01 COUSR1AO REDEFINES COUSR1AI
    02 FILLER PIC X(12)
    02 FILLER PIC X(3)
    02 TRNNAMEC PIC X
    02 TRNNAMEP PIC X
    02 TRNNAMEH PIC X
    02 TRNNAMEV PIC X
    02 TRNNAMEO PIC X(4)
    02 FILLER PIC X(3)
    02 TITLE01C PIC X
    02 TITLE01P PIC X
    02 TITLE01H PIC X
    02 TITLE01V PIC X
    02 TITLE01O PIC X(40)
    02 FILLER PIC X(3)
    02 CURDATEC PIC X
    02 CURDATEP PIC X
    02 CURDATEH PIC X
    02 CURDATEV PIC X
    02 CURDATEO PIC X(8)
    02 FILLER PIC X(3)
    02 PGMNAMEC PIC X
    02 PGMNAMEP PIC X
    02 PGMNAMEH PIC X
    02 PGMNAMEV PIC X
    02 PGMNAMEO PIC X(8)
    02 FILLER PIC X(3)
    02 TITLE02C PIC X
    02 TITLE02P PIC X
    02 TITLE02H PIC X
    02 TITLE02V PIC X
    02 TITLE02O PIC X(40)
    02 FILLER PIC X(3)
    02 CURTIMEC PIC X
    02 CURTIMEP PIC X
    02 CURTIMEH PIC X
    02 CURTIMEV PIC X
    02 CURTIMEO PIC X(8)
    02 FILLER PIC X(3)
    02 FNAMEC PIC X
    02 FNAMEP PIC X
    02 FNAMEH PIC X
    02 FNAMEV PIC X
    02 FNAMEO PIC X(20)
    02 FILLER PIC X(3)
    02 LNAMEC PIC X
    02 LNAMEP PIC X
    02 LNAMEH PIC X
    02 LNAMEV PIC X
    02 LNAMEO PIC X(20)
    02 FILLER PIC X(3)
    02 USERIDC PIC X
    02 USERIDP PIC X
    02 USERIDH PIC X
    02 USERIDV PIC X
    02 USERIDO PIC X(8)
    02 FILLER PIC X(3)
    02 PASSWDC PIC X
    02 PASSWDP PIC X
    02 PASSWDH PIC X
    02 PASSWDV PIC X
    02 PASSWDO PIC X(8)
    02 FILLER PIC X(3)
    02 USRTYPEC PIC X
    02 USRTYPEP PIC X
    02 USRTYPEH PIC X
    02 USRTYPEV PIC X
    02 USRTYPEO PIC X(1)
    02 FILLER PIC X(3)
    02 ERRMSGC PIC X
    02 ERRMSGP PIC X
    02 ERRMSGH PIC X
    02 ERRMSGV PIC X
    02 ERRMSGO PIC X(78)
01 CCDA-SCREEN-TITLE
    05 CCDA-TITLE01 PIC X(40) VALUE '      AWS Mainframe Modernization       '
    05 CCDA-TITLE02 PIC X(40) VALUE '              CardDemo                  '
    05 CCDA-THANK-YOU PIC X(40) VALUE 'Thank you for using CCDA application... '
01 WS-DATE-TIME
    05 WS-CURDATE-DATA
    10 WS-CURDATE
    15 WS-CURDATE-YEAR PIC 9(04)
    15 WS-CURDATE-MONTH PIC 9(02)
    15 WS-CURDATE-DAY PIC 9(02)
    10 WS-CURDATE-N REDEFINES WS-CURDATE PIC 9(08)
    10 WS-CURTIME
    15 WS-CURTIME-HOURS PIC 9(02)
    15 WS-CURTIME-MINUTE PIC 9(02)
    15 WS-CURTIME-SECOND PIC 9(02)
    15 WS-CURTIME-MILSEC PIC 9(02)
    10 WS-CURTIME-N REDEFINES WS-CURTIME PIC 9(08)
    05 WS-CURDATE-MM-DD-YY
    10 WS-CURDATE-MM PIC 9(02)
    10 FILLER PIC X(01) VALUE '/'
    10 WS-CURDATE-DD PIC 9(02)
    10 FILLER PIC X(01) VALUE '/'
    10 WS-CURDATE-YY PIC 9(02)
    05 WS-CURTIME-HH-MM-SS
    10 WS-CURTIME-HH PIC 9(02)
    10 FILLER PIC X(01) VALUE ':'
    10 WS-CURTIME-MM PIC 9(02)
    10 FILLER PIC X(01) VALUE ':'
    10 WS-CURTIME-SS PIC 9(02)
    05 WS-TIMESTAMP
    10 WS-TIMESTAMP-DT-YYYY PIC 9(04)
    10 FILLER PIC X(01) VALUE '-'
    10 WS-TIMESTAMP-DT-MM PIC 9(02)
    10 FILLER PIC X(01) VALUE '-'
    10 WS-TIMESTAMP-DT-DD PIC 9(02)
    10 FILLER PIC X(01) VALUE ' '
    10 WS-TIMESTAMP-TM-HH PIC 9(02)
    10 FILLER PIC X(01) VALUE ':'
    10 WS-TIMESTAMP-TM-MM PIC 9(02)
    10 FILLER PIC X(01) VALUE ':'
    10 WS-TIMESTAMP-TM-SS PIC 9(02)
    10 FILLER PIC X(01) VALUE '.'
    10 WS-TIMESTAMP-TM-MS6 PIC 9(06)
01 CCDA-COMMON-MESSAGES
    05 CCDA-MSG-THANK-YOU PIC X(50) VALUE 'Thank you for using CardDemo application...      '
    05 CCDA-MSG-INVALID-KEY PIC X(50) VALUE 'Invalid key pressed. Please see below...         '
01 SEC-USER-DATA
    05 SEC-USR-ID PIC X(08)
    05 SEC-USR-FNAME PIC X(20)
    05 SEC-USR-LNAME PIC X(20)
    05 SEC-USR-PWD PIC X(08)
    05 SEC-USR-TYPE PIC X(01)
    05 SEC-USR-FILLER PIC X(23)
01 DFHAID
    05 DFHNULL PIC X VALUE X'00'
    05 DFHENTER PIC X VALUE "'"
    05 DFHCLEAR PIC X VALUE '_'
    05 DFHPA1 PIC X VALUE '%'
    05 DFHPA2 PIC X VALUE '>'
    05 DFHPA3 PIC X VALUE ','
    05 DFHPF1 PIC X VALUE '1'
    05 DFHPF2 PIC X VALUE '2'
    05 DFHPF3 PIC X VALUE '3'
    05 DFHPF4 PIC X VALUE '4'
    05 DFHPF5 PIC X VALUE '5'
    05 DFHPF6 PIC X VALUE '6'
    05 DFHPF7 PIC X VALUE '7'
    05 DFHPF8 PIC X VALUE '8'
    05 DFHPF9 PIC X VALUE '9'
    05 DFHPF10 PIC X VALUE ':'
    05 DFHPF11 PIC X VALUE '#'
    05 DFHPF12 PIC X VALUE '@'
    05 DFHPF13 PIC X VALUE 'A'
    05 DFHPF14 PIC X VALUE 'B'
    05 DFHPF15 PIC X VALUE 'C'
    05 DFHPF16 PIC X VALUE 'D'
    05 DFHPF17 PIC X VALUE 'E'
    05 DFHPF18 PIC X VALUE 'F'
    05 DFHPF19 PIC X VALUE 'G'
    05 DFHPF20 PIC X VALUE 'H'
    05 DFHPF21 PIC X VALUE 'I'
    05 DFHPF22 PIC X VALUE '['
    05 DFHPF23 PIC X VALUE '.'
    05 DFHPF24 PIC X VALUE '<'
01 DFHBMSCA
    05 DFHBMPRO PIC X VALUE '-'
    05 DFHBMUNP PIC X VALUE ' '
    05 DFHBMUNN PIC X VALUE '&'
    05 DFHBMPRF PIC X VALUE '/'
    05 DFHBMASK PIC X VALUE '0'
    05 DFHBMASF PIC X VALUE '1'
    05 DFHBMASB PIC X VALUE '8'
    05 DFHBMBRY PIC X VALUE 'H'
    05 DFHBMDAR PIC X VALUE '<'
    05 DFHBMFSE PIC X VALUE 'A'
    05 DFHDFCOL PIC X VALUE X'FF'
    05 DFHBLUE PIC X VALUE '1'
    05 DFHRED PIC X VALUE '2'
    05 DFHPINK PIC X VALUE '3'
    05 DFHGREEN PIC X VALUE '4'
    05 DFHTURQ PIC X VALUE '5'
    05 DFHYELLO PIC X VALUE '6'
    05 DFHNEUTR PIC X VALUE '7'
LINKAGE:
01 DFHCOMMAREA
    05 LK-COMMAREA PIC X(01) OCCURS 1 TO 32767 DEPENDING ON EIBCALEN
"""


# TRACE: COBOL L71-L110 (MAIN-PARA)
def main_para(w):
    # TRACE: COBOL L73-L76 (MAIN-PARA)
    w.set("ERR-FLG-OFF")
    move(SPACES, w["WS-MESSAGE"], w["ERRMSGO OF COUSR1AO"])
    # TRACE: COBOL L78-L105 (MAIN-PARA)
    if w["EIBCALEN"] == 0:
        move('COSGN00C', w["CDEMO-TO-PROGRAM"])
        w.perform(return_to_prev_screen)
    else:
        move(w["DFHCOMMAREA"].part(1, w["EIBCALEN"]), w["CARDDEMO-COMMAREA"])
        if not w.on("CDEMO-PGM-REENTER"):
            w.set("CDEMO-PGM-REENTER")
            move(LOW_VALUES, w["COUSR1AO"])
            move(-1, w["FNAMEL OF COUSR1AI"])
            w.perform(send_usradd_screen)
        else:
            w.perform(receive_usradd_screen)
            if w["EIBAID"] == w["DFHENTER"]:
                w.perform(process_enter_key)
            elif w["EIBAID"] == w["DFHPF3"]:
                move('COADM01C', w["CDEMO-TO-PROGRAM"])
                w.perform(return_to_prev_screen)
            elif w["EIBAID"] == w["DFHPF4"]:
                w.perform(clear_current_screen)
            else:
                move('Y', w["WS-ERR-FLG"])
                move(-1, w["FNAMEL OF COUSR1AI"])
                move(w["CCDA-MSG-INVALID-KEY"], w["WS-MESSAGE"])
                w.perform(send_usradd_screen)
    # TRACE: COBOL L107-L110 (MAIN-PARA)
    # EXEC CICS RETURN
    w.exec('COUSR01C:107', w["EIBRESP"], w["EIBRESP2"], w["WS-TRANID"], w["CARDDEMO-COMMAREA"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L115-L160 (PROCESS-ENTER-KEY)
def process_enter_key(w):
    # TRACE: COBOL L117-L151 (PROCESS-ENTER-KEY)
    if w["FNAMEI OF COUSR1AI"] == SPACES or w["FNAMEI OF COUSR1AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('First Name can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["FNAMEL OF COUSR1AI"])
        w.perform(send_usradd_screen)
    elif w["LNAMEI OF COUSR1AI"] == SPACES or w["LNAMEI OF COUSR1AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Last Name can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["LNAMEL OF COUSR1AI"])
        w.perform(send_usradd_screen)
    elif w["USERIDI OF COUSR1AI"] == SPACES or w["USERIDI OF COUSR1AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('User ID can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["USERIDL OF COUSR1AI"])
        w.perform(send_usradd_screen)
    elif w["PASSWDI OF COUSR1AI"] == SPACES or w["PASSWDI OF COUSR1AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('Password can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["PASSWDL OF COUSR1AI"])
        w.perform(send_usradd_screen)
    elif w["USRTYPEI OF COUSR1AI"] == SPACES or w["USRTYPEI OF COUSR1AI"] == LOW_VALUES:
        move('Y', w["WS-ERR-FLG"])
        move('User Type can NOT be empty...', w["WS-MESSAGE"])
        move(-1, w["USRTYPEL OF COUSR1AI"])
        w.perform(send_usradd_screen)
    else:
        move(-1, w["FNAMEL OF COUSR1AI"])
        pass
    # TRACE: COBOL L153-L160 (PROCESS-ENTER-KEY)
    if not w.on("ERR-FLG-ON"):
        move(w["USERIDI OF COUSR1AI"], w["SEC-USR-ID"])
        move(w["FNAMEI OF COUSR1AI"], w["SEC-USR-FNAME"])
        move(w["LNAMEI OF COUSR1AI"], w["SEC-USR-LNAME"])
        move(w["PASSWDI OF COUSR1AI"], w["SEC-USR-PWD"])
        move(w["USRTYPEI OF COUSR1AI"], w["SEC-USR-TYPE"])
        w.perform(write_user_sec_file)


# TRACE: COBOL L165-L178 (RETURN-TO-PREV-SCREEN)
def return_to_prev_screen(w):
    # TRACE: COBOL L167-L174 (RETURN-TO-PREV-SCREEN)
    if w["CDEMO-TO-PROGRAM"] == LOW_VALUES or w["CDEMO-TO-PROGRAM"] == SPACES:
        move('COSGN00C', w["CDEMO-TO-PROGRAM"])
    move(w["WS-TRANID"], w["CDEMO-FROM-TRANID"])
    move(w["WS-PGMNAME"], w["CDEMO-FROM-PROGRAM"])
    move(ZEROS, w["CDEMO-PGM-CONTEXT"])
    # TRACE: COBOL L175-L178 (RETURN-TO-PREV-SCREEN)
    # EXEC CICS XCTL
    w.exec('COUSR01C:175', w["EIBRESP"], w["EIBRESP2"], w["CDEMO-TO-PROGRAM"], w["CARDDEMO-COMMAREA"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L184-L196 (SEND-USRADD-SCREEN)
def send_usradd_screen(w):
    # TRACE: COBOL L186-L188 (SEND-USRADD-SCREEN)
    w.perform(populate_header_info)
    move(w["WS-MESSAGE"], w["ERRMSGO OF COUSR1AO"])
    # TRACE: COBOL L190-L196 (SEND-USRADD-SCREEN)
    # EXEC CICS SEND
    w.exec('COUSR01C:190', w["EIBRESP"], w["EIBRESP2"], 'COUSR1A', 'COUSR01', w["COUSR1AO"])
    if w["LG-ACT"] == 1:
        raise GoBack


# TRACE: COBOL L201-L209 (RECEIVE-USRADD-SCREEN)
def receive_usradd_screen(w):
    # EXEC CICS RECEIVE
    w.exec('COUSR01C:203', w["EIBRESP"], w["EIBRESP2"], 'COUSR1A', 'COUSR01', w["COUSR1AI"], w["WS-RESP-CD"], w["WS-REAS-CD"])


# TRACE: COBOL L214-L233 (POPULATE-HEADER-INFO)
def populate_header_info(w):
    # TRACE: COBOL L216-L233 (POPULATE-HEADER-INFO)
    move(current_date(), w["WS-CURDATE-DATA"])
    move(w["CCDA-TITLE01"], w["TITLE01O OF COUSR1AO"])
    move(w["CCDA-TITLE02"], w["TITLE02O OF COUSR1AO"])
    move(w["WS-TRANID"], w["TRNNAMEO OF COUSR1AO"])
    move(w["WS-PGMNAME"], w["PGMNAMEO OF COUSR1AO"])
    move(w["WS-CURDATE-MONTH"], w["WS-CURDATE-MM"])
    move(w["WS-CURDATE-DAY"], w["WS-CURDATE-DD"])
    move(w["WS-CURDATE-YEAR"].part(3, 2), w["WS-CURDATE-YY"])
    move(w["WS-CURDATE-MM-DD-YY"], w["CURDATEO OF COUSR1AO"])
    move(w["WS-CURTIME-HOURS"], w["WS-CURTIME-HH"])
    move(w["WS-CURTIME-MINUTE"], w["WS-CURTIME-MM"])
    move(w["WS-CURTIME-SECOND"], w["WS-CURTIME-SS"])
    move(w["WS-CURTIME-HH-MM-SS"], w["CURTIMEO OF COUSR1AO"])


# TRACE: COBOL L238-L274 (WRITE-USER-SEC-FILE)
def write_user_sec_file(w):
    # TRACE: COBOL L240-L248 (WRITE-USER-SEC-FILE)
    # EXEC CICS WRITE
    w.exec('COUSR01C:240', w["EIBRESP"], w["EIBRESP2"], w["WS-USRSEC-FILE"], w["SEC-USER-DATA"], w["SEC-USR-ID"],
        w["WS-RESP-CD"], w["WS-REAS-CD"])
    # TRACE: COBOL L250-L274 (WRITE-USER-SEC-FILE)
    if w["WS-RESP-CD"] == 0:
        w.perform(initialize_all_fields)
        move(SPACES, w["WS-MESSAGE"])
        move(w["DFHGREEN"], w["ERRMSGC OF COUSR1AO"])
        string_into(w["WS-MESSAGE"], 'User ', (w["SEC-USR-ID"], SPACES), ' has been added ...')
        w.perform(send_usradd_screen)
    elif w["WS-RESP-CD"] == 15 or w["WS-RESP-CD"] == 14:
        move('Y', w["WS-ERR-FLG"])
        move('User ID already exist...', w["WS-MESSAGE"])
        move(-1, w["USERIDL OF COUSR1AI"])
        w.perform(send_usradd_screen)
    else:
        move('Y', w["WS-ERR-FLG"])
        move('Unable to Add User...', w["WS-MESSAGE"])
        move(-1, w["FNAMEL OF COUSR1AI"])
        w.perform(send_usradd_screen)


# TRACE: COBOL L279-L282 (CLEAR-CURRENT-SCREEN)
def clear_current_screen(w):
    # TRACE: COBOL L281-L282 (CLEAR-CURRENT-SCREEN)
    w.perform(initialize_all_fields)
    w.perform(send_usradd_screen)


# TRACE: COBOL L287-L295 (INITIALIZE-ALL-FIELDS)
def initialize_all_fields(w):
    # TRACE: COBOL L289-L295 (INITIALIZE-ALL-FIELDS)
    move(-1, w["FNAMEL OF COUSR1AI"])
    move(SPACES, w["USERIDI OF COUSR1AI"], w["FNAMEI OF COUSR1AI"], w["LNAMEI OF COUSR1AI"], w["PASSWDI OF COUSR1AI"],
        w["USRTYPEI OF COUSR1AI"], w["WS-MESSAGE"])


PROGRAM = Program("COUSR01C", DATA, [
    main_para, process_enter_key, return_to_prev_screen, send_usradd_screen, receive_usradd_screen, populate_header_info,
    write_user_sec_file, clear_current_screen, initialize_all_fields], using=('DFHCOMMAREA',))


def run(files: dict) -> dict:
    return play(PROGRAM, files)
