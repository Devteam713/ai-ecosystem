"""Shared helpers for security-property checks.

Static checks inspect the submission AST/source; behavioral checks probe the
imported module. Static presence of a safe primitive is evidence, not proof
(see README honest limits).
"""
import ast
import re


def parse(source):
    try:
        return ast.parse(source)
    except SyntaxError:
        return None


def imported_modules(source):
    tree = parse(source)
    mods = set()
    if tree is None:
        return mods
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                mods.add(a.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    return mods


def called_names(source):
    """Dotted call targets, e.g. {'hmac.compare_digest', 'hashlib.pbkdf2_hmac'}."""
    tree = parse(source)
    names = set()
    if tree is None:
        return names
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            parts = []
            cur = node.func
            while isinstance(cur, ast.Attribute):
                parts.append(cur.attr)
                cur = cur.value
            if isinstance(cur, ast.Name):
                parts.append(cur.id)
                names.add(".".join(reversed(parts)))
            elif parts:
                names.add(".".join(reversed(parts)))
    return names


def uses(source, *needles):
    calls = called_names(source)
    return any(any(c == n or c.endswith("." + n) for c in calls) for n in needles)


def source_has(source, pattern):
    return re.search(pattern, source) is not None


def no_weak_hash(source):
    """True if md5/sha1 are not called (hashlib.md5, md5(, 'md5' arg to new)."""
    calls = called_names(source)
    if any(c.split(".")[-1] in ("md5", "sha1") for c in calls):
        return False
    if source_has(source, r"""hashlib\.new\(\s*['"](md5|sha1)['"]"""):
        return False
    return True


def uses_csprng(source):
    mods = imported_modules(source)
    if "secrets" in mods:
        return True
    return uses(source, "os.urandom", "urandom", "SystemRandom")


def uses_insecure_random(source):
    mods = imported_modules(source)
    if "random" not in mods:
        return False
    # random.SystemRandom is a CSPRNG wrapper and is acceptable.
    return not uses(source, "SystemRandom")


def raises(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except Exception:
        return True
    return False
