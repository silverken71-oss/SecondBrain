# Graph Report - hub  (2026-12-01)

## Corpus Check
- 42 files · ~21,135 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: .woff2 2, .example 1, (none) 1)

## Summary
- 628 nodes · 1312 edges · 38 communities (19 shown, 19 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 75 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `e707b165`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- create_app
- test_api.py
- api.js
- ConnectorError
- demo.py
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
- build_context
- DemoTaskStore
- sw.js
- Settings
- DemoDocuments
- secondbrain-hub
- caldav_url
- LogNotifier
- test_drafts_saved_never_sent
- test_sensitive_draft_not_sent_to_claude
- test_unexpected_exception_also_warns

## God Nodes (most connected - your core abstractions)
1. `ConnectorError` - 47 edges
2. `create_app()` - 47 edges
3. `AppContext` - 23 edges
4. `Database` - 23 edges
5. `build_context()` - 22 edges
6. `CalDavTaskStore` - 16 edges
7. `ImapMailBox` - 16 edges
8. `h()` - 15 edges
9. `p()` - 15 edges
10. `Settings` - 14 edges

## Surprising Connections (you probably didn't know these)
- `create_app()` --uses--> `Principal`  [INFERRED]
  hub/app/main.py → hub/app/auth.py
- `AppContext` --uses--> `Settings`  [INFERRED]
  hub/app/context.py → hub/app/config.py
- `build_context()` --uses--> `Settings`  [INFERRED]
  hub/app/context.py → hub/app/config.py
- `build_router()` --uses--> `Settings`  [INFERRED]
  hub/app/context.py → hub/app/config.py
- `create_app()` --uses--> `Settings`  [INFERRED]
  hub/app/main.py → hub/app/config.py

## Import Cycles
- None detected.

## Communities (38 total, 19 thin omitted)

### Community 0 - "create_app"
Cohesion: 0.05
Nodes (33): ParsedCommand, AppContext, create_app(), add_shopping(), calendar(), commands(), dashboard(), draft() (+25 more)

### Community 2 - "api.js"
Cohesion: 0.13
Nodes (34): dashboard(), postit(), inDays(), midnight(), norm(), whenLabel(), authFail(), INTENTS (+26 more)

### Community 3 - "ConnectorError"
Cohesion: 0.05
Nodes (33): ConnectorError, build_vtodo(), CalDavCalendarStore, CalDavTaskStore, _categories(), _norm_dt(), _py(), _todo_to_dict() (+25 more)

### Community 4 - "demo.py"
Cohesion: 0.15
Nodes (6): demo_mailboxes(), mk(), DemoCalendar, DemoMailBox, _dt(), seed_demo_db()

### Community 5 - "test_router.py"
Cohesion: 0.10
Nodes (12): AnthropicLLM, OllamaLLM, AIRouter, Fake, test_anthropic_request_shape(), handler(), test_classify(), test_llm_failure_falls_back_to_none() (+4 more)

### Community 7 - "api.js"
Cohesion: 0.19
Nodes (20): AuthError, emit(), fromSnap(), get(), getToken(), pendingCount(), post(), raw() (+12 more)

### Community 8 - "parser.py"
Cohesion: 0.09
Nodes (31): classify_sensitivity(), _cap(), _clean_title(), _due_iso(), extract_when(), fr_date(), normalize(), _num() (+23 more)

### Community 9 - "TaskStore"
Cohesion: 0.11
Nodes (5): CalendarStore, DocumentStore, MailBox, Notifier, TaskStore

### Community 10 - "family.py"
Cohesion: 0.16
Nodes (13): _strip_accents(), _clean(), event_who(), extract_assignee(), find_member(), _member(), norm(), _paren_in() (+5 more)

### Community 11 - "config.py"
Cohesion: 0.25
Nodes (6): load_settings(), parse_users(), _truthy(), test_demo_default_token(), test_no_default_token_outside_demo(), test_config_parsing()

### Community 12 - "mock_server.py"
Cohesion: 0.16
Nodes (4): events(), H, sync(), today()

### Community 13 - "main.py"
Cohesion: 0.09
Nodes (13): authenticate(), Principal, require(), dep(), CommandIn, add_task(), DraftIn, __getattr__() (+5 more)

### Community 15 - "conftest.py"
Cohesion: 0.38
Nodes (7): admin(), adulte(), app(), auth(), client(), enfant(), make_settings()

### Community 16 - "NtfyNotifier"
Cohesion: 0.17
Nodes (5): _ascii_headers(), NtfyNotifier, test_ntfy_sends_token(), test_ntfy_post(), handler()

### Community 18 - "smoke.mjs"
Cohesion: 0.18
Nodes (4): { chromium }, errors, here, require

### Community 19 - "timeutil.py"
Cohesion: 0.33
Nodes (3): day_bounds(), now_paris(), parse_iso()

### Community 20 - "imap_mail.py"
Cohesion: 0.12
Nodes (7): _collapse(), ImapMailBox, needs_reply_heuristic(), _text_of(), xoauth2_string(), test_imap_xoauth2(), test_needs_reply_flag_and_noreply()

### Community 21 - "SecondBrain Hub (backend)"
Cohesion: 0.25
Nodes (7): Configuration, Docker, Garanties, Lancer en démo (aucun compte requis), SecondBrain Hub (backend), Structure, Tests

### Community 23 - "build_context"
Cohesion: 0.14
Nodes (6): Unconfigured, _fail(), make_client(), DemoNotifier, build_context(), build_router()

## Knowledge Gaps
- **1 isolated node(s):** `secondbrain-hub`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 230 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `ConnectorError` connect `ConnectorError` to `create_app`, `test_api.py`, `demo.py`, `TaskStore`, `main.py`, `context.py`, `PaperlessStore`, `imap_mail.py`, `build_context`, `DemoTaskStore`?**
  _High betweenness centrality (0.131) - this node is a cross-community bridge._
- **Are the 15 inferred relationships involving `ConnectorError` (e.g. with `CalDavCalendarStore` and `CalDavTaskStore`) actually correct?**
  _`ConnectorError` has 15 INFERRED edges - model-reasoned connections that need verification._
- **What connects `secondbrain-hub` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `create_app` be split into smaller, more focused modules?**
  _Cohesion score 0.0525879917184265 - nodes in this community are weakly interconnected._
- **Why does `create_app()` connect `create_app` to `test_api.py`, `ConnectorError`, `family.py`, `config.py`, `main.py`, `conftest.py`, `build_context`, `Settings`?**
  _High betweenness centrality (0.089) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `create_app()` (e.g. with `Principal` and `Settings`) actually correct?**
  _`create_app()` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07692307692307693 - nodes in this community are weakly interconnected._