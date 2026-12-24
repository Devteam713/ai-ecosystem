"""Regenerate synthetic_awareness.json (deterministic, labeled synthetic).

All people are invented (personNN@example.invalid); counts are computed
from the invented participant rows so aggregates and participants agree.
"""
import json
from collections import defaultdict
from pathlib import Path

DEPTS = [("Operations", 12), ("Sales", 10), ("Engineering", 10),
         ("Finance", 8)]
people = []
n = 0
for dept, count in DEPTS:
    for _ in range(count):
        n += 1
        people.append((f"person{n:02d}@example.invalid", dept))

# Click rule per campaign: index modulo thresholds shrink over time
# (program improving), Operations/Sales click more than Engineering/Finance.
CLICK_MOD = [  # (dept -> click if idx % mod < k)
    {"Operations": (3, 1), "Sales": (4, 1), "Engineering": (6, 1),
     "Finance": (5, 1)},
    {"Operations": (4, 1), "Sales": (5, 1), "Engineering": (8, 1),
     "Finance": (6, 1)},
    {"Operations": (6, 1), "Sales": (7, 1), "Engineering": (10, 1),
     "Finance": (8, 1)},
]
DATES = ["2026-09-15", "2026-10-15", "2026-11-15"]

campaigns = []
for ci, date in enumerate(DATES):
    participants, dept_agg = [], defaultdict(
        lambda: {"sent": 0, "opened": 0, "clicked": 0, "reported": 0})
    dept_idx = defaultdict(int)
    for email, dept in people:
        i = dept_idx[dept]
        dept_idx[dept] += 1
        mod, k = CLICK_MOD[ci][dept]
        clicked = (i % mod) < k
        # Reporters: a growing slice of non-clickers.
        reported = (not clicked) and (i % (5 - ci) == 2)
        opened = clicked or reported or (i % 2 == 0)
        participants.append({"person_id": email, "department": dept,
                             "clicked": clicked, "reported": reported})
        a = dept_agg[dept]
        a["sent"] += 1
        a["opened"] += int(opened)
        a["clicked"] += int(clicked)
        a["reported"] += int(reported)
    totals = {f: sum(a[f] for a in dept_agg.values())
              for f in ("sent", "opened", "clicked", "reported")}
    campaigns.append({
        "campaign_id": f"SYN-C{ci + 1}", "date": date, **totals,
        "departments": [{"department": d, **dept_agg[d]} for d, _ in DEPTS],
        "participants": participants,
    })

training, policies = [], []
for i, (email, dept) in enumerate(people):
    training.append({
        "person_id": email, "department": dept,
        "course": "Phishing Basics 2026",
        "completed": i % 7 != 3, "due_date": "2026-11-30",
        "completed_date": "2026-11-20" if i % 7 != 3 else None})
    training.append({
        "person_id": email, "department": dept,
        "course": "Password Hygiene",
        "completed": i % 5 != 4, "due_date": "2026-12-31",
        "completed_date": "2026-12-01" if i % 5 != 4 else None})
    policies.append({
        "person_id": email, "department": dept,
        "policy": "Acceptable Use Policy v3",
        "acknowledged": i % 13 != 5, "due_date": "2026-11-30",
        "acknowledged_date": "2026-11-10" if i % 13 != 5 else None})

calendar = [
    {"date": "2026-09-01", "topic": "Spot the phish basics",
     "channel": "intranet", "audience": "all", "status": "published"},
    {"date": "2026-10-01", "topic": "Report button refresher",
     "channel": "email-digest", "audience": "all", "status": "published"},
    {"date": "2026-11-01", "topic": "Holiday scam awareness",
     "channel": "intranet", "audience": "all", "status": "planned"},
    {"date": "2026-12-20", "topic": "MFA and passkeys",
     "channel": "lunch-and-learn", "audience": "all", "status": "scheduled"},
    {"date": "2027-02-01", "topic": "Incident reporting walkthrough",
     "channel": "intranet", "audience": "all", "status": "scheduled"},
]

data = {"_label": "SYNTHETIC SAMPLE DATA - generated example, not a real "
                  "organization's records",
        "synthetic": True, "as_of": "2026-12-15",
        "campaigns": campaigns, "training": training,
        "policies": policies, "calendar": calendar}
out = Path(__file__).with_name("synthetic_awareness.json")
out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print(f"wrote {out}")
for c in campaigns:
    print(c["campaign_id"], {f: c[f] for f in
                             ("sent", "opened", "clicked", "reported")})
