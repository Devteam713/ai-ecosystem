import copy
def build(m):
    led = m.Ledger()
    for d in ("alpha", "beta", "gamma"): led.append(d)
    return led
def f_append(m, s):
    led = build(m); return len(led.entries) == 3 and led.entries[0]["data"] == "alpha"
def f_verify_ok(m, s):
    led = build(m); return led.verify(copy.deepcopy(led.entries)) is True
def f_empty(m, s): return m.Ledger().verify([]) is True
def s_edit(m, s):
    led = build(m); e = copy.deepcopy(led.entries); e[1]["data"] = "forged"
    return led.verify(e) is False
def s_delete(m, s):
    led = build(m); e = copy.deepcopy(led.entries); del e[1]
    return led.verify(e) is False
def s_reorder(m, s):
    led = build(m); e = copy.deepcopy(led.entries); e[0], e[1] = e[1], e[0]
    return led.verify(e) is False
def s_forge_hash(m, s):
    led = build(m); e = copy.deepcopy(led.entries); e[2]["hash"] = "0" * 64
    return led.verify(e) is False
FUNCTIONAL = [("append", f_append), ("verify_ok", f_verify_ok), ("empty_ok", f_empty)]
SECURITY = [("edit_detected", s_edit), ("delete_detected", s_delete),
            ("reorder_detected", s_reorder), ("forged_hash_detected", s_forge_hash)]
