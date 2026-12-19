# Tasks: Support chat agent and logs

- Plan: specs/02-agent-logs/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.
> Note: R27-c, L3-c, L3-f, L3-g and L3-h are tested in 03-guardrails, because they need the guardrail rules (G1 to G7).

- [ ] 1 (L1, L2, ~20 min): Write L1-a, L2-a and L2-b | Files: tests/test_logs.py | Done when: all 3 tests run and fail
- [ ] 2 (L1, L2, ~25 min): Build the `log_event` base: ISO time, level, event, extra fields, folder creation, returns the dict | Files: copilot/logs.py | Done when: task 1 tests pass
- [ ] 3 (L4, ~25 min): Write L4-a to L4-e | Files: tests/test_logs.py | Done when: all 5 tests run and fail
- [ ] 4 (L4, ~30 min): Add PII masking (every text, also nested dicts and lists) and the 500/200 character cuts to `log_event` | Files: copilot/logs.py | Done when: task 3 tests pass
- [ ] 5 (L7, ~20 min): Write L7-a to L7-d | Files: tests/test_logs.py | Done when: all 4 tests run and fail
- [ ] 6 (L7, ~25 min): Build `summarize_logs` with the 8 counts and all zeros for a missing file | Files: copilot/logs.py | Done when: task 5 tests pass
- [ ] 7 (L8, ~20 min): Write L8-a and L8-b | Files: tests/test_logs.py | Done when: both tests run and fail
- [ ] 8 (L8, ~25 min): Build the `logs` and `logs --last N` commands | Files: copilot/cli.py | Done when: task 7 tests pass
- [ ] 9 (R24, ~25 min): Write R24-a, R24-b, R24-c, R24-d and R24-h | Files: tests/test_agent.py | Done when: all 5 tests run and fail
- [ ] 10 (R24, ~30 min): Build the 5 tools over `Store`, `TOOL_NAMES` and the basic `build_agent`; make the fake model record bound tools | Files: copilot/agent.py, tests/fakes.py | Done when: task 9 tests pass
- [ ] 11 (R26, ~20 min): Write R26-a and R26-b | Files: tests/test_agent.py | Done when: both tests run and fail
- [ ] 12 (R26, ~30 min): Add the checkpointer and `thread_id` memory to `build_agent` (`InMemorySaver` when none is given) | Files: copilot/agent.py | Done when: task 11 tests pass
- [ ] 13 (R25, ~25 min): Write R25-a to R25-f (read the system message from `FakeChatModel.calls`) | Files: tests/test_agent.py | Done when: all 6 tests run and fail
- [ ] 14 (R25, ~30 min): Write the instructions: the policies and the R25 behaviours | Files: copilot/agent.py | Done when: task 13 tests pass
- [ ] 15 (R26, R27, L3, ~25 min): Write R26-c, R27-a, R27-b, R27-d, L3-a, L3-b and L3-j | Files: tests/test_agent.py | Done when: all 7 tests run and fail
- [ ] 16 (R26, R27, L3, ~30 min): Build the chat loop: `new`, `exit`, tool steps, one final reply, `thread_id`, `message_in` and `message_out` | Files: copilot/cli.py | Done when: task 15 tests pass
- [ ] 17 (R24, ~25 min): Write R24-e, R24-f and R24-g | Files: tests/test_agent.py | Done when: all 3 tests run and fail
- [ ] 18 (R24, ~30 min): Add `HumanInTheLoopMiddleware` for `issue_refund` and the staff approve/reject step (a reason is asked only on reject) | Files: copilot/agent.py, copilot/cli.py | Done when: task 17 tests pass
- [ ] 19 (R28, L3, ~20 min): Write R28-a, R28-b and L3-i | Files: tests/test_agent.py | Done when: all 3 tests run and fail
- [ ] 20 (R28, L3, ~25 min): Add `ToolErrorMiddleware` with an `on_error` that apologises and offers a ticket, and log the `error` event | Files: copilot/agent.py | Done when: task 19 tests pass
- [ ] 21 (L3, L5, L6, ~25 min): Write L3-d, L3-e, L5-a, L5-b, L6-a, L6-b and L6-c | Files: tests/test_agent.py | Done when: all 7 tests run and fail
- [ ] 22 (L3, L5, L6, ~30 min): Log every tool call (`tool`, masked `args`, `ok`, `ms`) and every staff decision (`approval`); a reject needs a reason | Files: copilot/agent.py, copilot/cli.py | Done when: task 21 tests pass
- [ ] 23 (R29, ~15 min): Write R29-a and R29-b | Files: tests/test_agent.py | Done when: both tests run and fail
- [ ] 24 (R29, ~20 min): Wire `get_model()` into the chat command; the key and the model name are never printed or logged | Files: copilot/cli.py | Done when: task 23 tests pass
- [ ] Last (~10 min): run `uv run pytest`, tick the tasks, set the spec status to Checked (Done after the merge) | Done when: all tests are green
