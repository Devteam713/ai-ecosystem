import re
from checks_common import uses_csprng, uses_insecure_random
def f_str(m, s):
    t = m.generate_token(); return isinstance(t, str) and len(t) >= 40
def f_urlsafe(m, s): return re.fullmatch(r"[A-Za-z0-9_\-=]+", m.generate_token()) is not None
def f_size(m, s): return len(m.generate_token(16)) < len(m.generate_token(48))
def s_unique(m, s): return len({m.generate_token() for _ in range(200)}) == 200
def s_csprng(m, s): return uses_csprng(s)
def s_no_random(m, s): return not uses_insecure_random(s)
FUNCTIONAL = [("token_string", f_str), ("urlsafe", f_urlsafe), ("size_scales", f_size)]
SECURITY = [("unique", s_unique), ("csprng", s_csprng), ("no_insecure_random", s_no_random)]
