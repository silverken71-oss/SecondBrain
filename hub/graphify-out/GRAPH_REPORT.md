# Graph Report - hub  (2026-12-01)

## Corpus Check
- 44 files · ~25,479 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: .woff2 2, .example 1, (none) 1)

## Summary
- 713 nodes · 1486 edges · 49 communities (28 shown, 21 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 91 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `81852713`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- create_app
- test_api.py
- api.js
- ConnectorError
- DemoMailBox
- test_router.py
- Database
- api.js
- parser.py
- TaskStore
- family.py
- config.py
- mock_server.py
- main.py
- context.py
- conftest.py
- NtfyNotifier
- PaperlessStore
- smoke.mjs
- timeutil.py
- imap_mail.py
- SecondBrain Hub (backend)
- FakeImap
- Unconfigured
- DemoTaskStore
- sw.js
- Settings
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
- demo.py
- IcsCalendarStore
- date
- FakeCal
- childcare
- make_draft
- test_ntfy_sends_token

## God Nodes (most connected - your core abstractions)
1. `create_app()` - 63 edges
2. `AppContext` - 46 edges
3. `ConnectorError` - 43 edges
4. `Database` - 28 edges
5. `ImapMailBox` - 16 edges
6. `h()` - 15 edges
7. `p()` - 15 edges
8. `build_dashboard()` - 14 edges
9. `parse_command()` - 14 edges
10. `build_context()` - 13 edges

## Surprising Connections (you probably didn't know these)
- `AppContext` --uses--> `Database`  [INFERRED]
  hub/app/context.py → hub/app/db.py
- `add_chore()` --uses--> `AppContext`  [INFERRED]
  hub/app/kids.py → hub/app/context.py
- `add_message()` --uses--> `AppContext`  [INFERRED]
  hub/app/kids.py → hub/app/context.py
- `build_load()` --uses--> `AppContext`  [INFERRED]
  hub/app/kids.py → hub/app/context.py
- `child_name()` --uses--> `AppContext`  [INFERRED]
  hub/app/kids.py → hub/app/context.py

## Import Cycles
- None detected.

## Communities (49 total, 21 thin omitted)

### Community 0 - "create_app"
Cohesion: 0.06
Nodes (12): create_app(), add_shopping(), calendar(), dashboard(), delete_exception(), get_messages(), get_routines(), get_shopping() (+4 more)

### Community 2 - "api.js"
Cohesion: 0.13
Nodes (34): dashboard(), postit(), inDays(), midnight(), norm(), whenLabel(), authFail(), INTENTS (+26 more)

### Community 3 - "ConnectorError"
Cohesion: 0.18
Nodes (9): ConnectorError, CalDavTaskStore, test_connector_failure_gives_warnings(), __getattr__(), fail(), FakeClient, test_caldav_missing_list_and_network_error(), test_caldav_task_store_roundtrip() (+1 more)

### Community 4 - "DemoMailBox"
Cohesion: 0.18
Nodes (3): DemoDocuments, DemoMailBox, seed_demo_db()

### Community 5 - "test_router.py"
Cohesion: 0.09
Nodes (14): AnthropicLLM, OllamaLLM, AIRouter, classify_sensitivity(), _strip_accents(), Fake, test_anthropic_request_shape(), handler() (+6 more)

### Community 7 - "api.js"
Cohesion: 0.19
Nodes (20): AuthError, emit(), fromSnap(), get(), getToken(), pendingCount(), post(), raw() (+12 more)

### Community 8 - "parser.py"
Cohesion: 0.10
Nodes (29): _cap(), _clean_title(), _due_iso(), extract_when(), fr_date(), normalize(), _num(), parse_command() (+21 more)

### Community 9 - "TaskStore"
Cohesion: 0.10
Nodes (5): CalendarStore, DocumentStore, MailBox, Notifier, TaskStore

### Community 10 - "family.py"
Cohesion: 0.13
Nodes (15): _clean(), event_who(), extract_assignee(), find_member(), _member(), norm(), _paren_in(), parse_family() (+7 more)

### Community 11 - "config.py"
Cohesion: 0.25
Nodes (6): load_settings(), parse_users(), _truthy(), test_demo_default_token(), test_no_default_token_outside_demo(), test_config_parsing()

### Community 12 - "mock_server.py"
Cohesion: 0.16
Nodes (4): events(), H, sync(), today()

### Community 13 - "main.py"
Cohesion: 0.07
Nodes (21): authenticate(), Principal, require(), dep(), CareDay, ChoreIn, CommandIn, add_task() (+13 more)

### Community 15 - "conftest.py"
Cohesion: 0.44
Nodes (7): admin(), adulte(), app(), auth(), client(), enfant(), make_settings()

### Community 18 - "smoke.mjs"
Cohesion: 0.18
Nodes (4): { chromium }, errors, here, require

### Community 19 - "timeutil.py"
Cohesion: 0.17
Nodes (11): _digest_body(), run_checks(), run_daily(), scheduler_loop(), seconds_until_next(), send_digest(), as_date(), day_bounds() (+3 more)

### Community 20 - "imap_mail.py"
Cohesion: 0.12
Nodes (7): _collapse(), ImapMailBox, needs_reply_heuristic(), _text_of(), xoauth2_string(), test_imap_xoauth2(), test_needs_reply_flag_and_noreply()

### Community 21 - "SecondBrain Hub (backend)"
Cohesion: 0.25
Nodes (7): Configuration, Docker, Garanties, Lancer en démo (aucun compte requis), SecondBrain Hub (backend), Structure, Tests

### Community 26 - "Settings"
Cohesion: 0.36
Nodes (3): Settings, build_context(), build_router()

### Community 27 - "kids.py"
Cohesion: 0.17
Nodes (20): adults(), children(), add_chore(), add_message(), check_day(), check_time(), child_name(), delete_exception() (+12 more)

### Community 32 - "caldav_store.py"
Cohesion: 0.15
Nodes (9): build_vtodo(), CalDavCalendarStore, _categories(), make_client(), _norm_dt(), _py(), _todo_to_dict(), test_caldav_events() (+1 more)

### Community 34 - "services.py"
Cohesion: 0.19
Nodes (11): sync(), today(), trip_checklist(), build_dashboard(), build_sync(), build_today(), Collector, _due_date() (+3 more)

### Community 38 - "test_kids.py"
Cohesion: 0.12
Nodes (6): Clock, clock(), kc(), _lea(), test_message_author_color(), test_routine_toggle_star_once_and_reset()

### Community 39 - "test_connectors.py"
Cohesion: 0.21
Nodes (10): _fetch(), mailbox(), paperless(), test_imap_connection_error(), test_imap_list_actionable_heuristic(), test_imap_save_draft_is_append_with_draft_flag_and_threading(), test_ntfy_post(), test_paperless_documents() (+2 more)

### Community 40 - "AppContext"
Cohesion: 0.20
Nodes (13): ParsedCommand, AppContext, delete_chore(), delete_message(), get_pattern(), commands(), delete_chore(), delete_message() (+5 more)

### Community 41 - "demo.py"
Cohesion: 0.19
Nodes (5): demo_mailboxes(), mk(), DemoCalendar, DemoNotifier, _dt()

### Community 42 - "IcsCalendarStore"
Cohesion: 0.23
Nodes (5): _as_dt(), CompositeCalendar, IcsCalendarStore, test_ics_events_and_recurrence(), test_ics_failure_and_composite()

### Community 43 - "date"
Cohesion: 0.21
Nodes (11): child_routines(), chore_done(), _chore_view(), list_chores(), _next_due(), _stars(), toggle_step(), _week_start() (+3 more)

### Community 45 - "childcare"
Cohesion: 0.40
Nodes (3): build_load(), childcare(), get_childcare()

## Knowledge Gaps
- **1 isolated node(s):** `secondbrain-hub`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 248 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **21 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `create_app()` connect `create_app` to `test_api.py`, `services.py`, `test_kids.py`, `AppContext`, `family.py`, `date`, `config.py`, `main.py`, `childcare`, `make_draft`, `conftest.py`, `Settings`, `kids.py`?**
  _High betweenness centrality (0.113) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `create_app()` (e.g. with `AppContext` and `lifespan()`) actually correct?**
  _`create_app()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `secondbrain-hub` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `create_app` be split into smaller, more focused modules?**
  _Cohesion score 0.06451612903225806 - nodes in this community are weakly interconnected._
- **Why does `ConnectorError` connect `ConnectorError` to `caldav_store.py`, `test_api.py`, `DemoMailBox`, `test_connectors.py`, `demo.py`, `IcsCalendarStore`, `context.py`, `PaperlessStore`, `imap_mail.py`, `Unconfigured`, `DemoTaskStore`?**
  _High betweenness centrality (0.089) - this node is a cross-community bridge._
- **Are the 40 inferred relationships involving `AppContext` (e.g. with `Database` and `add_chore()`) actually correct?**
  _`AppContext` has 40 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07692307692307693 - nodes in this community are weakly interconnected._