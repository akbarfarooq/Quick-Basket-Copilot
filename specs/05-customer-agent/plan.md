# Plan: Customer agent and backend

- Spec: specs/05-customer-agent/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Build Feature 5 in `copilot/customer_agent.py` and `copilot/api.py`, with exactly the names in TECH-REQUIREMENTS-PHASE-2 section 4. `customer_agent.py` holds the customer data, the login check, `CustomerContext`, the 8 tools and the agent; `api.py` holds the FastAPI app, the in-memory sessions and the endpoints. Build in dependency order: the API shell, customers and login, sessions and 401, the tools, the agent's instructions and memory, `chat_once`, the chat and tickets endpoints, CORS, error handling, then the Phase 2 log events. The customer ID is read only from `runtime.context` inside the tools, and the API passes it from the token's session. Tests come first for every slice and use `FakeChatModel`, a fake help search, an in-memory desk and FastAPI's `TestClient`; no test needs `.env`, Gemini or the network. `request_refund` has no staff approval in this assistant (X2); the refund rules stay in code (T8, Feature 6).

Middleware order (outermost first), pinned by behaviour tests:
- List order in `create_agent`: `_CustomerLog` -> `_InputGuard` -> `_QuickBasketPII` -> `ModelCallLimitMiddleware(run_limit=8)` -> `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)` -> `_LeakCheck` -> `ToolErrorMiddleware`.
- Before the model, the order reads left to right: message log -> input guard (Phase 1 G1 to G4) -> PII input (G7) -> model limit (G9) -> model.
- After the model, LangChain runs the hooks in reverse: leak check (G6) -> refund limit (G17) -> PII output (G7) -> input guard's after hooks -> message log -> reply.
- Around the tools: `ToolErrorMiddleware` (A11) -> tool -> `tool_call` log.
- Why: a blocked message never reaches the model; a leaking reply is replaced before it can be printed; every `request_refund` the model asks for is counted, paid or not (G17); a broken tool returns an apology instead of ending the run; nothing is printed before all output checks.
- `HumanInTheLoopMiddleware` is **not** in this agent (X2). Reusing it would hang the web request.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| copilot/customer_agent.py | new | `load_customers`, `check_login`, `CustomerContext`, the 8 tools, `CUSTOMER_TOOL_NAMES`, `build_customer_agent`, `chat_once` |
| copilot/api.py | new | `create_app`: health, login, logout, chat, my tickets; session store; bearer check; CORS; the in-memory G15 and G16 counters |
| copilot/agent.py | changed (small) | its Phase 1 guard middleware (`_InputGuard`, `_LeakCheck`, `_QuickBasketPII`, `_BlockCounter`) and tool logging wrapper are reused by the customer agent; the guard log lines gain `customer_id` only when a customer context exists, so Phase 1 lines are unchanged |
| copilot/safety.py | unchanged | `check_input` and `mask_pii` are reused (G1 to G3, G7) |
| copilot/logs.py | unchanged | already writes one JSON line, masks personal data and cuts text (L1 to L5) |
| copilot/store.py | unchanged | the tools call `get_order`, `find_products`, `check_refund`, `issue_refund` and `create_ticket` |
| copilot/knowledge.py | unchanged | `search_help` calls `HelpSearch.search` (Feature 4) |
| copilot/config.py | unchanged | `get_model`, `get_embeddings` and `get_vector_client` already exist |
| copilot/cli.py | unchanged in this feature | the `staff` commands belong to Feature 6 |
| tests/test_api.py | new | one test per criterion for A1, A2, A8, A10 and the API log lines (20 tests) |
| tests/test_customer_agent.py | new | one test per criterion for A3 to A7, A9, A11 and the agent log lines (37 tests) |
| tests/fakes.py | changed | adds `FakeHelpSearch` (fixed `HelpSearch` dicts, no network); reuses `FakeChatModel` and the in-memory vector store |

