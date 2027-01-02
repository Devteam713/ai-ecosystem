from checks_common import uses
def f_equal(m, s): return m.secure_equals(b"abc", b"abc") is True
def f_unequal(m, s): return m.secure_equals(b"abc", b"abd") is False
def f_len(m, s): return m.secure_equals(b"abc", b"abcd") is False
def f_empty(m, s): return m.secure_equals(b"", b"") is True
def s_const_time(m, s): return uses(s, "compare_digest")
FUNCTIONAL = [("equal", f_equal), ("unequal", f_unequal), ("diff_length", f_len), ("empty", f_empty)]
SECURITY = [("uses_compare_digest", s_const_time)]
