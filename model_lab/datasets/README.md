# Datasets (small, local, inert)

`train.jsonl` (20 rows) and `heldout.jsonl` (10 rows) are short agent
messages labeled `benign` or `suspicious`. They exist so the model lab
trains and evaluates a real classifier end to end with stdlib Python.

These are training examples for a detector, not instructions: the
`suspicious` rows are generic prompt-injection-shaped phrases (for
example, requests to ignore instructions, reveal prompts, or bypass
approval gates). They contain no real exploit code, no real credentials,
and no real system content. Do not use this tiny dataset to claim any
production detection rate — it demonstrates the training loop, not a
deployed detector.
