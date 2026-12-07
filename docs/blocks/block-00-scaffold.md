# Block 0: scaffold

## Goal
Runnable greenfield package: config, data dirs, environment doctor, ticket + archive stubs with SQLite (Postgres-ready later).

## What was built
- `fault_desk/` Python package with `init`, `doctor`, `ticket create|attach`
- SQLite metadata; files under `data/archives/{id}/`
- Doctor: Python version, RAM → LLM tier hint, disk, SQLite, optional Ollama (warn if down)
- Tests with synthetic log lines only

## How to run / test
```bash
cd fault_desk
make setup && python3 -m fault_desk init && make doctor && make test
```

## Design decisions
- **SQLite first** so Mac pilot needs no Docker; `postgres_dsn` reserved for VM.
- **Doctor warns** on missing Ollama — Block 0 does not require a model.
- **Same `data_root`** on Mac and server to keep migration a copy + doctor smoke-test.