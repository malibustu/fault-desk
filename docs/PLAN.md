# Plan and status

| Block | Goal | Status | Commit |
|-------|------|--------|--------|
| 0 | Scaffold, doctor, ticket + archive stub | done | |
| 1 | Ticket CLI polish, list/show | done | |
| 2 | PDF manual ingest + search | done | |
| 3 | Ticket-scoped RAG + hypothesis schema | done | |
| 4 | Vendor read-only view | done | |
| 5 | ServiceNow copy summary (paste, no API) | done | |
| 6 | EVS log parser plugins | todo | |
| 7 | Local desk ticket reference + pilot UAT on real tickets | todo | Short human ref, INC linkage, ask/work-note on production-like evidence |
| — | ServiceNow REST API (post work note, read INC) | **deferred** | **After block 7**; needs **external integration request** approved by corporate ServiceNow team (credentials, scopes, instance policy). Until then: INC/sys_id on ticket + paste work notes only. |