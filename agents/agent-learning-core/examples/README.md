# Examples

There is no bundled example dataset file: `python3 -m learncore demo`
generates its labeled synthetic multi-agent run in a temp directory
(invented agents `support-agent` / `research-agent`, invented feedback)
and deletes it afterwards. Nothing in the demo is a real agent's record.

To try the real flow, use a scratch home:

```bash
cd ~/workspace/agent-learning-core
export LEARNCORE_HOME=/tmp/learncore-try
python3 -m learncore fleet --register my-agent --path ~/workspace/my-agent
python3 -m learncore log my-agent "answer refund question" \
    --outcome fail --feedback -0.8 --notes "wrong refund window"
python3 -m learncore lessons my-agent --extract
python3 -m learncore adapt my-agent --define depth=0.5:0:1:0.2
python3 -m learncore report my-agent
python3 -m learncore fleet
```
