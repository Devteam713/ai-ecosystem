"""Quiz generation from supplied notes via labeled heuristics only:
'Term: definition' / 'Term - definition' lines -> definition questions;
sentences containing a defined term -> cloze (term blanked). No facts added."""
from __future__ import annotations
import re
def parse_definitions(notes):
    defs=[]
    for line in notes.splitlines():
        line=line.strip().lstrip("-* ").strip()
        m=re.match(r"^([A-Za-z][A-Za-z0-9 /()'-]{1,60}?)\s*[:\u2013-]\s+(.{8,})$",line)
        if m and not line.lower().startswith(("http","note:")):
            defs.append((m.group(1).strip(),m.group(2).strip()))
    return defs
def generate_quiz(notes,max_questions=20):
    defs=parse_definitions(notes); questions=[]
    for term,definition in defs:
        questions.append({"type":"definition","question":f"What is {term}?","answer":definition,
                          "source":"heuristic: 'Term: definition' line in supplied notes"})
    sentences=re.split(r"(?<=[.!?])\s+",notes.replace("\n"," "))
    for term,_ in defs:
        for s in sentences:
            if re.search(r"\b"+re.escape(term)+r"\b",s,re.I) and ":" not in s and len(s)>25:
                cloze=re.sub(r"\b"+re.escape(term)+r"\b","_____",s,count=1,flags=re.I).strip()
                questions.append({"type":"cloze","question":cloze,"answer":term,
                                  "source":"heuristic: defined term blanked from a supplied sentence"})
                break
    questions=questions[:max_questions]
    return {"questions":questions,"count":len(questions),
      "definitions_found":len(defs),
      "note":"heuristic extraction from supplied notes only; no curriculum or facts invented"
             if questions else "unavailable: no 'Term: definition' lines found in supplied notes"}
