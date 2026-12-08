# Block 5: ServiceNow work note (copy/paste)

## Goal
After `ticket ask`, save the result and print a **plain-text block** for pasting into a ServiceNow work note — no API.

## Commands
```bash
python3 -m fault_desk ticket ask <id> "question" --work-note
python3 -m fault_desk ticket work-note <id>
python3 -m fault_desk ticket work-note <id> --list
python3 -m fault_desk ticket work-note <id> --ask-id <saved-id>
```

Each successful `ticket ask` saves an row; `saved_ask_id` is printed on stderr.

## How to test
```bash
make test
```