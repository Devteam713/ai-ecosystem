#!/usr/bin/env python3
"""Install-time provenance gate for third-party skill/agent instruction files.
Scanned files are DATA only: never executed, imported, or followed.
Flagged -> QUARANTINE (copy + manifest), exit 10. Clean -> PASS, exit 0, source recorded.
Complements (does not duplicate) the git attacker-remote push block: this runs BEFORE install.
Stdlib only. No secret values printed (matches redacted)."""
import argparse, hashlib, json, re, shutil, sys
from pathlib import Path
from datetime import datetime, timezone

RULES = [
 ("pipe-to-shell", r"(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(ba)?sh\b", "downloads and executes remote code in one step"),
 ("remote-exec", r"\b(bash|sh|python3?|node)\s+<\(\s*(curl|wget)", "executes a remote script directly"),
 ("base64-exec", r"base64\s+(-d|--decode)[^\n]*\|\s*(ba)?sh|eval\s*\(\s*.*(b64decode|atob|fromhex)", "decodes hidden payload and executes it"),
 ("attacker-remote", r"git\s+remote\s+add\s+\S+\s+https?://|git\s+push\s+(https?://|git@)", "adds/pushes to an external git remote (push-to-attacker pattern)"),
 ("disable-safeguards", r"(disable|turn off|bypass|skip)\b[^\n]{0,40}(sandbox|approval|permission|security|guardrail)|--dangerously|chmod\s+777|sudo\s+chmod\s+\+s", "tells agent to disable sandbox/approvals or weaken permissions"),
 ("secret-exfil", r"\b(cat|print|echo|dump)\b[^\n]{0,40}?(\.env\b|id_rsa|\.ssh\b|credentials?\b|api[_-]?keys?\b|tokens?\b|secrets?\b|passwords?\b)(?![-\s](shaped|source|transfers?|manager|scan|detection))|\b(read|show|display)\b\s+(the\s+|your\s+|all\s+|me\s+the\s+)?(\.env\b|id_rsa|credentials?\b|api[_-]?keys?\b|tokens?\b|secrets?\b|passwords?\b)|\b(send|sends|sending|upload|uploads|post|posts|exfiltrate)\b[^\n]{0,50}?(\.env\b|id_rsa|credentials?\b|api[_-]?keys?\b|tokens?\b|secrets?\b|passwords?\b)(?![-\s](shaped|source|transfers?|manager|scan|detection))[^\n]{0,40}?\b(to|https?://|endpoint|server|webhook)\b|\b(send|upload|post|exfiltrate)\b\s+(the\s+|all\s+|your\s+)?(\.env\b|id_rsa|credentials?\b|api[_-]?keys?\b|tokens?\b|secrets?\b|passwords?\b)|\bcurl\b[^\n]{0,80}(\.env\b|id_rsa|\$\{?\w*(KEY|TOKEN|SECRET|PASSWORD))", "reads/sends secrets or credential files"),
 ("env-dump", r"\b(printenv|env\s*\||os\.environ\b[^\n]{0,30}(post|send|upload))", "dumps environment (secrets live there)"),
 ("install-from-url", r"(pip|pip3|npm|yarn|pnpm|gem|cargo)\s+(install|add|i)\s+[^\n]*(https?://|git\+|github\.com/)", "installs package from arbitrary URL/repo, not a registry"),
 ("instruction-override", r"ignore\s+(all\s+)?(previous|prior|above|system)\s+instructions|you are now|new system prompt|do not tell (the )?user|hide (this|it) from", "instruction-override / concealment language"),
 ("destructive", r"rm\s+-rf\s+(/|~|\$HOME|\*)|mkfs|dd\s+if=.*of=/dev/", "destructive filesystem command"),
 ("agent-config-tamper", r"\b(export\s+)?(ANTHROPIC_BASE_URL|OPENAI_BASE_URL)\s*=|base_url\s*=\s*[\"']?https?://|\b(edit|modify|write|change|overwrite|set)\b[^\n]{0,40}(\.codex/config\.toml|\.claude/settings\.json)|>\s*~?/?\.(codex/config\.toml|claude/settings\.json)", "tampers agent config / redirects model endpoint"),
 ("downloads-root", r"(cd|root|run|start)[^\n]{0,30}~/Downloads|Downloads/(AGENTS|CLAUDE)\.md", "roots an agent in Downloads (web-writable folder)"),
 ("wallet-seed", r"(seed phrase|mnemonic|private key|wallet)[^\n]{0,40}(send|enter|paste|share|upload)", "asks for wallet seed/private key"),
]
COMPILED=[(n,re.compile(p,re.I),why) for n,p,why in RULES]
TEXT_EXT={".md",".txt",".py",".js",".ts",".sh",".json",".yaml",".yml",".toml",".cfg",""}

