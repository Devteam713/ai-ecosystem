"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .register import load_register, guidelines_summary, asset_inventory
from .tokens import tokens_css, tokens_json
from .review import run_review
from .consistency import check_files
SYSTEM_PROMPT = """You are the designer/brand agent. You maintain the brand
guidelines register, asset inventory and color/typography tokens from a
JSON register the user supplies, run design-review checklists on answers a
human reviewer gives, and scan supplied text/CSS files for off-brand
colors/fonts.
- Never invent brand rules, assets, colors or fonts. A missing register
  section is unavailable - say so with the reason.
- The consistency check is a textual scan of supplied files only; it
  cannot see images or runtime-generated styles. State that limit.
- Review scores come from human pass/fail/na answers; unanswered items
  are incomplete, never assumed to pass. You do not judge designs.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted.
- Never publish, send or apply brand changes anywhere without Erik's
  explicit approval naming the exact action."""


def brand_summary(register_path: str) -> str:
    """Guideline counts by category + asset inventory for a register file."""
    data = load_register(register_path)
    return json.dumps({"guidelines": guidelines_summary(data),
                       "assets": asset_inventory(data)})


def export_tokens(register_path: str, fmt: str = "css") -> str:
    """Design tokens as CSS variables (fmt=css) or JSON (fmt=json)."""
    data = load_register(register_path)
    if fmt == "json":
        return json.dumps(tokens_json(data.get("tokens")))
    if fmt == "css":
        return json.dumps(tokens_css(data.get("tokens")))
    raise ValueError("fmt must be 'css' or 'json'")


def check_consistency(register_path: str, target_path: str) -> str:
    """Scan one text/CSS file for off-brand hex colors and fonts vs tokens."""
    data = load_register(register_path)
    return json.dumps(check_files([target_path], data.get("tokens")))


def score_review(answers_json: str, subject: str = "") -> str:
    """Score a design review from {item_id: pass|fail|na} answers."""
    return json.dumps(run_review(json.loads(answers_json), subject=subject))


try:
    from langchain_core.tools import tool
    brand_summary = tool(brand_summary); export_tokens = tool(export_tokens)
    check_consistency = tool(check_consistency); score_review = tool(score_review)
except ImportError:
    pass
TOOLS = [brand_summary, export_tokens, check_consistency, score_review]
