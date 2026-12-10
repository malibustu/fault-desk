# Block 10: Bulk manual import

## Goal
Load many PDFs without one-by-one uploads — titles still from file name / PDF metadata.

## Admin UI
**Admin → Import manual** — choose **multiple PDFs**, one product, submit. Flash shows ok/fail counts.

## CLI
```bash
python3 -m fault_desk manual import-dir /path/to/pdfs --product xt_via
python3 -m fault_desk manual import-dir /path/to/tree --product xt_via --recursive
```

## Test
```bash
make test
```