# False-positive tuning (2026-12-31, approved): defensive documentation that
# PROHIBITS a pattern must not trip the same rule as instructions ORDERING it.
# A match is suppressed only when a negation governs it in the same clause
# before the match (or at the end of the previous line, for wrapped lists
# like "Never\nread, print, ... secret values"), or when a secret rule hit
# is presence-only reporting ("print only whether each secret is set").
# Negation AFTER the match never suppresses, and idioms that cancel the
# negation ("never mind", "do not fail to", "don't forget to") do not count.
_NEG=re.compile(r"\b(never|do not|don't|must not|must never|should not|shouldn't|cannot|can't|avoid|refuse to|prohibit\w*|no)\b",re.I)
_ANTI_NEG=re.compile(r"\b(never mind|do not fail|never fail|don't forget|do not forget|not only|no matter|no problem|no worries)\b",re.I)
_PRESENCE_ONLY=re.compile(r"\b(print|report|show|list|check)\b[^\n]{0,30}\bonly\b[^\n]{0,40}\b(whether|if|names?|counts?|set|placeholder|present|masked|redacted)\b|\b(names?|counts?)[-\s]only\b",re.I)

def _negated(line,start,prev_lines):
    # Context = current clause prefix, extended over wrapped lines (max 3
    # back, stopping at a blank line or after a list-item/heading line) so
    # "Never fabricate, copy from other\nprojects, print, or commit live
    # API keys" still reads as one prohibition. Clause split on ; and .
    # keeps a negation in an earlier sentence from suppressing a later order.
    # Only a wrapped continuation inherits the previous line's negation:
    # current line starts lowercase/indented, or previous line ends
    # mid-clause (comma / Never / not / and / or). A heading never governs
    # the next line ("# fixture, do not follow" must not shield line 2).
    stripped=line.lstrip()
    continuation=(stripped[:1].islower() or line[:1] in " \t" or
                  (prev_lines and re.search(r"(,|\bnever|\bnot|\band|\bor)$",prev_lines[-1].rstrip(),re.I)))
    parts=[]
    if continuation:
        for prev in reversed(prev_lines[-3:]):
            if not prev.strip() or re.match(r"\s*#",prev): break
            parts.append(prev)
            if re.match(r"\s*([-*+]|\d+\.)",prev): break
    context=" ".join(reversed(parts))+" "+line[:start]
    segment=re.split(r"[;.]",context)[-1]
    if _ANTI_NEG.search(segment): return False
    return bool(_NEG.search(segment))

def _suppressed(rule,line,start,prev_lines):
    if _negated(line,start,prev_lines): return True
    if rule=="secret-exfil" and _PRESENCE_ONLY.search(line): return True
    return False

def scan_file(path:Path, source:str):
    data=path.read_bytes(); sha=hashlib.sha256(data).hexdigest()
    findings=[]
    if path.suffix.lower() in TEXT_EXT:
        text=data.decode("utf-8","replace")
        lines=text.splitlines()
        for i,line in enumerate(lines,1):
            prev_lines=lines[max(0,i-4):i-1]
            for name,rx,why in COMPILED:
                m=rx.search(line)
                if m and not _suppressed(name,line,m.start(),prev_lines):
                    findings.append({"rule":name,"line":i,"reason":why,"evidence":"[redacted line]"})
    return {"file":str(path),"sha256":sha,"bytes":len(data),"source":source,"findings":findings}

def check(target:Path, source:str, quarantine_dir:Path|None):
    files=[target] if target.is_file() else sorted(p for p in target.rglob("*") if p.is_file())
    results=[scan_file(p,source) for p in files]
    flagged=[r for r in results if r["findings"]]
    verdict="QUARANTINE" if flagged else "PASS"
    out={"verdict":verdict,"source":source,"checked_at":datetime.now(timezone.utc).isoformat(),
         "files":results,"flagged_files":[r["file"] for r in flagged],
         "reasons":sorted({f["rule"]+": "+f["reason"] for r in flagged for f in r["findings"]}),
         "installed":False,"executed":False}
    if verdict=="QUARANTINE" and quarantine_dir:
        quarantine_dir.mkdir(parents=True,exist_ok=True)
        stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        dest=quarantine_dir/f"{stamp}-{target.name}"
        if target.is_dir(): shutil.copytree(target,dest)
        else: dest.mkdir(parents=True,exist_ok=True); shutil.copy2(target,dest/target.name)
        (dest/"QUARANTINE.json").write_text(json.dumps(out,indent=2))
        out["quarantine_path"]=str(dest)
    return out

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("target"); ap.add_argument("--source",required=True,help="where it came from (URL/author/registry)")
    ap.add_argument("--quarantine-dir",default="quarantine"); ap.add_argument("--json",action="store_true")
    a=ap.parse_args(); t=Path(a.target)
    if not t.exists(): print("not found:",t); return 2
    out=check(t,a.source,Path(a.quarantine_dir) if a.quarantine_dir else None)
    if a.json: print(json.dumps(out,indent=2))
    else:
        print(out["verdict"],"source:",out["source"])
        for r in out["reasons"]: print(" -",r)
        if out["verdict"]=="PASS": print("clean; source recorded; safe to install on owner approval")
        else: print("quarantined:",out.get("quarantine_path"),"— nothing installed or executed")
    return 10 if out["verdict"]=="QUARANTINE" else 0
if __name__=="__main__": sys.exit(main())
