# Block 1: ticket list and show

## Goal
Inspect engineering tickets and attachments from the CLI; show ServiceNow deep link when `sys_id` is set.

## What was built
- `ticket list` — newest first (tab-separated columns)
- `ticket show <id>` — metadata, optional `servicenow_url`, archive list with SHA prefix
- `fault_desk/servicenow.py` — URL from `servicenow_inc_url_template` + `sys_id`
- `TicketStore.list_all()`

## How to run / test
```bash
python3 -m fault_desk ticket create "Demo" --inc INC8001 --sys-id abc123def
python3 -m fault_desk ticket list
python3 -m fault_desk ticket show <ticket-id>
make test
```

Edit `fault-desk.json` → `servicenow_inc_url_template` with your instance URL and `{sys_id}` placeholder.

## Design decisions
- **INC alone does not build a URL** — ServiceNow deep links need `sys_id`; hint printed on `show` instead of guessing.
- **List is TSV** — easy to grep and script; a table UI comes later.