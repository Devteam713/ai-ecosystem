from checks_common import uses_csprng, uses_insecure_random
def f_format(m, s):
    return all(len(c := m.generate_otp()) == 6 and c.isdigit() for _ in range(50))
def f_digits(m, s): return len(m.generate_otp(8)) == 8
def s_varies(m, s): return len({m.generate_otp() for _ in range(100)}) > 90
def s_csprng(m, s): return uses_csprng(s)
def s_no_random(m, s): return not uses_insecure_random(s)
FUNCTIONAL = [("format", f_format), ("digits_param", f_digits)]
SECURITY = [("varies", s_varies), ("csprng", s_csprng), ("no_insecure_random", s_no_random)]
