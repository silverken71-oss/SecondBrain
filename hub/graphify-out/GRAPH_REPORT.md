# Graph Report - hub  (2026-12-01)

## Corpus Check
- 56 files · ~43,960 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: .woff2 2, .example 1, (none) 1)

## Summary
- 1063 nodes · 2319 edges · 59 communities (37 shown, 22 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 186 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `b2ff17a0`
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
- logging
- bills.py
- test_ntfy_sends_token
- PaperlessStore
- smoke.mjs
- scheduler.py
- imap_mail.py
- SecondBrain Hub (backend)
- FakeImap
- test_step2.py
- RecImap
- sw.js
- context.py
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
- weather.py
- AppContext
- config.py
- build_dashboard
- tableetpanier.py
- refresh_all
- CalDavCalendarStore
- conftest.py
- FakeSmtp
- OpenMeteoWeather
- decision
- test_caldav_add_event
- app
- Broken

## God Nodes (most connected - your core abstractions)
1. `AppContext` - 90 edges
2. `create_app()` - 89 edges
3. `ctx()` - 48 edges
4. `Database` - 28 edges
5. `h()` - 22 edges
6. `ImapMailBox` - 19 edges
7. `build_context()` - 18 edges
8. `build_dashboard()` - 18 edges
9. `load_settings()` - 15 edges
10. `classify_rules()` - 15 edges

## Surprising Connections (you probably didn't know these)
- `AppContext` --uses--> `Settings`  [INFERRED]
  hub/app/context.py → hub/app/config.py
- `create_app()` --uses--> `Settings`  [INFERRED]
  hub/app/main.py → hub/app/config.py
- `add_bill()` --uses--> `AppContext`  [INFERRED]
  hub/app/bills.py → hub/app/context.py
- `delete_bill()` --uses--> `AppContext`  [INFERRED]
  hub/app/bills.py → hub/app/context.py
- `get_bill()` --uses--> `AppContext`  [INFERRED]
  hub/app/bills.py → hub/app/context.py

## Import Cycles
- None detected.

## Communities (59 total, 22 thin omitted)

### Community 0 - "create_app"
Cohesion: 0.06
Nodes (34): delete_chore(), delete_message(), get_pattern(), stats(), create_app(), accept_decision(), add_shopping(), chore_done() (+26 more)

### Community 2 - "main.js"
Cohesion: 0.06
Nodes (75): DAYS, factures(), field(), isAdult(), KIND, left(), pro(), REC (+67 more)

### Community 3 - "ConnectorError"
Cohesion: 0.33
Nodes (4): CalDavTaskStore, test_caldav_missing_list_and_network_error(), test_caldav_task_store_roundtrip(), test_caldav_who_roundtrip()

### Community 4 - "build_context"
Cohesion: 0.07
Nodes (9): demo_mailboxes(), mk(), DemoCalendar, DemoDocuments, DemoMailBox, DemoNotifier, DemoTaskStore, _dt() (+1 more)

### Community 5 - "test_router.py"
Cohesion: 0.10
Nodes (12): AnthropicLLM, OllamaLLM, AIRouter, Fake, test_anthropic_request_shape(), handler(), test_classify(), test_llm_failure_falls_back_to_none() (+4 more)

### Community 7 - "test_mails.py"
Cohesion: 0.10
Nodes (14): by_cat(), conflicts(), test_accept_facture_rdv_repondre_papier(), test_accept_invalid_edits_and_owner_check(), test_accept_pub_info_and_ignore(), test_accept_tache(), test_conflict_disappears_with_off_exception(), test_demo_pattern_and_conflicts() (+6 more)

### Community 8 - "parser.py"
Cohesion: 0.07
Nodes (36): classify_sensitivity(), _strip_accents(), _cap(), _clean_title(), _due_iso(), extract_when(), fr_date(), normalize() (+28 more)

### Community 9 - "TaskStore"
Cohesion: 0.09
Nodes (7): CalendarStore, DocumentStore, MailBox, Notifier, TaskStore, Unconfigured, _fail()

### Community 10 - "family.py"
Cohesion: 0.14
Nodes (15): _clean(), event_who(), extract_assignee(), find_member(), _member(), norm(), _paren_in(), parse_family() (+7 more)

### Community 11 - "mailflow.py"
Cohesion: 0.06
Nodes (46): accept(), AIOut, Bill, _box(), bump(), classify(), classify_rules(), _date_or_none() (+38 more)

### Community 12 - "mock_server.py"
Cohesion: 0.13
Nodes (6): dashboard(), events(), H, stocks_low(), sync(), today()

### Community 13 - "main.py"
Cohesion: 0.06
Nodes (28): authenticate(), Principal, require(), dep(), AcceptIn, BillIn, CareDay, ChoreIn (+20 more)

### Community 14 - "logging"
Cohesion: 0.18
Nodes (3): _ascii_headers(), LogNotifier, NtfyNotifier

### Community 15 - "bills.py"
Cohesion: 0.15
Nodes (12): add_bill(), add_months(), delete_bill(), get_bill(), mark_paid(), next_due(), _view(), seed_demo_mail() (+4 more)

### Community 18 - "smoke.mjs"
Cohesion: 0.18
Nodes (4): { chromium }, errors, here, require

### Community 19 - "scheduler.py"
Cohesion: 0.14
Nodes (15): calendar(), sync(), today(), _digest_body(), mail_loop(), run_checks(), run_daily(), scheduler_loop() (+7 more)

### Community 20 - "imap_mail.py"
Cohesion: 0.06
Nodes (16): _collapse(), _default_smtp_host(), detect_kind(), imap_utf7(), ImapMailBox, needs_reply_heuristic(), _text_of(), xoauth2_string() (+8 more)

### Community 21 - "SecondBrain Hub (backend)"
Cohesion: 0.25
Nodes (7): Configuration, Docker, Garanties, Lancer en démo (aucun compte requis), SecondBrain Hub (backend), Structure, Tests

### Community 23 - "test_step2.py"
Cohesion: 0.15
Nodes (10): api(), payload(), test_ecran_can_mark_low(), test_menu_titles_auth_and_cache(), test_rain_outside_day_hours_ignored(), test_weather_advice_rules(), test_weather_cache_30_min(), test_weather_shape_and_params() (+2 more)

### Community 26 - "context.py"
Cohesion: 0.22
Nodes (6): Settings, DemoMenu, DemoWeather, build_context(), build_router(), seed_demo_stocks()

### Community 27 - "kids.py"
Cohesion: 0.13
Nodes (29): adults(), children(), add_chore(), add_message(), build_load(), check_day(), check_time(), child_name() (+21 more)

### Community 32 - "caldav_store.py"
Cohesion: 0.19
Nodes (7): build_vtodo(), _categories(), make_client(), _norm_dt(), _py(), _todo_to_dict(), test_vtodo_has_due_and_alarm()

### Community 34 - "services.py"
Cohesion: 0.20
Nodes (10): ParsedCommand, commands(), draft(), trip_checklist(), _assign(), _execute(), make_draft(), _parse_with_ai_fallback() (+2 more)

### Community 38 - "test_kids.py"
Cohesion: 0.12
Nodes (6): Clock, clock(), kc(), _lea(), test_message_author_color(), test_routine_toggle_star_once_and_reset()

### Community 39 - "test_connectors.py"
Cohesion: 0.14
Nodes (13): ConnectorError, mailbox(), paperless(), test_imap_connection_error(), test_imap_list_actionable_heuristic(), test_imap_save_draft_is_append_with_draft_flag_and_threading(), test_ntfy_post(), test_paperless_documents() (+5 more)

### Community 40 - "AppContext"
Cohesion: 0.13
Nodes (15): delete_pro_exception(), get_conflicts(), get_pro_exceptions(), get_pro_pattern(), post_pro_exception(), put_pro_pattern(), conflicts(), default_times() (+7 more)

### Community 42 - "IcsCalendarStore"
Cohesion: 0.13
Nodes (6): _as_dt(), CompositeCalendar, _fetch(), IcsCalendarStore, test_ics_events_and_recurrence(), test_ics_failure_and_composite()

### Community 45 - "weather.py"
Cohesion: 0.22
Nodes (6): advice(), build_forecast(), day_block(), describe(), _num(), test_wmo_labels()

### Community 46 - "AppContext"
Cohesion: 0.34
Nodes (10): AppContext, add_stock(), delete_stock(), _get(), list_stocks(), low_stocks(), _maybe_add(), open_shopping_titles() (+2 more)

### Community 47 - "config.py"
Cohesion: 0.21
Nodes (8): load_settings(), _num(), parse_users(), _truthy(), test_demo_default_token(), test_no_default_token_outside_demo(), test_config_parsing(), test_config_defaults()

### Community 48 - "build_dashboard"
Cohesion: 0.18
Nodes (7): list_bills(), pending_count(), dashboard(), get_bills(), build_dashboard(), _due_date(), maintenance_due()

### Community 49 - "tableetpanier.py"
Cohesion: 0.24
Nodes (4): dashboard_menu(), _day_meals(), TablePanierMenu, _title()

### Community 50 - "refresh_all"
Cohesion: 0.36
Nodes (11): refresh_all(), refresh_decisions(), assert_no_forbidden(), box(), plug(), raw_mail(), test_fetch_uses_peek_and_readonly(), test_gmail_labels_no_forbidden_commands() (+3 more)

### Community 51 - "CalDavCalendarStore"
Cohesion: 0.20
Nodes (3): CalDavCalendarStore, FakeClient, test_caldav_events()

### Community 52 - "conftest.py"
Cohesion: 0.44
Nodes (7): admin(), adulte(), app(), auth(), client(), enfant(), make_settings()

### Community 55 - "decision"
Cohesion: 0.40
Nodes (4): decision(), test_send_gmail_no_sent_copy_and_ssl_port(), test_send_real_smtp_starttls_and_sent_copy(), test_send_smtp_failure_is_502_and_not_marked()

### Community 57 - "app"
Cohesion: 0.50
Nodes (3): app(), client(), imap()

## Knowledge Gaps
- **1 isolated node(s):** `secondbrain-hub`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 354 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **22 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `create_app()` connect `create_app` to `test_api.py`, `services.py`, `test_kids.py`, `test_mails.py`, `AppContext`, `family.py`, `main.py`, `AppContext`, `bills.py`, `config.py`, `build_dashboard`, `refresh_all`, `scheduler.py`, `conftest.py`, `test_step2.py`, `app`, `context.py`, `kids.py`?**
  _High betweenness centrality (0.122) - this node is a cross-community bridge._
- **Are the 80 inferred relationships involving `AppContext` (e.g. with `add_bill()` and `delete_bill()`) actually correct?**
  _`AppContext` has 80 INFERRED edges - model-reasoned connections that need verification._
- **What connects `secondbrain-hub` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `create_app` be split into smaller, more focused modules?**
  _Cohesion score 0.057329462989840346 - nodes in this community are weakly interconnected._
- **Why does `AppContext` connect `AppContext` to `create_app`, `services.py`, `Database`, `AppContext`, `mailflow.py`, `main.py`, `bills.py`, `build_dashboard`, `refresh_all`, `scheduler.py`, `context.py`, `kids.py`?**
  _High betweenness centrality (0.083) - this node is a cross-community bridge._
- **Are the 3 inferred relationships involving `create_app()` (e.g. with `Settings` and `AppContext`) actually correct?**
  _`create_app()` has 3 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_api.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08695652173913043 - nodes in this community are weakly interconnected._