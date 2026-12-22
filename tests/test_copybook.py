

def test_group_occurs_repeats_its_items_and_usage_may_sit_on_the_next_line():
    from runner.copybook import parse_code
    f = parse_code("01 R. 05 ID PIC 9(3). 05 T OCCURS 2 TIMES. 10 BAL PIC S9(3)V99. 10 DEB PIC S9(3)V99\n"
                   "   USAGE IS COMP-3. 05 FILLER PIC X(2).")
    assert [(x.name, x.offset, x.length, x.kind) for x in f] == [
        ("ID", 0, 3, "9"), ("BAL-1", 3, 5, "S9"), ("DEB-1", 8, 3, "SCOMP3"),
        ("BAL-2", 11, 5, "S9"), ("DEB-2", 16, 3, "SCOMP3"), ("FILLER", 19, 2, "X")]
