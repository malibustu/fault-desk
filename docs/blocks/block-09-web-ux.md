# Block 9: Web UX — manuals + ticket chat

## Manuals
- **Admin → Import:** PDF + product; **title from file name or PDF metadata** (no nickname field).
- **Admin → Product list:** add new product tags (saved in `fault-desk.json` `product_tags`).
- **Manuals tab:** grouped by product, search with optional product filter, **read** opens page viewer with prev/next.

## Tickets
- **Conversation** section lists every saved ask oldest-first (ongoing chat history).
- New asks append to history (`#chat` anchor after submit).

## Test
```bash
make test
```