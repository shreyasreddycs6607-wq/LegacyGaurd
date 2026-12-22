/* Stand-in for CardDemo's MVSWAIT assembler routine (an MVS STIMER wait). Off the mainframe
   there is nothing to wait for in a test, so it returns at once. */
int MVSWAIT(void *centiseconds) { (void)centiseconds; return 0; }