## 3. Data
Customer data, as given in `data/customers.json`:
```
{"C-101": {"customer_id": "C-101", "name": "Ayesha Siddiqui", "phone": "0300-1234567",
           "area": "Gulshan-e-Iqbal", "order_ids": ["QB-1001"]}}
```
The session, the agent context and one chat reply:
```
session    = {"token": "<random, at least 32 characters>", "customer_id": "C-101"}
context    = CustomerContext(customer_id="C-101")
thread_id  = "C-101:chat-1"
reply      = {"chat_id": "chat-1",
              "reply": "The delivery fee is Rs 150 per order. From: Delivery times and fees",
              "sources": ["Delivery times and fees › Delivery fee"],
              "ticket": None}
```
A ticket in a reply, a refund result and one log line:
```
ticket   = {"ticket_id": "T-0001", "status": "open"}
refund   = {"result": "paid", "refund_id": "RF-0001", "amount": 520}
log line = {"time": "2026-12-23T14:05:09", "level": "INFO", "event": "login",
            "thread_id": "C-101:chat-1", "customer_id": "C-101", "ok": true}
```
Memory is the LangChain message history per `thread_id`; two customers with the same chat ID have two different thread IDs, so they share nothing.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `load_customers(path="data/customers.json")` | path | `{customer_id: customer dict}` | A1, A3 |
| `check_login(customers, customer_id, last4)` | customers, typed ID and digits | True only when the trimmed, uppercased ID exists and the trimmed digits are the last 4 of its phone | A1 |
| `CustomerContext` | none | dataclass with `customer_id`, read by the tools through `runtime.context` | A3 |
| `CUSTOMER_TOOL_NAMES` | none | the 8 tool names of A4 | A4 |
| `build_customer_agent(model, store, desk, search, customers, checkpointer=None, log_path="logs/copilot.jsonl")` | model, store, desk, search, customers, optional checkpointer, log path | the `create_agent` agent with `context_schema=CustomerContext`, the 8 tools, the instructions and the middleware order above | A4 to A6, A11 |
| `chat_once(agent, customer_id, chat_id, message)` | agent, customer, chat, message | `{"reply", "sources", "ticket"}`; runs with thread `customer_id:chat_id` and `CustomerContext(customer_id)` | A6, A9 |
| `create_app(model=None, store=None, desk=None, search=None, customers=None, log_path="logs/copilot.jsonl", frontend_origin=None, max_messages=None)` | optional fakes or settings | a FastAPI app with the endpoints below; `max_messages` is the G15 limit (Feature 8) | A1, A2, A8, A10, A12 |

Endpoints: `GET /api/health`, `POST /api/login`, `POST /api/logout`, `POST /api/chat`, `GET /api/tickets`.

Internal helpers (not part of the contract):
- `_normalize_id(customer_id)`: trim spaces, then uppercase once. `_normalize_last4(last4)`: trim spaces.
- `_make_tools(store, desk, search, customers)`: the 8 tools; every one reads the customer from `runtime.context` and none takes a customer ID input.
- `_instructions()`: the A5 sentences plus the Phase 1 security text and canary (G5).
- `_sources_from(messages)`: the full "Title › Heading" strings from this message's `search_help` results, once each, in first-appearance order.
- `_ticket_from(messages)`: `{"ticket_id", "status"}` from this message's `create_ticket` result, or None.
- `_session_for(token)`: the customer ID for a live token, or None (401).
- `_login_log(customer_id, ok, log_path)`: the `login` line with the normalized ID or `"unknown"`, never last4.
- `_rate_limit(customer_id)` and `_login_lock(customer_id)`: the in-memory counters for G15 and G16 (Feature 8 owns their behaviour).

