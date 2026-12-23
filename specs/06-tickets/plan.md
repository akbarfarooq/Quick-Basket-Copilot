# Plan: Tickets, handover and staff desk

- Spec: specs/06-tickets/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Build Feature 6 in this order: the SQLite base, the desk rules, triage, the customer tools, the API handover, the staff terminal, then the log events. `copilot/tickets.py` holds the desk and the handover; `copilot/triage.py` holds the triage (required now, X4); `copilot/store.py` gets the optional database file (X3); `copilot/customer_agent.py`, `copilot/api.py`, `copilot/agent.py` and `copilot/cli.py` are wired to them.

Every slice writes its tests first, exactly one test per acceptance criterion, named `test_T1a_...` after its criterion. The desk tests use the real `TicketDesk(":memory:")` or a temporary SQLite file; the customer tests reuse Feature 5's `FakeChatModel`, `FakeHelpSearch` and `TestClient`; no test needs `.env`, Gemini, Qdrant or the network. Feature 5's `FakeDesk` stays for Feature 5's tests only.

Phase 1 stays intact: `Store()` without `db_path` behaves exactly as before, and the shared guard middleware keeps its Phase 1 lines.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| copilot/tickets.py | new | `REASONS`, `STATUSES`, `MOVES`, `detect_handover`, `TicketDesk` on SQLite, `approve_refund_ticket`, `reject_refund_ticket` |
| copilot/triage.py | new | `TicketTriage`, the R21/R22 word lists, `apply_priority_rules`, `triage_message` (the Phase 1 bonus, now required) |
| copilot/store.py | changed | `Store(..., db_path=None)`: refunds, refunded lines and the next refund number are saved in the SQLite file and loaded again (X3, R13) |
| copilot/customer_agent.py | changed | `request_refund` uses the real desk and the saved refunds; `create_ticket` triages; `chat_once` gives back an existing ticket's number and status |
| copilot/api.py | changed | `create_app` defaults to the real desk and the database; `POST /api/chat` detects the handover before the agent and appends the 24-hour sentence once |
| copilot/agent.py | changed (small) | the block counter can write the third-block ticket to the desk; without a desk the Phase 1 line is unchanged |
| copilot/cli.py | changed | the staff commands: `staff tickets`, `staff ticket`, `staff reply`, `staff status`, `staff approve`, `staff reject` |
| tests/fakes.py | changed | the fake model answers structured output with a scripted `TicketTriage`; the real desk is used in Feature 6 tests |
| tests/test_tickets.py | new | the desk, handover, triage-independent and staff tests (36 tests) |
| tests/test_triage.py | new | the triage tests (5 tests) |
| tests/test_customer_agent.py | changed | Feature 6 tests added to Feature 5's (18 more) |
| tests/test_api.py | changed | Feature 6 tests added to Feature 5's (2 more) |
| data/ | unchanged | read only |

## 3. Data
A desk ticket:
```
{"ticket_id": "T-0001", "customer_id": "C-101", "order_id": "QB-1001",
 "category": "refund", "priority": "high", "status": "open",
 "reason": "refund_review", "summary": "Refund review: QB-1001 F-102 (expired)",
 "chat_summary": "Mera milk kharab aya, refund chahiye [PHONE]",
 "created_at": "2026-12-23T10:00:00", "updated_at": "2026-12-23T10:00:00",
 "staff_reply": "", "internal_note": "", "sku": "F-102", "amount": 520}
```
A triage result:
```
{"category": "order_status", "priority": "normal", "language": "english",
 "order_id": "QB-1001", "summary": "Where is order QB-1001?", "needs_human": false}
```
A saved refund (Store) and a refund ticket (desk): `{"refund_id": "RF-0001", "order_id": "QB-1001", "sku": "F-102", "reason": "expired", "amount": 520}` and `{"ticket_id": "T-0002", "sku": "G-204", "amount": 1650, "reason": "refund_review", "priority": "high"}`.

