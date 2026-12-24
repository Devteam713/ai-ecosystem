# Video Production Agent

Script/shot-list builder, production checklist runs, an
approval-gated publish queue, and an asset register. Python 3.12,
standard library only; no network, no platform connectors, no
credentials. Original code, no vendor branding. TEAM 4 — Content & Media.

**This agent never uploads or publishes.** The queue moves
`draft → approved → ready_to_publish` and `published` is **always
false** in every record and output:

- `queue-add` creates a draft.
- `queue-approve --by Erik` is the approval gate — a named human, no
  default approver. Drafts cannot jump to ready.
- `ready_to_publish` means Erik uploads manually on the platform.
  There is no upload/publish command and no LangChain tool for it.

Missing data is unavailable, never invented (asset rights/checksum/
local-file existence only when supplied). Bundled example data is
labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/video-production-agent
python3 -m videoproduction demo
python3 -m videoproduction script --title "Launch mistakes" \
    --hook "Stop making these mistakes" \
    --section "Mistake one: shipping without a checklist" \
    --cta "Subscribe for more"
python3 -m videoproduction checklist-create --title "Launch mistakes"
python3 -m videoproduction checklist-check run-0001 --stage pre_production --item script_locked
python3 -m videoproduction queue-add --title "Launch mistakes" --platform youtube --planned-for 2026-12-28
python3 -m videoproduction queue-approve vid-0001 --by Erik
python3 -m videoproduction queue-ready vid-0001   # published stays false
python3 -m videoproduction asset-add --name thumb.png --type thumbnail --rights "own artwork"
python3 -m videoproduction asset-list
python3 -m unittest discover -s tests -v   # 11 tests
```

State lives in one JSON store (`--store`, default `video-store.json`),
atomic writes. JSON on stdout; exit **0** ok, **2** input/state error
(including gate-skipping attempts).

## How it works

- **Script/shot-list**: hook + sections (`Heading: body`) + CTA →
  segments with word counts, estimated seconds, and a shot per segment
  (talking-head closeup / talking-head + b-roll — suggestions Erik
  overrides). Duration assumes **130 spoken words/minute**, stated in
  every output; actual pace varies.
- **Checklist runs**: 14 items across pre-production (5), production
  (4), post-production (5), with progress %; check/undo per item.
- **Asset register**: name/type/location/rights as supplied; local
  paths get an existence check, URLs are never fetched; missing
  rights returns unavailable with "verify before use".

## LangChain tools

`videoproduction/langchain_tools.py`: `script_builder`,
`checklist_status`, `queue_status`, `asset_register`
(read-only status) — JSON strings, `@tool`-wrapped when
`langchain_core` is importable. Deliberately no approve/upload/publish
tool. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) enforces the gate.

## Demo (real run on labeled synthetic data, 2026-12-24)

`python3 -m videoproduction demo` — **generated sample data, not
Erik's records**:

- Synthetic script: 5 segments, 34 words, est. **15.7s** at 130 wpm
- Checklist run: 2/14 done (14.3%)
- Queue item taken draft → approved (Erik, synthetic demo) →
  ready_to_publish, `published: false`; nothing uploaded anywhere
- One synthetic thumbnail asset registered

## Honest limits / gates

- No rendering, editing, captioning, or uploading — planning and
  tracking only. Platform rules (titles, disclosures, copyright) are
  Erik's check before manual upload.
- Shot suggestions are a fixed template, not cinematography advice.
- Single-writer JSON store; concurrent writers can overwrite.
- Upload integration is a gate: Erik's own accounts/tokens, separate
  explicit approval, never assumed.

## License

MIT — see LICENSE.
