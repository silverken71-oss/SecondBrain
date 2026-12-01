# Graph Report - hub  (2026-12-01)

## Corpus Check
- 39 files · ~17,473 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: .example 1, (none) 1, .webmanifest 1)

## Summary
- 577 nodes · 1222 edges · 32 communities (19 shown, 13 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 72 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `2cc2d341`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- services.py
- test_api.py
- api.js
- ConnectorError
- build_context
- test_router.py
- Database
- create_app
- test_parser.py
- TaskStore
- caldav_store.py
- ics.py
- mock_server.py
- main.py
- context.py
- test_connectors.py
- NtfyNotifier
- PaperlessStore
- smoke.mjs
- auth.py
- imap_mail.py
- SecondBrain Hub (backend)
- FakeImap
- Unconfigured
- Principal
- sw.js
- trip_checklist
- __getattr__
- secondbrain-hub

## God Nodes (most connected - your core abstractions)
1. `ConnectorError` - 47 edges
2. `create_app()` - 44 edges
3. `build_context()` - 27 edges
4. `Database` - 26 edges
5. `to_iso()` - 25 edges
6. `AppContext` - 22 edges
7. `ImapMailBox` - 18 edges
8. `parse_command()` - 16 edges
9. `PaperlessStore` - 15 edges
10. `p()` - 15 edges

## Surprising Connections (you probably didn't know these)
- `AppContext` --uses--> `AIRouter`  [INFERRED]
  hub/app/context.py → hub/app/ai/router.py
- `create_app()` --uses--> `Principal`  [INFERRED]
  hub/app/main.py → hub/app/auth.py
- `test_default_now_works()` --calls--> `parse_command()`  [EXTRACTED]
  hub/tests/test_parser.py → hub/app/commands/parser.py
- `AppContext` --uses--> `Settings`  [INFERRED]
  hub/app/context.py → hub/app/config.py
- `build_context()` --uses--> `Settings`  [INFERRED]
  hub/app/context.py → hub/app/config.py

## Import Cycles
- None detected.

## Communities (32 total, 13 thin omitted)

### Community 0 - "services.py"
Cohesion: 0.08
Nodes (35): classify_sensitivity(), _cap(), _clean_title(), _due_iso(), extract_when(), fr_date(), _num(), parse_command() (+27 more)

### Community 1 - "test_api.py"
Cohesion: 0.05
Nodes (19): load_settings(), parse_users(), Settings, _truthy(), admin(), adulte(), app(), auth() (+11 more)

### Community 2 - "api.js"
Cohesion: 0.08
Nodes (49): AuthError, emit(), fromSnap(), get(), getToken(), pendingCount(), post(), raw() (+41 more)

### Community 3 - "ConnectorError"
Cohesion: 0.07
Nodes (16): ConnectorError, CalDavTaskStore, ImapMailBox, _text_of(), xoauth2_string(), test_connector_failure_gives_warnings(), __getattr__(), fail() (+8 more)

### Community 4 - "build_context"
Cohesion: 0.07
Nodes (14): demo_mailboxes(), mk(), DemoCalendar, DemoDocuments, DemoMailBox, DemoNotifier, DemoTaskStore, _dt() (+6 more)

### Community 5 - "test_router.py"
Cohesion: 0.10
Nodes (13): AnthropicLLM, OllamaLLM, AIRouter, build_router(), Fake, test_anthropic_request_shape(), handler(), test_classify() (+5 more)

### Community 7 - "create_app"
Cohesion: 0.08
Nodes (7): create_app(), add_shopping(), commands(), draft(), get_shopping(), sync(), today()

### Community 8 - "test_parser.py"
Cohesion: 0.18
Nodes (17): normalize(), p(), test_courses(), test_default_now_works(), test_invalid_date_ignored(), test_normalize_keeps_length(), test_note_normal(), test_note_sensitive_code() (+9 more)

### Community 9 - "TaskStore"
Cohesion: 0.10
Nodes (5): CalendarStore, DocumentStore, MailBox, Notifier, TaskStore

### Community 10 - "caldav_store.py"
Cohesion: 0.15
Nodes (7): build_vtodo(), CalDavCalendarStore, make_client(), _norm_dt(), _py(), _todo_to_dict(), test_vtodo_has_due_and_alarm()

### Community 11 - "ics.py"
Cohesion: 0.19
Nodes (6): _as_dt(), CompositeCalendar, _fetch(), IcsCalendarStore, test_ics_events_and_recurrence(), test_ics_failure_and_composite()

### Community 12 - "mock_server.py"
Cohesion: 0.16
Nodes (4): events(), H, sync(), today()

### Community 13 - "main.py"
Cohesion: 0.17
Nodes (7): CommandIn, DraftIn, HouseItemIn, MaintenanceIn, ShoppingIn, TaskIn, TripIn

### Community 15 - "test_connectors.py"
Cohesion: 0.24
Nodes (10): needs_reply_heuristic(), mailbox(), paperless(), test_imap_list_actionable_heuristic(), test_imap_save_draft_is_append_with_draft_flag_and_threading(), test_needs_reply_flag_and_noreply(), test_ntfy_post(), test_paperless_documents() (+2 more)

### Community 16 - "NtfyNotifier"
Cohesion: 0.20
Nodes (3): _ascii_headers(), LogNotifier, NtfyNotifier

### Community 18 - "smoke.mjs"
Cohesion: 0.18
Nodes (4): { chromium }, errors, here, require

### Community 19 - "auth.py"
Cohesion: 0.24
Nodes (3): authenticate(), require(), dep()

### Community 21 - "SecondBrain Hub (backend)"
Cohesion: 0.25
Nodes (7): Configuration, Docker, Garanties, Lancer en démo (aucun compte requis), SecondBrain Hub (backend), Structure, Tests

### Community 24 - "Principal"
Cohesion: 0.50
Nodes (3): Principal, add_task(), done_task()

## Knowledge Gaps
- **1 isolated node(s):** `secondbrain-hub`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 209 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **13 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `ConnectorError` connect `ConnectorError` to `services.py`, `test_api.py`, `build_context`, `create_app`, `caldav_store.py`, `ics.py`, `main.py`, `context.py`, `test_connectors.py`, `PaperlessStore`, `imap_mail.py`, `Unconfigured`?**
  _High betweenness centrality (0.123) - this node is a cross-community bridge._
- **Are the 15 inferred relationships involving `ConnectorError` (e.g. with `CalDavCalendarStore` and `CalDavTaskStore`) actually correct?**
  _`ConnectorError` has 15 INFERRED edges - model-reasoned connections that need verification._
- **What connects `secondbrain-hub` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `services.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07597895967270601 - nodes in this community are weakly interconnected._
- **Why does `create_app()` connect `create_app` to `services.py`, `test_api.py`, `ConnectorError`, `build_context`, `main.py`, `auth.py`, `Principal`, `trip_checklist`, `__getattr__`?**
  _High betweenness centrality (0.088) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `create_app()` (e.g. with `Principal` and `Settings`) actually correct?**
  _`create_app()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05387205387205387 - nodes in this community are weakly interconnected._