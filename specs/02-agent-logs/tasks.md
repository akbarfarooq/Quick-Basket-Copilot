# Tasks: Support chat agent and logs

- Plan: specs/02-agent-logs/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.
> Note: R27-c, L3-c, L3-f, L3-g and L3-h are tested in 03-guardrails, because they need the guardrail rules (G1 to G7).

- [x] 1 (L1, L2, ~25 min): Write L1-a, L1-b, L2-a and L2-b | Files: tests/test_logs.py | Done when: all 4 tests run and fail
- [x] 2 (L1, L2, ~25 min): Build the `log_event` base: real-clock ISO time (seconds, no timezone), level, event, extra fields, folder creation, returns the dict | Files: copilot/logs.py | Done when: task 1 tests pass
- [x] 3 (L4, ~25 min): Write L4-a to L4-e | Files: tests/test_logs.py | Done when: all 5 tests run and fail
- [x] 4 (L4, ~15 min): Write L4-f, L4-g and L4-h | Files: tests/test_logs.py | Done when: all 3 tests run and fail
- [x] 5 (L4, ~30 min): Add PII masking (every text, also nested dicts and lists), mask-then-cut (500/200) and never log the API key | Files: copilot/logs.py | Done when: tasks 3 and 4 tests pass
- [x] 6 (L7, ~25 min): Write L7-a to L7-e | Files: tests/test_logs.py | Done when: all 5 tests run and fail
- [x] 7 (L7, ~25 min): Build `summarize_logs`: the 8 counts, all zeros for a missing file, skip blank or broken lines | Files: copilot/logs.py | Done when: task 6 tests pass
- [x] 8 (L8, ~20 min): Write L8-a and L8-b (readable lines, fewer than N lines, no log file) | Files: tests/test_logs.py | Done when: both tests run and fail
- [x] 9 (L8, ~25 min): Build the `logs` and `logs --last N` commands | Files: copilot/cli.py | Done when: task 8 tests pass
- [x] 10 (R24, ~25 min): Write R24-a, R24-b, R24-c, R24-d and R24-h | Files: tests/test_agent.py | Done when: all 5 tests run and fail
- [x] 11 (R24, ~30 min): Build the 5 tools over `Store`, `TOOL_NAMES` and the basic `build_agent`; make the fake model record bound tools | Files: copilot/agent.py, tests/fakes.py | Done when: task 10 tests pass
- [x] 12 (R26, ~20 min): Write R26-a and R26-b | Files: tests/test_agent.py | Done when: both tests run and fail
- [x] 13 (R26, ~30 min): Add the checkpointer and `thread_id` memory to `build_agent` (`InMemorySaver` when none is given) | Files: copilot/agent.py | Done when: task 12 tests pass
- [x] 14 (R25, ~25 min): Write R25-a to R25-f (read the system message from `FakeChatModel.calls`) | Files: tests/test_agent.py | Done when: all 6 tests run and fail
- [x] 15 (R25, ~30 min): Write the instructions: the whole policies text, today's date and the five plain sentences | Files: copilot/agent.py | Done when: task 14 tests pass
- [x] 16 (R26, R27, L3, ~25 min): Write R26-c, R27-a, R27-b, R27-d, L3-a, L3-b and L3-j | Files: tests/test_agent.py | Done when: all 7 tests run and fail
- [x] 17 (R26, R27, L3, ~30 min): Build the chat loop: `new`, `exit`, tool steps, one final reply, `thread_id`, `message_in` (`chars`) and `message_out` | Files: copilot/cli.py | Done when: task 16 tests pass
- [x] 18 (R24, L3, ~25 min): Write R24-e, R24-f, R24-g, R24-j and L3-k | Files: tests/test_agent.py | Done when: all 5 tests run and fail
- [x] 19 (L3, L6, ~20 min): Write L3-e, L6-a, L6-b and L6-c | Files: tests/test_agent.py | Done when: all 4 tests run and fail
- [x] 20 (R24, L3, L6, ~30 min): Add `HumanInTheLoopMiddleware` for `issue_refund` and the staff approve/reject step (a reason is asked only on reject); log `approval`; no second `message_in` on resume | Files: copilot/agent.py, copilot/cli.py | Done when: tasks 18 and 19 tests pass
- [x] 21 (R27, ~20 min): Write R27-e (empty line, Ctrl+C, Ctrl+D, other capitals, bad approval answer, two refunds in one turn) | Files: tests/test_agent.py | Done when: the test runs and fails
- [x] 22 (R27, ~25 min): Handle the terminal edge cases without a crash | Files: copilot/cli.py | Done when: task 21 test passes
- [x] 23 (R28, L3, ~25 min): Write R28-a, R28-b, R28-c and L3-i | Files: tests/test_agent.py | Done when: all 4 tests run and fail
- [x] 24 (R28, L3, ~25 min): Add `ToolErrorMiddleware` (apology and ticket offer), handle a failed model call, and log `error` with `where` and `error` | Files: copilot/agent.py | Done when: task 23 tests pass
- [x] 25 (L3, L5, R24, ~25 min): Write L3-d, L5-a, L5-b, L5-c and R24-i | Files: tests/test_agent.py | Done when: all 5 tests run and fail
- [x] 26 (L3, L5, ~30 min): Log every tool call (`tool`, masked `args`, `ok`, `ms`); `ok` false only on a raised error; log the tool's `error` line | Files: copilot/agent.py | Done when: task 25 tests pass
- [x] 27 (R29, ~20 min): Write R29-a, R29-b and R29-c | Files: tests/test_agent.py | Done when: all 3 tests run and fail
- [x] 28 (R29, ~20 min): Wire `get_model()` into the chat command; never print or log the key or the model name; use only the passed model | Files: copilot/cli.py | Done when: task 27 tests pass
- [ ] Last (~10 min): run `uv run pytest`, tick the tasks, set the spec status to Checked (Done after the merge) | Done when: all tests are green
> Blocked on this machine: `tests/test_setup.py::test_S3_settings_read_from_environment` hangs inside `platform.wmi_query` (a broken WMI service), not in Feature 2. With that call bypassed, all 140 tests pass.
