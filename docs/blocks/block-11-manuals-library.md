# Block 11: Manual library — sort, tags, reader

## Library (`/manuals`)
- **Sort** by product, title, date imported, or page count (asc/desc).
- **Filter** by product, title substring, uncategorised-only, plus full-text search.
- **Change tag** per row: pick a product or type a new tag (saved to config + manual).

## Reader
- Paragraph layout (not a raw `<pre>` dump).
- **Search in this manual** highlights matches on the page and lists hit pages.

## CLI
```bash
python3 -m fault_desk manual set-product <manual_id> --product xt_via
```

## Test
`make test`