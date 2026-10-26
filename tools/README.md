# Tools

- `registry/` — metadata + explicitly registered safe handlers. Descriptions
  are data and are never executed.
- `workspace_reader/` — root-confined reads only; refuses paths outside its
  root (symlinks resolved).
- `patch_proposer/` — returns patch proposals + diff text; never writes files.
- `sandbox_runner/` — **dry-run planner only**. It contains no subprocess
  import and never executes anything; `execute()` always raises.
