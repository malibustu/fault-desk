# Block 8: Local web UI

## Goal
Browser UI on the Mac/VM for **Engineering Support** (tickets + manuals) and **Admin** (doctor, PDF import, reindex, vendor share).

## Run
```bash
make run
# or
python3 -m fault_desk desk --host 127.0.0.1 --port 8780
```

Open http://127.0.0.1:8780/

Vendor read-only links still use `python3 -m fault_desk serve` on port **8765** by default.

## Admin key
Optional in `fault-desk.json`:
```json
"admin_secret": "your-local-key"
```
When set, `/admin` requires login. When null, admin is open on localhost (pilot only).

## Test
```bash
make test
```