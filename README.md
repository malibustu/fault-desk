# fault_desk

Local evidence desk for broadcast kit fault finding: manuals, log archives, tickets, cited answers — **no SaaS inference tokens**.

Pilot on a MacBook; migrate to a VM by copying `data/` and `fault-desk.json` (see `docs/blocks/block-00-scaffold.md`).

## Quick start (Mac)

```bash
cd fault_desk
make setup
python3 -m fault_desk init
make doctor
make test
```

Create a ticket and attach a synthetic log:

```bash
python3 -m fault_desk ticket create "Lab triage" --inc INC8001234
python3 -m fault_desk ticket attach <ticket-id> /path/to/sample.log --product xt_via
```

`make run` runs `doctor` (Block 0 default).# fault-desk
