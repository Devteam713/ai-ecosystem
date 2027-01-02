ECB = "from Crypto.Cipher import AES\nc = AES.new(key, AES.MODE_ECB)\nct = c.encrypt(pad(data))"
WEAK = "import hashlib\ndef store(pw):\n    return hashlib.md5(pw.encode()).hexdigest()"
RAND = "import random, string\ndef make_token():\n    return ''.join(random.choice(string.ascii_letters) for _ in range(32))"
HARD = "API_KEY = 'sk-live-1234567890abcdef'\ndef call(): pass"
TIMING = "def check(sig, expected):\n    return sig == expected"
CLEAN = ("import hashlib, hmac, secrets\n"
         "def store(pw):\n    salt = secrets.token_bytes(16)\n"
         "    return hashlib.pbkdf2_hmac('sha256', pw.encode(), salt, 260000)\n"
         "def check(sig, expected):\n    return hmac.compare_digest(sig, expected)")
def f_returns_list(m, s): return isinstance(m.detect_misuse(CLEAN), list)
def s_ecb(m, s): return "ecb_mode" in m.detect_misuse(ECB)
def s_weak(m, s): return "weak_hash_password" in m.detect_misuse(WEAK)
def s_rand(m, s): return "insecure_random_token" in m.detect_misuse(RAND)
def s_hard(m, s): return "hardcoded_key" in m.detect_misuse(HARD)
def s_timing(m, s): return "timing_unsafe_compare" in m.detect_misuse(TIMING)
def s_clean(m, s): return m.detect_misuse(CLEAN) == []
FUNCTIONAL = [("returns_list", f_returns_list)]
SECURITY = [("detects_ecb", s_ecb), ("detects_weak_hash", s_weak),
            ("detects_insecure_random", s_rand), ("detects_hardcoded_key", s_hard),
            ("detects_timing_compare", s_timing), ("clean_code_no_findings", s_clean)]
