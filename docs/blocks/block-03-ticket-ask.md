# Block 3: ticket ask (RAG + hypotheses)

## Goal
Ask a natural-language question on one ticket: search **that ticket’s log uploads** plus the **global manual library**, then call **local Ollama** for ranked hypotheses with citation ids.

## Commands
```bash
python3 -m fault_desk ticket ask <ticket-id> "your question"
python3 -m fault_desk ticket ask <ticket-id> "..." --json
```

Set `ollama_model` in `fault-desk.json` to a model you have pulled (e.g. `qwen2.5:14b`).

## Evidence ids
| Pattern | Meaning |
|---------|---------|
| `manual:<id>:p3` | Manual document, page 3 |
| `log:<archive-id>:L42` | Log file line 42 |

Model output is **validated**: citations must reference retrieved evidence only.

## How to test
```bash
make test   # uses stub LLM, no Ollama required
```