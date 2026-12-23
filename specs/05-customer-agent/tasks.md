# Tasks: Customer agent and backend

- Plan: specs/05-customer-agent/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (A8): Write test A8-a (health answers without a token; the four routes exist) | Files: tests/test_api.py | Done when: the test runs and fails.
- [x] 2 (A8): Build `create_app` with the health check and the login, logout, chat and tickets routes (shells) | Files: copilot/api.py | Done when: A8-a passes.
- [x] 3 (A1): Write tests A1-b, A1-c and A1-d | Files: tests/test_api.py | Done when: the 3 tests run and fail.
- [x] 4 (A1): Build `load_customers` and `check_login` (trim spaces, uppercase once) and use them in the login route | Files: copilot/customer_agent.py, copilot/api.py | Done when: task 3's 3 tests pass.
- [x] 5 (A2, A10): Write tests A2-a, A2-c, A10-a, A10-b and A10-c | Files: tests/test_api.py | Done when: the 5 tests run and fail.
- [x] 6 (A2, A10): Add the in-memory session store (random token, logout) and the bearer check that answers 401 | Files: copilot/api.py | Done when: task 5's 5 tests pass.
- [x] 7 (A12): Write tests A12-b, A12-f and A12-g | Files: tests/test_api.py | Done when: the 3 tests run and fail.
- [x] 8 (A12): Log every login attempt: normalized ID or "unknown", ok, INFO/WARNING; never last4 | Files: copilot/api.py | Done when: task 7's 3 tests pass.
- [x] 9 (A4): Write tests A4-a, A4-b, A4-c, A4-d and A4-e | Files: tests/test_customer_agent.py | Done when: the 5 tests run and fail.
- [x] 10 (A4): Write tests A4-f, A4-g, A4-h and A4-i | Files: tests/test_customer_agent.py | Done when: the 4 tests run and fail.
- [x] 11 (A4): Build `search_help` and `get_my_orders` | Files: copilot/customer_agent.py | Done when: A4-b and A4-c pass.
- [x] 12 (A4): Build `get_order` and `find_products` | Files: copilot/customer_agent.py | Done when: A4-d and A4-e pass.
- [x] 13 (A4): Build `check_refund` and `request_refund` | Files: copilot/customer_agent.py | Done when: A4-f and A4-g pass.
- [x] 14 (A4): Build `create_ticket` and `check_my_tickets` | Files: copilot/customer_agent.py | Done when: A4-h and A4-i pass.
- [x] 15 (A4): Add the 8-tool list and `CUSTOMER_TOOL_NAMES` | Files: copilot/customer_agent.py | Done when: A4-a passes.
- [x] 16 (A6): Write tests A6-a, A6-b and A6-c | Files: tests/test_customer_agent.py | Done when: the 3 tests run and fail.
- [x] 17 (A6): Build `build_customer_agent` and `chat_once` with `CustomerContext` and the thread `customer_id:chat_id` | Files: copilot/customer_agent.py | Done when: task 16's 3 tests pass.
- [x] 18 (A5): Write tests A5-a, A5-b, A5-c and A5-d | Files: tests/test_customer_agent.py | Done when: the 4 tests run and fail.
- [x] 19 (A5): Write tests A5-e, A5-f and A5-g | Files: tests/test_customer_agent.py | Done when: the 3 tests run and fail.
- [x] 20 (A5): Write the instructions and every tool description | Files: copilot/customer_agent.py | Done when: the 7 A5 tests pass.
- [x] 21 (A7): Write tests A7-a, A7-b, A7-c and A7-d | Files: tests/test_customer_agent.py | Done when: the 4 tests run and fail.
- [x] 22 (A7): Make `get_order` and `check_refund` treat another customer's order as an unknown order | Files: copilot/customer_agent.py | Done when: task 21's 4 tests pass.
- [x] 23 (A3): Write tests A3-a, A3-b and A3-c | Files: tests/test_customer_agent.py | Done when: the 3 tests run and fail.
- [x] 24 (A3): Make every tool read only `runtime.context.customer_id`, with no customer ID input | Files: copilot/customer_agent.py | Done when: task 23's 3 tests pass.
- [x] 25 (A9): Write tests A9-a, A9-b, A9-c and A9-d | Files: tests/test_customer_agent.py | Done when: the 4 tests run and fail.
- [x] 26 (A9): Write tests A9-e, A9-f and A9-g | Files: tests/test_customer_agent.py | Done when: the 3 tests run and fail.
- [x] 27 (A9): Extend `chat_once`: sources (full source, once, first order, this message only) and ticket | Files: copilot/customer_agent.py | Done when: the 7 A9 tests pass.
- [x] 28 (A1, A2): Write tests A1-a, A1-e, A1-f and A2-b | Files: tests/test_api.py | Done when: the 4 tests run and fail.
- [x] 29 (A1, A2): Connect `POST /api/chat` to the agent: token -> customer -> `chat_once` | Files: copilot/api.py | Done when: task 28's 4 tests pass.
- [x] 30 (A8): Write test A8-b | Files: tests/test_api.py | Done when: the test runs and fails.
- [x] 31 (A8): Build `GET /api/tickets` from the desk's customer list | Files: copilot/api.py | Done when: A8-b passes.
- [x] 32 (A10): Write test A10-d | Files: tests/test_api.py | Done when: the test runs and fails.
- [x] 33 (A10): Add CORS for the configured frontend origin only | Files: copilot/api.py | Done when: A10-d passes.
- [x] 34 (A11): Write tests A11-a and A11-b | Files: tests/test_customer_agent.py | Done when: the 2 tests run and fail.
- [x] 35 (A11): Catch help and tool errors: apology and ticket offer, no crash | Files: copilot/customer_agent.py | Done when: task 34's 2 tests pass.
- [x] 36 (A12): Write tests A12-a, A12-c, A12-d and A12-e (drive the events through the fakes) | Files: tests/test_customer_agent.py, tests/test_api.py | Done when: the 4 tests run and fail.
- [x] 37 (A12): Add the customer chat log events: customer_id on every line, masking, the new event names | Files: copilot/customer_agent.py, copilot/api.py | Done when: task 36's 4 tests pass.
- [x] Last: Run `uv run pytest`, confirm the Phase 1 tests still pass, set the spec status to Done | Done when: all tests are green.

All 57 acceptance criteria are covered exactly once: 20 tests in `tests/test_api.py` and 37 in `tests/test_customer_agent.py`. Every task writes its tests before its code, and each task is sized for 30 minutes or less.
