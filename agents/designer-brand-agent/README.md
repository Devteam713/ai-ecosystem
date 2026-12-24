# Designer/Brand Agent

Brand register over a JSON file **you supply**: brand guidelines register,
asset inventory (name/type/path/version), color/typography design tokens
exported as CSS variables or JSON, design-review checklist runs, and a
consistency checker that scans supplied text/CSS files for hex colors and
font-family declarations and flags anything off-brand vs the tokens.
Missing sections/fields are reported **unavailable**, never invented.
Python 3.12, standard library only; no database, no connectors, no
network. Original code, no vendor branding.

The gate to real brand data is explicit: **Erik supplies the register
JSON** (and any CSS/text files to check). Nothing here connects to Figma,
Canva, a DAM or a website, or claims to; bundled example data is labeled
synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/designer-brand-agent
python3 -m branddesign demo                                  # labeled synthetic sample
python3 -m branddesign guidelines brand.json
python3 -m branddesign assets     brand.json --check-paths   # optional local path existence
python3 -m branddesign tokens     brand.json                 # JSON
python3 -m branddesign tokens     brand.json --format css    # raw CSS variables
python3 -m branddesign checklist                             # 12-item review checklist
python3 -m branddesign review --answers '{"contrast":"pass","voice_tone":"fail"}' --subject "landing page"
python3 -m branddesign reviews    brand.json                 # scored review history
python3 -m branddesign check      brand.json site.css page.html
python3 -m branddesign add-guideline brand.json --category voice --rule "Plain copy"
python3 -m branddesign add-asset brand.json --name logo-primary --type logo --path assets/logo.svg --version 2.1.0
python3 -m unittest discover -s tests -v                     # 18 tests
```

JSON on stdout except `tokens --format css` (raw CSS for piping to a
file). Exit codes: **0** ok (unavailable reported in-band), **2**
usage/input error with a clean `error: ...` on stderr. `add-*` commands
rewrite the register file in place.

## Register format

```json
{"brand": "Name",
 "guidelines": [{"id","category","rule","detail"?,"updated"?}],
 "assets":     [{"name","type","path","version","owner"?,"notes"?}],
 "tokens":     {"colors": {"primary": "#12355b"},
                "fonts": {"body": "Example Sans, sans-serif"},
                "typography": {"h1": "2.5rem/1.1"}},
 "reviews":    [{"date","reviewer"?,"subject"?,
                 "answers": {"contrast": "pass|fail|na", ...}}]}
```

Asset types: `logo icon photo illustration font template document video
other`. Duplicate asset name+version is rejected. Guideline/asset entries
missing required fields are listed under `incomplete_entries` /
`missing_fields`, not silently dropped.

## Tokens, review, consistency — definitions and limits

- **Tokens**: color values must be `#rgb`/`#rrggbb`/`#rrggbbaa` and are
  normalized to lowercase expanded hex; invalid names/values are named in
  `errors`, never fixed by guessing. CSS export emits `--color-*`,
  `--font-*`, `--type-*` custom properties under `:root`.
- **Review**: fixed 12-item checklist (logo, color/contrast, typography,
  layout, imagery, copy, assets, accessibility, delivery). A human
  reviewer answers pass/fail/na; score = pass/(pass+fail), na and
  unanswered excluded, verdict `fail` if any fail, `incomplete` if any
  unanswered, else `pass`. **The agent does not judge designs** — it
  scores answers supplied to it. Contrast is a checklist item for the
  reviewer, not computed here.
- **Consistency**: textual scan of the files given. Hex colors are
  normalized before comparison (so `#FFF` matches a `#ffffff` token);
  every family named in a font token stack counts as on-brand; generic
  families (serif, sans-serif, …) and `var(...)` are ignored. It cannot
  see colors/fonts inside images, canvas, or runtime-generated styles,
  and it does not resolve CSS cascade/inheritance — that limit is stated
  in every result.

## LangChain tools

`branddesign/langchain_tools.py`: `brand_summary(register_path)`,
`export_tokens(register_path, fmt)`, `check_consistency(register_path,
target_path)`, `score_review(answers_json, subject)` — JSON strings,
wrapped with `@tool` when `langchain_core` is importable, plain functions
otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) forbids inventing
brand rules/assets/colors, requires stating the textual-scan limit, and
requires calling synthetic data synthetic.

## Demo (real run on labeled synthetic data)

`python3 -m branddesign demo` on `examples/synthetic_brand.json` +
`examples/synthetic_sample.css` — **invented sample brand, not Erik's**
(see `examples/README.md`). Run 2026-12-24:

- 5 guidelines (logo/color/typography/voice/imagery), 6 assets
  (2 logo, 1 each icon/photo/template/font), no missing fields
- Tokens: 5 colors, 3 fonts, 4 typography → 12 CSS variables exported
- Stored review: 9 pass / 2 fail / 1 na → **81.82%**, verdict **fail**
  (failing: colors_on_token, accessibility)
- Consistency check on the sample CSS: **not consistent** — 2 off-brand
  colors (`#ff00ff`, `#00cc66`) and 1 off-brand font (Comic Sans MS),
  all planted in the sample on purpose

## Testing

18 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
guideline/asset summaries + missing-section unavailability, add +
duplicate/bad-type validation, missing-field reporting, hex
normalization/rejection, CSS + JSON token export, bad token named,
review scoring/verdict/incomplete/bad-answer rejection, off-brand
color+font flagging, on-brand clean scan, CLI roundtrip + exit codes,
demo, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the register JSON and files to check.
  No Figma/Canva/DAM/website connectors are built or claimed; adding one
  is a separate, explicitly-approved step with its own credentials.
- Register/tracking only: it does not design, generate assets, judge
  aesthetics, compute contrast ratios, or publish/apply brand changes
  anywhere.
- Single JSON file, in-memory: right-sized for one brand's register, not
  a multi-brand DAM. No locking — don't run concurrent `add-*` writers.
- Asset `--check-paths` only stats local paths; URLs are reported
  `skipped_url`, never fetched.

## License

MIT — see LICENSE.