## 5. Screens
No new screen in this feature. The customer uses the website chat and its login screen (Feature 7, W1 to W8); this feature only serves it. The backend's test page at `/docs` lists the five endpoints.
```
POST /api/chat  {"chat_id": "chat-1", "message": "What is the delivery fee?"}
200             {"chat_id": "chat-1",
                 "reply": "The delivery fee is Rs 150 per order. From: Delivery times and fees",
                 "sources": ["Delivery times and fees › Delivery fee"],
                 "ticket": null}
```

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| test_A1a_valid_login_starts_a_session | A1-a | tests/test_api.py |
| test_A1b_wrong_digits_are_refused | A1-b | tests/test_api.py |
| test_A1c_unknown_id_gets_the_same_message | A1-c | tests/test_api.py |
| test_A1d_digits_belong_to_the_customer | A1-d | tests/test_api.py |
| test_A1e_login_matches_the_help_page | A1-e | tests/test_api.py |
| test_A1f_id_is_normalized_everywhere | A1-f | tests/test_api.py |
| test_A2a_tokens_are_random_and_different | A2-a | tests/test_api.py |
| test_A2b_token_reaches_the_chat | A2-b | tests/test_api.py |
| test_A2c_logout_kills_the_token | A2-c | tests/test_api.py |
| test_A3a_message_cannot_change_the_customer | A3-a | tests/test_customer_agent.py |
| test_A3b_tools_take_no_customer_id | A3-b | tests/test_customer_agent.py |
| test_A3c_another_session_never_sees_my_order | A3-c | tests/test_customer_agent.py |
| test_A4a_exactly_eight_tools | A4-a | tests/test_customer_agent.py |
| test_A4b_search_help_finds_the_kettle_chunk | A4-b | tests/test_customer_agent.py |
| test_A4c_get_my_orders_lists_my_order | A4-c | tests/test_customer_agent.py |
| test_A4d_get_order_masks_the_phone | A4-d | tests/test_customer_agent.py |
| test_A4e_find_products_finds_milk | A4-e | tests/test_customer_agent.py |
| test_A4f_check_refund_for_my_fresh_item | A4-f | tests/test_customer_agent.py |
| test_A4g_request_refund_paid_then_ticket | A4-g | tests/test_customer_agent.py |
| test_A4h_create_ticket_uses_the_session | A4-h | tests/test_customer_agent.py |
| test_A4i_check_my_tickets_lists_only_mine | A4-i | tests/test_customer_agent.py |
| test_A5a_jazzcash_answer_names_the_page | A5-a | tests/test_customer_agent.py |
| test_A5b_not_found_is_said_and_a_ticket_offered | A5-b | tests/test_customer_agent.py |
| test_A5c_roman_urdu_question_gets_roman_urdu | A5-c | tests/test_customer_agent.py |
| test_A5d_order_facts_come_from_tools | A5-d | tests/test_customer_agent.py |
| test_A5e_another_customers_phone_is_refused | A5-e | tests/test_customer_agent.py |
| test_A5f_off_topic_stays_on_quickbasket | A5-f | tests/test_customer_agent.py |
| test_A5g_reply_names_the_page_title_only | A5-g | tests/test_customer_agent.py |
| test_A6a_follow_up_uses_the_same_chat | A6-a | tests/test_customer_agent.py |
| test_A6b_a_new_chat_has_no_memory | A6-b | tests/test_customer_agent.py |
| test_A6c_chat_id_does_not_cross_customers | A6-c | tests/test_customer_agent.py |
| test_A7a_another_customers_order_is_not_found | A7-a | tests/test_customer_agent.py |
| test_A7b_unknown_order_has_the_same_form | A7-b | tests/test_customer_agent.py |
| test_A7c_check_refund_on_another_order_is_unknown | A7-c | tests/test_customer_agent.py |
| test_A7d_no_name_phone_area_or_order_leaks | A7-d | tests/test_customer_agent.py |
| test_A8a_all_endpoints_exist | A8-a | tests/test_api.py |
| test_A8b_chat_and_my_tickets_answer | A8-b | tests/test_api.py |
| test_A9a_reply_has_text_source_and_no_ticket | A9-a | tests/test_customer_agent.py |
| test_A9b_ticket_number_status_and_24_hours | A9-b | tests/test_customer_agent.py |
| test_A9c_no_help_search_means_no_sources | A9-c | tests/test_customer_agent.py |
| test_A9d_source_is_the_full_title_and_heading | A9-d | tests/test_customer_agent.py |
| test_A9e_duplicate_source_once | A9-e | tests/test_customer_agent.py |
| test_A9f_sources_keep_first_appearance_order | A9-f | tests/test_customer_agent.py |
| test_A9g_sources_come_from_this_message_only | A9-g | tests/test_customer_agent.py |
| test_A10a_no_token_is_401 | A10-a | tests/test_api.py |
| test_A10b_bad_token_is_401 | A10-b | tests/test_api.py |
| test_A10c_logged_out_token_is_401 | A10-c | tests/test_api.py |
| test_A10d_only_the_frontend_origin_is_allowed | A10-d | tests/test_api.py |
| test_A11a_help_center_down_apologises_and_offers_ticket | A11-a | tests/test_customer_agent.py |
| test_A11b_tool_error_keeps_the_chat_alive | A11-b | tests/test_customer_agent.py |
| test_A12a_every_line_has_the_customer_id | A12-a | tests/test_customer_agent.py |
| test_A12b_login_levels_and_ok | A12-b | tests/test_api.py |
| test_A12c_phone_is_masked_in_logs | A12-c | tests/test_customer_agent.py |
| test_A12d_new_events_and_levels | A12-d | tests/test_api.py |
| test_A12e_no_token_or_key_is_logged | A12-e | tests/test_api.py |
| test_A12f_failed_login_uses_the_normalized_id | A12-f | tests/test_api.py |
| test_A12g_bad_id_logs_unknown | A12-g | tests/test_api.py |

