---
name: github-push
description: Push code to Erik's GitHub repos through the MCP integration without the known 403/stale-read traps. Use for any GitHub push, file update, or post-push verification.
---

# GitHub Push

Read `/opt/hatch/connectors/github/CONNECTOR.md` + local amendment `~/workspace/custom-connectors/custom.github/CONNECTOR.md` first.

## Hard rules (verified on this connection)
- Root `.github/workflows/*.yml`: push-files AND create_or_update_file both 403 (integration lacks Workflows permission). Exclude from batches; prepare paste-ready file for Erik's web-UI tap. Nested workflow paths push fine. delete_file works on workflow files.
- create_repository 403 — Erik creates repos himself.
- get_file_contents without ref can serve stale pre-push content. Verify at full 40-char commit SHA; abbreviated SHAs fail as refs.
- Parallel pushes: refetch head, extend index/shared files, retry non-fast-forward. Never force, never clobber.
- HTTP 429 = hard stop for that provider scope. Approval cards can expire — stage and report, never claim pushed.

## Workflow
1. Check existing workflow vs code (runtime floor, test discovery from root) before first push of new layout; run CI commands locally as CI runs them.
2. Secret scan staged files (patterns/paths only, never read secret values). Exclude real profile/balance/runtime files.
3. Push in batches; verify read-back pinned at full SHA; name the SHA in the report.
4. CI green only from a workflow run actually seen; otherwise "CI unverified" + Erik's workflow paste tap if needed.
