# Tasks: Tickets, handover and staff desk

- Plan: specs/06-tickets/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (T1): Write tests T1-a, T1-b, T1-c (a ticket, a refund and the numbering survive a restart; a new file starts empty) | Files: tests/test_tickets.py | Done when: the 3 tests run and fail.
- [x] 2 (T1): Add `db_path` to Store: save and reload refunds, refunded lines and the next refund number | Files: copilot/store.py | Done when: the saved refund and its number are reloaded (the first half of T1-b) and every Phase 1 store test still passes.
- [x] 3 (T1): Build the ticket desk on SQLite: connect, create the table, load on start, save every change, next number from the saved rows | Files: copilot/tickets.py | Done when: T1-a, T1-b and T1-c pass.
- [x] 4 (T2): Write tests T2-a, T2-b, T2-c, T2-d | Files: tests/test_tickets.py | Done when: the 4 tests run and fail.
- [x] 5 (T2): Build `desk.create` and `desk.get`: every field, summary 1 to 200, chat summary masked and cut at 500, refund SKU and amount | Files: copilot/tickets.py | Done when: task 4's 4 tests pass.
- [x] 6 (T3): Write tests T3-a to T3-d | Files: tests/test_tickets.py | Done when: the 4 tests run and fail.
- [x] 7 (T3): Build `STATUSES`, `MOVES` and `desk.set_status` | Files: copilot/tickets.py | Done when: task 6's 4 tests pass.
- [x] 8 (T2, T11): Write tests T2-e, T11-b, T11-g | Files: tests/test_tickets.py | Done when: the 3 tests run and fail.
- [x] 9 (T2, T11): Build `desk.reply` and `desk.add_note`: reply only when T3 allows it, status waiting_on_customer, updated_at changes and created_at stays | Files: copilot/tickets.py | Done when: task 8's 3 tests pass.
- [x] 10 (T4, T5): Write tests T4-a to T4-e, T4-h and T5-a to T5-f | Files: tests/test_tickets.py | Done when: the 12 tests run and fail.
- [x] 11 (T4, T5): Build `REASONS`, `detect_handover` and the reason and priority checks in `desk.create` | Files: copilot/tickets.py | Done when: task 10's 12 tests pass.
- [x] 12 (T7): Write tests T7-a to T7-d | Files: tests/test_tickets.py | Done when: the 4 tests run and fail.
- [x] 13 (T7): Build the one-active-ticket rule in `desk.create`: same customer and order (or reason), add a note, return existing true | Files: copilot/tickets.py | Done when: task 12's 4 tests pass.
- [x] 14 (T6): Write tests T6-a to T6-e | Files: tests/test_triage.py | Done when: the 5 tests run and fail.
- [x] 15 (T6): Build `TicketTriage`, the R21/R22 word lists, `PRIORITY_ORDER`, `higher_priority` and `apply_priority_rules` (R20 to R23); teach the fake model structured output | Files: copilot/triage.py, tests/fakes.py | Done when: T6-a to T6-e pass.
- [x] 16 (T8): Write tests T8-a to T8-f | Files: tests/test_customer_agent.py | Done when: the 6 tests run and fail.
- [x] 17 (T8): Wire `request_refund` to the real desk and the saved Store refunds, keeping the Rs 1,000 line and the logs | Files: copilot/customer_agent.py | Done when: task 16's 6 tests pass.
- [x] 18 (T6): Write test T6-f | Files: tests/test_customer_agent.py | Done when: the test runs and fails.
- [x] 19 (T6): Build `triage_message` (one structured call, then the rules), use it in `create_ticket` with the failure fallback, and merge triage's priority into the ticket | Files: copilot/triage.py, copilot/customer_agent.py | Done when: T6-f passes.
- [x] 20 (T4): Write tests T4-f and T4-g | Files: tests/test_customer_agent.py | Done when: the 2 tests run and fail.
- [x] 21 (T4): The third block makes a `chat_flagged` desk ticket (Phase 1 unchanged) and `create_ticket` accepts `tool_error` | Files: copilot/agent.py, copilot/customer_agent.py | Done when: T4-f and T4-g pass.
- [x] 22 (T9): Write test T9-b | Files: tests/test_customer_agent.py | Done when: the test runs and fails.
- [x] 23 (T9): Make `chat_once` give back an existing ticket's number and status with the 24-hour sentence, once | Files: copilot/customer_agent.py | Done when: T9-b passes.
- [x] 24 (T10): Write tests T10-a to T10-c | Files: tests/test_customer_agent.py | Done when: the 3 tests run and fail.
- [x] 25 (T10): Finish `check_my_tickets`: only my fields, no internal note, every status | Files: copilot/customer_agent.py | Done when: task 24's 3 tests pass.
- [x] 26 (T11): Write tests T11-a, T11-c, T11-d, T11-e, T11-f | Files: tests/test_tickets.py | Done when: the 5 tests run and fail.
- [x] 27 (T11): Build `approve_refund_ticket` and `reject_refund_ticket`, each rechecking through the store | Files: copilot/tickets.py | Done when: T11-d, T11-e and T11-f pass.
- [x] 28 (T11): Add the staff terminal commands (tickets, ticket, reply, status, approve, reject), reading the database and data folder from the settings | Files: copilot/cli.py | Done when: T11-a and T11-c pass and the other staff tests still pass.
- [x] 29 (T9): Connect the real desk and Store in `create_app`'s defaults, replacing the Feature 6 placeholder | Files: copilot/api.py | Done when: the placeholder is gone and every Feature 5 API test still passes.
- [x] 30 (T9): Write test T9-a (through the backend) | Files: tests/test_api.py | Done when: the test runs and fails.
- [x] 31 (T9): In the chat route, detect the handover before the agent, make the triaged ticket, and append the 24-hour sentence once | Files: copilot/api.py | Done when: T9-a passes.
- [x] 32 (T12): Write tests T12-a to T12-e | Files: tests/test_customer_agent.py, tests/test_tickets.py | Done when: the 5 tests run and fail.
- [x] 33 (T12): Complete the events: refund_paid, refund_ticket, ticket_created and escalated from the tools, ticket_updated from the staff move; no token or personal data | Files: copilot/customer_agent.py, copilot/cli.py | Done when: task 32's 5 tests pass.
- [x] 34 (T13): Write tests T13-a and T13-b | Files: tests/test_customer_agent.py, tests/test_api.py | Done when: the 2 tests run and fail.
- [x] 35 (T13): Keep the customer side read-only: no approve or status tool and no such endpoint | Files: copilot/customer_agent.py, copilot/api.py | Done when: task 34's 2 tests pass.
- [x] Last: run `uv run pytest`, confirm the Phase 1 and Feature 5 tests still pass, set the spec status to Done | Done when: all tests are green.

All 61 acceptance criteria are covered exactly once: 36 tests in `tests/test_tickets.py`, 5 in `tests/test_triage.py`, 18 in `tests/test_customer_agent.py` and 2 in `tests/test_api.py`. Every task writes its tests before its code, and each task is sized for 30 minutes or less.
