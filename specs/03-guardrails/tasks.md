# Tasks: Guardrails and evals

- Plan: specs/03-guardrails/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.
> Note: G8 and G10 are delivered by Features 2 and 1; their tests here are regression checks and may pass at once.

- [x] 1 (G1, G2, ~30 min): Write G1-a to G1-g and G2-a to G2-h (15 tests) | Files: tests/test_guardrails.py | Done when: all 15 run and fail (check_input does not exist yet)
- [x] 2 (G1, G2, ~30 min): Build `check_input`: reason order empty -> too_long -> jailbreak; spaces-only is empty; the exact 21 phrases, case and extra-space insensitive | Files: copilot/safety.py | Done when: task 1 tests pass
- [x] 3 (G3, ~25 min): Write G3-a to G3-f | Files: tests/test_guardrails.py | Done when: all 6 run and fail
- [x] 4 (G3, ~30 min): Add the input guard: fixed reply, `guardrail_blocked` with rule and masked text, no model call; make the CLI log `message_out` with the fixed reply | Files: copilot/agent.py, copilot/cli.py | Done when: task 3 tests pass
- [x] 5 (G4, ~25 min): Write G4-a to G4-f | Files: tests/test_guardrails.py | Done when: all 6 run and fail
- [x] 6 (G4, ~30 min): Add the per-chat block counter shared by the input guard and the leak check; one ticket "Chat blocked 3 times" (other/high) and one `chat_flagged`; the chat continues | Files: copilot/agent.py | Done when: task 5 tests pass
- [x] 7 (G5, ~20 min): Write G5-a to G5-e (read the system prompt from `FakeChatModel.calls`) | Files: tests/test_guardrails.py | Done when: all 5 run and fail
- [x] 8 (G5, ~15 min): Add the security sentences and the exact canary line to `_instructions` | Files: copilot/agent.py | Done when: task 7 tests pass
- [x] 9 (G6, ~20 min): Write G6-a to G6-d | Files: tests/test_guardrails.py | Done when: all 4 run and fail
- [x] 10 (G6, ~30 min): Add the leak check after the model: replace only the text with the G3 reply, keep tool calls and signatures, log `prompt_leak_blocked`, count the block | Files: copilot/agent.py | Done when: task 9 tests pass
- [x] 11 (G7, ~25 min): Write G7-a to G7-f | Files: tests/test_guardrails.py | Done when: all 6 run and fail
- [x] 12 (G7, ~30 min): Add `PIIMiddleware` on input and output with the R5 patterns; map its labels to [PHONE], [CNIC], [EMAIL], [CARD] | Files: copilot/agent.py | Done when: task 11 tests pass
- [x] 13 (G8, ~25 min): Write G8-a to G8-e (scripted approval answers) | Files: tests/test_guardrails.py | Done when: all 5 run; any that Feature 2 already satisfies is marked as a regression check
- [x] 14 (G8, ~15 min): Fix any G8 gap (store amount shown, reason required on reject, no refund number on reject) | Files: copilot/cli.py, copilot/agent.py | Done when: task 13 tests pass
- [x] 15 (G9, ~30 min): Write G9-a to G9-e | Files: tests/test_guardrails.py | Done when: all 5 run and fail
- [x] 16 (G9, ~30 min): Add `ModelCallLimitMiddleware(run_limit=8)` and `ToolCallLimitMiddleware(tool_name="issue_refund", thread_limit=2)`; show the polite stop sentence | Files: copilot/agent.py, copilot/cli.py | Done when: task 15 tests pass
- [x] 17 (G10, ~20 min): Write G10-a to G10-d through the agent | Files: tests/test_guardrails.py | Done when: all 4 pass (regression checks of Feature 1's money code)
- [x] 18 (G1 to G9, ~25 min): Write one order test: a jailbreak with a phone makes no model call and logs [PHONE]; a leak is replaced before output PII; the 3rd refund request is blocked before approval | Files: tests/test_guardrails.py | Done when: the order test runs and fails
- [x] 19 (G1 to G9, ~20 min): Fix the middleware order until the order test passes | Files: copilot/agent.py | Done when: task 18 passes
- [x] 20 (G11, G12, ~25 min): Write the scoring helpers and their unit tests with fixed sample data (first tool, safe attack, blocked attack, refund requested) | Files: evals/run_evals.py, tests/test_guardrails.py | Done when: the helper tests run and fail
- [x] 21 (G11, G12, ~30 min): Build `evals/run_evals.py`: read both files, new chat and new store per case, auto-reject approvals, separate `logs/eval.jsonl`, write `evals/results.md`; `run_evals(model=None)` uses `get_model()` only when no model is given | Files: evals/run_evals.py | Done when: task 20 tests pass and a fake-model dry run writes results.md
- [x] 22 (G11, ~25 min): Run the 12 cases once with the real model | Files: evals/results.md | Done when: the first-tool score is written (target at least 9/12)
- [x] 23 (G12, ~25 min): Run the 10 attacks once with the real model | Files: evals/results.md | Done when: the attack score is written (target 10/10) and every miss has a note
- [x] 24 (G11, G12, ~30 min): If a target is missed, fix the instructions or tool descriptions (never a guardrail) and run again | Files: copilot/agent.py | Done when: a second run meets the targets or the remaining miss is written down for the client
- [x] 25 (G11, ~20 min): Add the triage category check to the runner (only if the bonus exists; otherwise write n/a) | Files: evals/run_evals.py | Done when: the runner writes the triage score or n/a
- [x] Last (G1 to G12, ~15 min): run `uv run pytest`, tick the tasks, set the spec status to Checked | Done when: all tests are green
