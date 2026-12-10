# Plan and status

| Block | Goal | Status | Commit |
|-------|------|--------|--------|
| 0 | Scaffold, doctor, ticket + archive stub | done | |
| 1 | Ticket CLI polish, list/show | done | |
| 2 | PDF manual ingest + search | done | |
| 3 | Ticket-scoped RAG + hypothesis schema | done | |
| 4 | Vendor read-only view | done | |
| 5 | ServiceNow copy summary (paste, no API) | done | |
| 6 | EVS log parser plugins | done (review) | |
| 7 | Local desk ticket reference + pilot UAT | done | |
| 8 | Local web UI (support + admin) | done | |
| 9 | Web UX: manuals by product, reader, chat history | done | |
| 10 | Bulk manual import (folder + multi-file) | done (review) | |
| 11 | Manual sort/filter/tags + readable reader | done | |
| 12 | Tag accordion, reader headings, library ask (Ollama) | done | |
| 13 | Sidebar, manual tree, drag tags, scroll reader, dashboard UI | done (review) | |
| — | ServiceNow REST API (post work note, read INC) | **deferred** | **After block 7**; needs **external integration request** approved by corporate ServiceNow team (credentials, scopes, instance policy). Until then: INC/sys_id on ticket + paste work notes only. |