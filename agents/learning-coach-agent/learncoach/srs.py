"""Spaced repetition, classic SM-2 (Wozniak): ease factor starts 2.5 (floor 1.3),
intervals 1d, 6d, then previous interval x ease. Grade 0..5; grade<3 resets repetitions."""
from __future__ import annotations
from datetime import date, timedelta
from .store import LearnError
def new_card(card_id,front,back,today=None):
    if not card_id or not front: raise LearnError("card needs id and front")
    d=date.fromisoformat(today) if today else date.today()
    return {"id":card_id,"front":front,"back":back or "unavailable","ease":2.5,
            "interval_days":0,"repetitions":0,"due":d.isoformat(),"last_grade":None}
def add_card(store,card):
    if any(c.get("id")==card["id"] for c in store["cards"]): raise LearnError(f"duplicate card id: {card['id']}")
    store["cards"].append(card); return card
def review_card(card,grade,today=None):
    if not 0<=int(grade)<=5: raise LearnError("grade must be 0..5")
    grade=int(grade); d=date.fromisoformat(today) if today else date.today()
    card=dict(card); ease=float(card.get("ease",2.5)); reps=int(card.get("repetitions",0))
    interval=int(card.get("interval_days",0))
    if grade<3:
        reps=0; interval=1
    else:
        reps+=1
        interval=1 if reps==1 else 6 if reps==2 else max(1,round(interval*ease))
    ease=max(1.3, ease + (0.1 - (5-grade)*(0.08 + (5-grade)*0.02)))
    card.update(ease=round(ease,4),repetitions=reps,interval_days=interval,
                due=(d+timedelta(days=interval)).isoformat(),last_grade=grade)
    return card
def review_in_store(store,card_id,grade,today=None):
    for i,c in enumerate(store["cards"]):
        if c.get("id")==card_id:
            store["cards"][i]=review_card(c,grade,today); return store["cards"][i]
    raise LearnError(f"unknown card: {card_id}")
def due_cards(cards,as_of=None):
    today=date.fromisoformat(as_of) if as_of else date.today()
    due=[c for c in cards if c.get("due") and date.fromisoformat(c["due"])<=today]
    due.sort(key=lambda c:c["due"])
    return {"as_of":today.isoformat(),"due_count":len(due),"due":due,"total_cards":len(cards)}
