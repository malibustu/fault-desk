# Block 4: vendor read-only view

## Goal
Give vendors a **single-ticket** link: metadata, ServiceNow INC (if set), download uploaded evidence — no other tickets, no manual library, no ask.

## Commands
```bash
python3 -m fault_desk ticket share <ticket-id>
python3 -m fault_desk serve
# Browser: http://127.0.0.1:8765/v/<vendor_token>/
```

Bind on LAN only if you intend to (firewall policy is yours):
```bash
python3 -m fault_desk serve --host 0.0.0.0 --port 8765
```

## How to test
```bash
make test
```