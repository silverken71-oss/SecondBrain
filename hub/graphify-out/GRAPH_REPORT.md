# Graph Report - hub  (2026-12-01)

## Corpus Check
- 52 files · ~39,786 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: .woff2 2, .example 1, (none) 1)

## Summary
- 976 nodes · 2188 edges · 47 communities (28 shown, 19 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 170 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `7729ec8c`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- create_app
- test_api.py
- main.js
- ConnectorError
- build_context
- test_router.py
- Database
- test_mails.py
- parser.py
- TaskStore
- family.py
- mailflow.py
- mock_server.py
- main.py
- context.py
- bills.py
- NtfyNotifier
- PaperlessStore
- smoke.mjs
- scheduler.py
- imap_mail.py
- SecondBrain Hub (backend)
- FakeImap
- ConnectorError
- RecImap
- sw.js
- add_message
- kids.py
- secondbrain-hub
- caldav_store.py
- caldav_url
- services.py
- test_drafts_saved_never_sent
- test_sensitive_draft_not_sent_to_claude
- test_unexpected_exception_also_warns
- test_kids.py
- test_connectors.py
- AppContext
- test_connector_failure_gives_warnings
- IcsCalendarStore
- test_no_smtp_in_sources
- FakeCal
- make_draft

## God Nodes (most connected - your core abstractions)
1. `create_app()` - 84 edges
2. `AppContext` - 80 edges
3. `ctx()` - 44 edges
4. `Database` - 28 edges
5. `ImapMailBox` - 27 edges
6. `build_context()` - 27 edges
7. `h()` - 22 edges
8. `PaperlessStore` - 18 edges
9. `build_dashboard()` - 17 edges
10. `load_settings()` - 15 edges

## Surprising Connections (you probably didn't know these)
- `add_bill()` --uses--> `AppContext`  [INFERRED]
  hub/app/bills.py → hub/app/context.py
- `get_bill()` --uses--> `AppContext`  [INFERRED]
  hub/app/bills.py → hub/app/context.py
- `list_bills()` --uses--> `AppContext`  [INFERRED]
  hub/app/bills.py → hub/app/context.py
- `mark_paid()` --uses--> `AppContext`  [INFERRED]
  hub/app/bills.py → hub/app/context.py
- `delete_bill()` --uses--> `AppContext`  [INFERRED]
  hub/app/bills.py → hub/app/context.py

## Import Cycles
- None detected.

## Communities (47 total, 19 thin omitted)

### Community 0 - "create_app"
Cohesion: 0.06
Nodes (34): delete_chore(), delete_message(), get_pattern(), stats(), create_app(), accept_decision(), add_shopping(), calendar() (+26 more)

### Community 2 - "main.js"
Cohesion: 0.07
Nodes (74): DAYS, factures(), field(), isAdult(), KIND, left(), pro(), REC (+66 more)

### Community 3 - "ConnectorError"
Cohesion: 0.31
Nodes (4): CalDavTaskStore, test_caldav_missing_list_and_network_error(), test_caldav_task_store_roundtrip(), test_caldav_who_roundtrip()

### Community 4 - "build_context"
Cohesion: 0.06
Nodes (11): make_client(), demo_mailboxes(), mk(), DemoCalendar, DemoDocuments, DemoMailBox, DemoNotifier, DemoTaskStore (+3 more)

### Community 5 - "test_router.py"
Cohesion: 0.09
Nodes (13): AnthropicLLM, OllamaLLM, AIRouter, build_router(), Fake, test_anthropic_request_shape(), handler(), test_classify() (+5 more)

### Community 7 - "test_mails.py"
Cohesion: 0.05
Nodes (41): refresh_all(), refresh_decisions(), assert_no_forbidden(), box(), by_cat(), conflicts(), decision(), FakeSmtp (+33 more)

### Community 8 - "parser.py"
Cohesion: 0.07
Nodes (36): classify_sensitivity(), _strip_accents(), _cap(), _clean_title(), _due_iso(), extract_when(), fr_date(), normalize() (+28 more)

### Community 9 - "TaskStore"
Cohesion: 0.10
Nodes (5): CalendarStore, DocumentStore, MailBox, Notifier, TaskStore

### Community 10 - "family.py"
Cohesion: 0.15
Nodes (15): _clean(), event_who(), extract_assignee(), find_member(), _member(), norm(), _paren_in(), parse_family() (+7 more)

### Community 11 - "mailflow.py"
Cohesion: 0.08
Nodes (37): strip_quoted(), accept(), AIOut, Bill, _box(), bump(), classify(), classify_rules() (+29 more)

### Community 12 - "mock_server.py"
Cohesion: 0.13
Nodes (5): dashboard(), events(), H, sync(), today()

### Community 13 - "main.py"
Cohesion: 0.07
Nodes (26): authenticate(), Principal, require(), dep(), AcceptIn, BillIn, CareDay, ChoreIn (+18 more)

### Community 15 - "bills.py"
Cohesion: 0.13
Nodes (14): add_bill(), add_months(), delete_bill(), get_bill(), list_bills(), mark_paid(), next_due(), _view() (+6 more)

### Community 16 - "NtfyNotifier"
Cohesion: 0.22
Nodes (3): _ascii_headers(), NtfyNotifier, test_ntfy_sends_token()

### Community 18 - "smoke.mjs"
Cohesion: 0.18
Nodes (4): { chromium }, errors, here, require

### Community 19 - "scheduler.py"
Cohesion: 0.24
Nodes (9): lifespan(), _digest_body(), mail_loop(), run_checks(), run_daily(), scheduler_loop(), seconds_until_next(), send_digest() (+1 more)

### Community 20 - "imap_mail.py"
Cohesion: 0.07
Nodes (15): _collapse(), _default_smtp_host(), detect_kind(), imap_utf7(), ImapMailBox, needs_reply_heuristic(), _text_of(), xoauth2_string() (+7 more)

### Community 21 - "SecondBrain Hub (backend)"
Cohesion: 0.25
Nodes (7): Configuration, Docker, Garanties, Lancer en démo (aucun compte requis), SecondBrain Hub (backend), Structure, Tests

### Community 23 - "ConnectorError"
Cohesion: 0.18
Nodes (4): ConnectorError, Unconfigured, _fail(), test_imap_connection_error()

### Community 26 - "add_message"
Cohesion: 0.40
Nodes (5): add_message(), list_messages(), _msg(), get_messages(), post_message()

### Community 27 - "kids.py"
Cohesion: 0.13
Nodes (28): adults(), children(), add_chore(), build_load(), check_day(), check_time(), child_name(), child_routines() (+20 more)

### Community 32 - "caldav_store.py"
Cohesion: 0.13
Nodes (7): build_vtodo(), CalDavCalendarStore, _categories(), _norm_dt(), _py(), _todo_to_dict(), test_caldav_add_event()

### Community 34 - "services.py"
Cohesion: 0.13
Nodes (17): ParsedCommand, pending_count(), commands(), today(), trip_checklist(), _assign(), build_dashboard(), build_sync() (+9 more)

### Community 38 - "test_kids.py"
Cohesion: 0.07
Nodes (25): load_settings(), _num(), parse_users(), Settings, _truthy(), admin(), adulte(), app() (+17 more)

### Community 39 - "test_connectors.py"
Cohesion: 0.23
Nodes (10): _fetch(), mailbox(), paperless(), test_imap_list_actionable_heuristic(), test_imap_save_draft_is_append_with_draft_flag_and_threading(), test_ntfy_post(), test_paperless_documents(), handler() (+2 more)

### Community 40 - "AppContext"
Cohesion: 0.25
Nodes (10): AppContext, conflicts(), default_times(), delete_exception(), _exc_view(), get_pattern(), list_exceptions(), set_exception() (+2 more)

### Community 42 - "IcsCalendarStore"
Cohesion: 0.21
Nodes (5): _as_dt(), CompositeCalendar, IcsCalendarStore, test_ics_events_and_recurrence(), test_ics_failure_and_composite()

### Community 44 - "FakeCal"
Cohesion: 0.15
Nodes (4): FakeCal, FakeClient, FakeTodo, test_caldav_events()

## Knowledge Gaps
- **1 isolated node(s):** `secondbrain-hub`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 324 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `create_app()` connect `create_app` to `test_api.py`, `services.py`, `build_context`, `test_kids.py`, `test_mails.py`, `AppContext`, `family.py`, `main.py`, `bills.py`, `make_draft`, `scheduler.py`, `add_message`, `kids.py`?**
  _High betweenness centrality (0.107) - this node is a cross-community bridge._
- **Are the 3 inferred relationships involving `create_app()` (e.g. with `Settings` and `AppContext`) actually correct?**
  _`create_app()` has 3 INFERRED edges - model-reasoned connections that need verification._
- **What connects `secondbrain-hub` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `create_app` be split into smaller, more focused modules?**
  _Cohesion score 0.057329462989840346 - nodes in this community are weakly interconnected._
- **Why does `AppContext` connect `AppContext` to `create_app`, `services.py`, `build_context`, `test_kids.py`, `Database`, `test_mails.py`, `mailflow.py`, `main.py`, `context.py`, `bills.py`, `make_draft`, `scheduler.py`, `add_message`, `kids.py`?**
  _High betweenness centrality (0.079) - this node is a cross-community bridge._
- **Are the 71 inferred relationships involving `AppContext` (e.g. with `add_bill()` and `delete_bill()`) actually correct?**
  _`AppContext` has 71 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08695652173913043 - nodes in this community are weakly interconnected._