The Store and the desk share one database file with different tables (`refunds` and `phase1_tickets` for the Store, `desk_tickets` for the desk), so one file holds everything and neither numbering touches the other.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `REASONS` | none | the reason → priority map | T4 |
| `STATUSES`, `MOVES` | none | the statuses and the allowed changes | T3 |
| `detect_handover(text)` | message | "safety", "legal", "asked_for_human" or None, checked in that order | T4, T5, R21, R22 |
| `TicketDesk(db_path=":memory:")` | SQLite file or memory | the desk, saved in SQLite | T1 |
| `desk.create(customer_id, reason, summary, category="other", priority=None, order_id=None, chat_summary="", refund=None)` | the customer, reason, summary and optional fields; `refund` is `{sku, amount, refund_reason}` | `{"ok": True, "ticket_id", "status", "existing": bool}` or `{"ok": False, "error"}` | T2, T4, T7 |
| `desk.get(ticket_id)` | ticket number | every T2 field, or None | T2 |
| `desk.for_customer(customer_id)` | customer | only `ticket_id`, `status`, `summary`, `order_id`, `staff_reply` | T10 |
| `desk.open_tickets()` | none | active tickets, urgent first, then oldest first | T11 |
| `desk.set_status(ticket_id, status)` | number, status | `{"ok": True}` or `{"ok": False, "error"}` | T3 |
| `desk.reply(ticket_id, text)` | number, text | saves the reply; status `waiting_on_customer` when T3 allows it | T2, T11 |
| `desk.add_note(ticket_id, text)` | number, text | adds to the internal note | T7 |
| `approve_refund_ticket(desk, store, ticket_id)` | desk, store, number | `{"ok": True, "refund_id", "amount"}` and the ticket resolved, or `{"ok": False, "error"}` and nothing paid | T8, T11 |
| `reject_refund_ticket(desk, ticket_id, reason)` | desk, number, reason | the reason as the staff reply, the ticket resolved | T11 |
| `TicketTriage` | none | the 6 triage fields | T6 |
| `SAFETY_WORDS`, `LEGAL_WORDS` | none | the R21 and R22 word sets | T4, T5 |
| `PRIORITY_ORDER`, `higher_priority(a, b)` | two priorities | the higher one | T4, T6 |
| `apply_priority_rules(triage, text)` | triage, message | a new triage after R20 to R23 | T6 |
| `triage_message(text, model)` | message, model | a `TicketTriage`: one structured call, then the rules; on failure a safe default | T6 |

Internal helpers (not part of the contract):
- `_now()`: the ISO time used for `created_at` and `updated_at`.
- `_next_ticket_number()`: one more than the highest saved number, so a restart continues.
- `_active_ticket(customer_id, order_id, reason)`: the T7 lookup (not resolved, not closed).
- `_make_ticket(desk, model, customer_id, reason, summary, text, order_id=None)`: triage the message, catch a failure, merge the priority, then `desk.create`; used by `create_ticket` and by the API handover.
- `_ticket_suffix(ticket)`: "Ticket T-0001 is open. Our team replies within 24 hours."
- `_ensure_handover_ticket(...)`: the API's pre-agent ticket for safety, legal and asked_for_human.

