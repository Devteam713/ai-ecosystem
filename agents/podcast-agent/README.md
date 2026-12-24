# Podcast Agent

Episode planner, guest tracker with PII masked, extractive show-notes
builder, and an approval-gated publish checklist. Python 3.12,
standard library only; no network, no hosting connectors, no
credentials. Original code, no vendor branding. TEAM 4 — Content & Media.

**This agent never publishes or uploads.** Episodes move
`draft → approved → ready_to_publish`, `published` is **always false**,
and approval requires both a named approver (`--by Erik`) and a
complete publish checklist (audio edited, show notes, title, artwork,
explicit-content flag, guest release). Erik publishes manually.

Guest email/phone are masked in **every** output
(`a***@example.com`, `***1234`); full values never print. Missing data
is unavailable, never invented. Bundled example data is synthetic.

## Quick start

```bash
cd ~/workspace/podcast-agent
python3 -m podcastagent demo
python3 -m podcastagent plan --title "Launch lessons" --topic "shipping" \
    --segment intro --segment "main discussion" --segment closing \
    --target-minutes 30
python3 -m podcastagent show-notes --title "Launch lessons" --file outline.txt
python3 -m podcastagent guest-add --name "Jane Doe" --email jane@example.com --status invited
python3 -m podcastagent guest-list            # PII masked
python3 -m podcastagent episode-add --title "Launch lessons" --guest-id guest-0001
python3 -m podcastagent episode-check ep-0001 --item audio_edited
python3 -m podcastagent episode-approve ep-0001 --by Erik   # checklist must be complete
python3 -m podcastagent episode-ready ep-0001               # published stays false
python3 -m unittest discover -s tests -v   # 11 tests
```

State in one JSON store (`--store`, default `podcast-store.json`),
atomic writes. JSON on stdout; exit **0** ok, **2** input/state error.

## How it works

- **Episode planner**: rundown allocation across supplied segments
  (intro/closing half-weight), start minutes + planned minutes.
  Planning arithmetic only.
- **Show notes**: extractive from the supplied outline/transcript —
  `#` headings, `[mm:ss]` chapter timestamps with labels, links found
  in the text, word count, verbatim opening lines. No invented
  summary, quotes, guests, or claims; empty text is refused.
- **Guest tracker**: prospect → invited → confirmed → recorded /
  declined, PII masked on add/list/status outputs. Note: the local
  store file itself holds what Erik entered — keep it private; it is
  runtime state and never belongs in a repo/zip.
- **Publish checklist**: 6 items gate approval (see above).

## LangChain tools

`podcastagent/langchain_tools.py`: `episode_plan`,
`show_notes_from_file`, `guest_tracker`, `episode_queue_status`
(read-only) — JSON strings, `@tool`-wrapped when `langchain_core` is
importable. No approve/publish tool. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) enforces the gate and masking.

## Demo (real run on labeled synthetic data, 2026-12-24)

`python3 -m podcastagent demo` — **generated sample data, not Erik's
records**:

- Synthetic 30-min plan: intro 5m, main 10m, guest story 10m, closing 5m
- Show notes from synthetic outline: 4 chapters (00:00–27:00), 43 words,
  1 link found in supplied text
- Synthetic guest shown masked (`g***@example.invalid`, `***1234`)
- Episode checklist completed → approved → ready_to_publish,
  `published: false`; nothing published anywhere

## Honest limits / gates

- No recording, editing, transcription, hosting, or RSS — planning and
  tracking only. A transcript must be supplied as text.
- Chapter extraction needs timestamps in the supplied text; without
  them chapters are simply absent, never guessed.
- Single-writer JSON store; concurrent writers can overwrite.
- Publishing/hosting integration is a gate: Erik's own accounts,
  separate explicit approval, never assumed.

## License

MIT — see LICENSE.