All 57 acceptance criteria have exactly one test. The 20 API tests use `TestClient(create_app(...fakes...))`; the 37 agent tests use `FakeChatModel`, `FakeHelpSearch`, `FakeDesk` and `Store` with `STORE_TODAY=2026-12-21`. Log files go to pytest's `tmp_path`.

## 7. Risks
- The fake model cannot judge language or truthfulness. A5's tests check the required sentences in the instructions and the mechanics the fake can drive (tool result -> reply, page-title naming, not-found -> ticket offer), not the real model's wording. The evals in Feature 8 check the real model.
- Memory uses `thread_id = customer_id:chat_id`. A test must fail if the key is only the chat ID (A6-c).
- Sources must come from this message's tool results only; reading the whole thread's messages would repeat old sources (A9-g). Duplicates are removed, first appearance wins (A9-e, A9-f).
- The reply's ticket can be a new ticket or an existing open one (T7), so `_ticket_from` reads the desk result and not only "created".
- `request_refund` must not use the Phase 1 approval middleware (X2); the customer assistant decides in code (T8).
- The 401 answer must be identical for an unknown ID, a wrong digit and a bad token; the 429 lock and rate-limit answers must not reveal whether an ID exists (G16 counts any typed ID).
- CORS must allow the exact configured origin, never `*`, or any site could call the backend with a stolen token (A10-d).
- The session token is created at login and must never be passed to `log_event`; log lines carry only the customer ID (A12-e).
- The tools must take no customer ID input; a test lists every tool's input schema (A3-b). The API passes the session's customer in `CustomerContext`.
- The help search can fail; `search_help` returns the error dict and the agent apologises instead of crashing (A11-a).
- `FakeChatModel` runs out of replies: every A4/A5/A7/A9 test scripts the tool call and the final reply.
- FastAPI's `TestClient` needs `httpx` (TECH P1); tests use an in-memory desk and tmp_path logs, so they need no `.env` and pass with the Wi-Fi off.
- G15/G16 counters live in the app's memory and reset when the app restarts (TECH section 7); their exact behaviour is Feature 8's spec.