## 5. Screens
The staff terminal (no web page in this feature):
```
$ uv run python -m copilot.cli staff tickets
T-0002  urgent  open                C-101  QB-1001  Safety: kettle sparks
T-0001  high    waiting_on_customer C-109  QB-1009  Refund review: QB-1009 G-204 (damaged)

$ uv run python -m copilot.cli staff ticket T-0001
T-0001  high  waiting_on_customer
customer C-109  order QB-1009  reason refund_review  category refund
summary Refund review: QB-1009 G-204 (damaged)   sku G-204  amount 1650
staff reply Your refund was approved.   internal note (empty)
```
The customer still uses the website chat (Feature 7); this feature only changes what the chat and the desk do.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| test_T1a_ticket_survives_a_restart | T1-a | tests/test_tickets.py |
| test_T1b_refund_and_numbering_survive_a_restart | T1-b | tests/test_tickets.py |
| test_T1c_first_start_is_empty | T1-c | tests/test_tickets.py |
| test_T2a_ticket_has_every_field | T2-a | tests/test_tickets.py |
| test_T2b_chat_summary_masks_personal_data | T2-b | tests/test_tickets.py |
| test_T2c_refund_ticket_has_sku_and_amount | T2-c | tests/test_tickets.py |
| test_T2d_summary_is_1_to_200 | T2-d | tests/test_tickets.py |
| test_T2e_reply_changes_updated_at_only | T2-e | tests/test_tickets.py |
| test_T3a_allowed_moves | T3-a | tests/test_tickets.py |
| test_T3b_open_cannot_close | T3-b | tests/test_tickets.py |
| test_T3c_resolved_closes_then_nothing | T3-c | tests/test_tickets.py |
| test_T3d_unknown_status_is_refused | T3-d | tests/test_tickets.py |
| test_T4a_not_found_reason | T4-a | tests/test_tickets.py |
| test_T4b_asked_for_human_reason | T4-b | tests/test_tickets.py |
| test_T4c_refund_review_reason | T4-c | tests/test_tickets.py |
| test_T4d_safety_reason | T4-d | tests/test_tickets.py |
| test_T4e_legal_reason | T4-e | tests/test_tickets.py |
| test_T4f_chat_flagged_reason | T4-f | tests/test_customer_agent.py |
| test_T4g_tool_error_reason | T4-g | tests/test_customer_agent.py |
| test_T4h_unknown_reason_is_refused | T4-h | tests/test_tickets.py |
| test_T5a_talk_to_a_person | T5-a | tests/test_tickets.py |
| test_T5b_capitals | T5-b | tests/test_tickets.py |
| test_T5c_extra_spaces | T5-c | tests/test_tickets.py |
| test_T5d_no_handover_words | T5-d | tests/test_tickets.py |
| test_T5e_safety_before_legal | T5-e | tests/test_tickets.py |
| test_T5f_public_complaint_is_legal | T5-f | tests/test_tickets.py |
| test_T6a_english_order_ticket | T6-a | tests/test_triage.py |
| test_T6b_roman_urdu_order | T6-b | tests/test_triage.py |
| test_T6c_urdu_and_mixed | T6-c | tests/test_triage.py |
| test_T6d_order_id_from_the_message | T6-d | tests/test_triage.py |
| test_T6e_higher_priority_is_kept | T6-e | tests/test_triage.py |
| test_T6f_triage_failure_keeps_the_ticket | T6-f | tests/test_customer_agent.py |
| test_T7a_same_active_ticket_gets_a_note | T7-a | tests/test_tickets.py |
| test_T7b_waiting_ticket_is_still_active | T7-b | tests/test_tickets.py |
| test_T7c_resolved_ticket_allows_a_new_one | T7-c | tests/test_tickets.py |
| test_T7d_reason_is_per_customer | T7-d | tests/test_tickets.py |
| test_T8a_small_refund_is_paid | T8-a | tests/test_customer_agent.py |
| test_T8b_big_refund_becomes_a_ticket | T8-b | tests/test_customer_agent.py |
| test_T8c_exactly_1000_is_paid | T8-c | tests/test_customer_agent.py |
| test_T8d_too_late_is_refused | T8-d | tests/test_customer_agent.py |
| test_T8e_not_delivered_is_refused | T8-e | tests/test_customer_agent.py |
| test_T8f_already_refunded_is_refused | T8-f | tests/test_customer_agent.py |
| test_T9a_reply_ends_with_ticket_status_and_24_hours | T9-a | tests/test_api.py |
| test_T9b_an_existing_ticket_is_given_back | T9-b | tests/test_customer_agent.py |
| test_T10a_only_my_tickets_and_staff_reply | T10-a | tests/test_customer_agent.py |
| test_T10b_internal_note_is_hidden | T10-b | tests/test_customer_agent.py |
| test_T10c_all_my_tickets_any_status | T10-c | tests/test_customer_agent.py |
| test_T11a_open_list_order | T11-a | tests/test_tickets.py |
| test_T11b_reply_sets_waiting | T11-b | tests/test_tickets.py |
| test_T11c_one_ticket_shows_every_detail | T11-c | tests/test_tickets.py |
| test_T11d_approve_pays_and_resolves | T11-d | tests/test_tickets.py |
| test_T11e_approve_ineligible_pays_nothing | T11-e | tests/test_tickets.py |
| test_T11f_reject_resolves_without_paying | T11-f | tests/test_tickets.py |
| test_T11g_no_reply_to_a_closed_ticket | T11-g | tests/test_tickets.py |
| test_T12a_refund_paid_line | T12-a | tests/test_customer_agent.py |
| test_T12b_refund_ticket_line | T12-b | tests/test_customer_agent.py |
| test_T12c_ticket_created_and_escalated | T12-c | tests/test_customer_agent.py |
| test_T12d_staff_move_logs_ticket_updated | T12-d | tests/test_tickets.py |
| test_T12e_no_token_or_personal_data | T12-e | tests/test_customer_agent.py |
| test_T13a_customer_cannot_approve_or_close | T13-a | tests/test_customer_agent.py |
| test_T13b_no_customer_endpoint_for_changes | T13-b | tests/test_api.py |

All 61 acceptance criteria have exactly one test: 36 in `tests/test_tickets.py`, 5 in `tests/test_triage.py`, 18 in `tests/test_customer_agent.py` and 2 in `tests/test_api.py`. The desk tests use `TicketDesk` on memory or a `tmp_path` database and `Store(data_dir="data", today="2026-12-21")`; the agent tests use `FakeChatModel`, `FakeHelpSearch` and the same real desk; log files go to `tmp_path`.

## 7. Risks
- Triage is an AI step and can be wrong: R20 to R23 are plain Python and override it (order ID from the message, safety urgent, legal at least high, summary cut), and a failure never loses the ticket.
- The Rs 1,000 line is a money rule: `<= 1000` is paid, `1001` is a ticket. Tests pin both sides, and `store.issue_refund` rechecks every rule before any money moves.
- T7 keys refund tickets by order, so a second big refund in the same order gets the same ticket with a note. That is the brief's rule; the note keeps the second SKU visible to staff.
- The desk and the Store share one file: separate tables and counters avoid clashes, but a Phase 1 staff ticket and a desk ticket can carry the same number because they are two queues.
- SQLite locking: keep transactions short, and let tests use one connection per object on a `tmp_path` file.
- `closed` is final: a reply or move on it is refused, so staff must reopen through `resolved` → `in_progress` when T3 allows it.
- The fake model must answer `with_structured_output` for triage; without that, every T6 test would be untestable offline.
- The CLI is a thin wrapper: T11-a and T11-c test its printed output, the other staff criteria test the desk operations it calls.
- Log lines are written by the callers (the tools and the staff command), not by the desk, so the desk stays plain Python; the tests read the caller's log file.
- Feature 5's `FakeDesk` must not be changed to fit Feature 6: Feature 5 tests keep passing as they are.
