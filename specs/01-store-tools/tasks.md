# Tasks: Store tools and privacy

- Plan: specs/01-store-tools/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (R1, ~25 min): Write the 6 R1 tests (R1-a to R1-f) | Files: tests/test_store.py | Done when: all 6 tests run and fail
- [x] 2 (R1, ~15 min): Build normalize_order_id | Files: copilot/store.py | Done when: task 1 tests pass
- [x] 3 (R5, ~25 min): Write the 8 R5 tests (R5-a to R5-h) | Files: tests/test_store.py | Done when: all 8 tests run and fail
- [x] 4 (R4, R5, ~30 min): Build mask_pii | Files: copilot/safety.py | Done when: task 3 tests pass
- [x] 5 (R11, ~10 min): Write the default-today test (Store() uses a monkeypatched STORE_TODAY) | Files: tests/test_store.py | Done when: the test runs and fails
- [x] 6 (R11, ~15 min): Build store_today() | Files: copilot/config.py | Done when: task 5 test passes
- [x] 7 (R2, R3, R4, ~25 min): Write the 8 R2/R3/R4 tests | Files: tests/test_store.py | Done when: all 8 tests run and fail
- [x] 8 (R1, R2, R3, R4, ~30 min): Build Store data loading and get_order | Files: copilot/store.py | Done when: task 7 tests pass and all 25 orders load
- [x] 9 (R6, ~15 min): Write the 4 R6 tests | Files: tests/test_store.py | Done when: all 4 tests run and fail
- [x] 10 (R6, ~15 min): Build find_products | Files: copilot/store.py | Done when: task 9 tests pass
- [x] 11 (R7, R8, R9, ~20 min): Write the 7 R7/R8/R9 tests | Files: tests/test_store.py | Done when: all 7 tests run and fail
- [x] 12 (R7, R8, R9, ~30 min): Build the refund base checks and reason parsing | Files: copilot/store.py | Done when: task 11 tests pass
- [x] 13 (R10, ~20 min): Write the 6 fresh/grocery R10 tests (R10-a to R10-f) | Files: tests/test_store.py | Done when: all 6 tests run and fail
- [x] 14 (R10, ~25 min): Write the 7 household/electronics R10 tests (R10-g to R10-m) | Files: tests/test_store.py | Done when: all 7 tests run and fail
- [x] 15 (R10, ~20 min): Build the category/reason table | Files: copilot/store.py | Done when: tasks 13 and 14 tests pass
- [x] 16 (R11, R12, ~20 min): Write the 6 R11/R12 tests | Files: tests/test_store.py | Done when: all 6 tests run and fail
- [x] 17 (R11, R12, ~30 min): Build the time limit and amount checks | Files: copilot/store.py | Done when: task 16 tests pass
- [x] 18 (R13, R14, ~25 min): Write the 7 R13/R14 tests | Files: tests/test_store.py | Done when: all 7 tests run and fail
- [x] 19 (R13, R14, ~30 min): Build issue_refund with once-per-line, re-checks and numbering | Files: copilot/store.py | Done when: task 18 tests pass
- [x] 20 (R15, ~20 min): Write the 5 R15 tests | Files: tests/test_store.py | Done when: all 5 tests run and fail
- [x] 21 (R15, ~25 min): Build create_ticket basics and numbering | Files: copilot/store.py | Done when: task 20 tests pass
- [x] 22 (R16, R17, ~25 min): Write the 8 R16/R17 tests | Files: tests/test_store.py | Done when: all 8 tests run and fail
- [x] 23 (R16, R17, ~25 min): Build the category/priority checks and refused-ticket numbering | Files: copilot/store.py | Done when: task 22 tests pass
- [x] 24 (R18, ~10 min): Write the 2 R18 tests | Files: tests/test_store.py | Done when: both tests run and fail
- [x] 25 (R18, ~20 min): Make tickets, refunds and counters per store | Files: copilot/store.py | Done when: task 24 tests pass
- [ ] Last (~10 min): run `uv run pytest`, set the spec status to Checked (Done after the merge) | Done when: all tests are green
