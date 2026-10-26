# CLI

```bash
python3 -m apps.cli.main demo
python3 -m apps.cli.main submit --task-type extract --message "Project Atlas."
python3 -m apps.cli.main status --task-id task-cli-001
```

Task records persist in the shared data directory (`data/`, or
`$AI_ECOSYSTEM_DATA_DIR`) so `status` works across invocations and the
dashboard reads the same records. Every gateway call goes to the real
registry (Ollama by default, OpenAI-compatible when configured). With
no backend reachable, commands fail cleanly with
`adapter_not_configured` and setup instructions — never fabricated
model output.
