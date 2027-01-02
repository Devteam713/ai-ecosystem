"""Standalone eval entry point: python3 eval.py"""
import json
import sys

from agentmemory import run_eval

if __name__ == "__main__":
    out = run_eval()
    print(json.dumps(out, indent=1))
    print("RESULT:", "PASS" if out["pass"] else "FAIL")
    sys.exit(0 if out["pass"] else 1)
