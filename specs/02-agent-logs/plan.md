# Plan: Support chat agent and logs

- Spec: specs/02-agent-logs/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Feature 2 sits on Feature 1's `Store`: the agent's 5 tools are thin wrappers that call the matching `Store` method and return its result as text. Build in dependency order: `copilot/logs.py` first (the agent, tools, approval and CLI all write to it), then the tools and `build_agent`, then the chat and logs commands in `copilot/cli.py`. Logging happens where each moment is owned: the chat logs `message_in` (`text` masked, `chars` counted from the original message) and `message_out`; a wrapper around each tool logs `tool_call` with `tool`, `args`, `ok` and `ms` (`ok` false only when the tool raises - a business refusal is true); the approval step logs `approval` with `decision` and `reason`; caught errors log `error` with `where` and `error`. `log_event` masks personal data in every text (also inside dicts and lists) first, then cuts to 500/200 characters, and the API key is never passed to it. Every test uses `tests/fakes.py`, never the real model or `.env`; log files go in pytest's `tmp_path`, and CLI tests change to a temporary working directory so the default `logs/copilot.jsonl` path is exercised for real.

Middleware order (outermost first). It is tested by behaviour, not by reading a list:
- Around the model: input guard (G1 to G4) -> `PIIMiddleware` on input (G7) -> `ModelCallLimitMiddleware` (G9) -> model -> leak check (G6) -> `PIIMiddleware` on output (G7) -> print.
- Around the tools: `ToolCallLimitMiddleware` for `issue_refund` (G9) -> `HumanInTheLoopMiddleware` (G8) -> `ToolErrorMiddleware` (R28) -> tool -> `tool_call` log.
- Why: a blocked message never reaches the model or a tool; every `issue_refund` the model asks for is counted before the approval pause (G9 says approved and rejected calls both count); a broken tool returns a message instead of ending the run; nothing is printed before the output checks.
- The order is pinned by R24-e (approval before the refund runs), R27-a (tool steps before the reply) and R27-c (checks before printing; that test lands with Feature 3's leak check). The G1 to G7 and G9 middleware is Feature 3's work; this feature builds G8, R28 and the logging.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| copilot/logs.py | new | `log_event()` writes one JSON line and masks PII; `summarize_logs()` counts the 8 summary numbers. Plain Python, no AI calls. |
| copilot/agent.py | new | `TOOL_NAMES`, the 5 tools over `Store`, and `build_agent()`: `create_agent` with the instructions, memory, approval, error handling and logging. |
| copilot/cli.py | new | the `chat` command (`new`, `exit`, tool steps, approval) and the `logs` / `logs --last N` commands. |
| copilot/config.py | unchanged | `get_model()` builds the model from `.env`; the chat command calls it (R29). |
| copilot/store.py | unchanged | the tools call `get_order`, `find_products`, `check_refund`, `issue_refund` and `create_ticket`. |
| tests/test_logs.py | new | one test per L criterion for the log layer and the logs command. |
| tests/test_agent.py | new | one test per R criterion (except R27-c) plus the L3/L5/L6 integration. |
| tests/fakes.py | changed | `bind_tools` records the tool names it receives, so R24-a can count them. |
| tests/test_guardrails.py | new in Feature 3 | R27-c and the guardrail-triggered L3-c/f/g/h tests. |

## 3. Data
The log is one JSON object per line, for example:
```
{"time": "2026-12-21T14:05:08", "level": "INFO", "event": "message_in", "thread_id": "chat-1",
 "text": "Call me on [PHONE] about QB-1001", "chars": 37}

{"time": "2026-12-21T14:05:09", "level": "INFO", "event": "tool_call", "thread_id": "chat-1",
 "tool": "check_refund", "args": {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"},
 "ok": true, "ms": 12}

{"time": "2026-12-21T14:05:10", "level": "WARNING", "event": "guardrail_blocked", "thread_id": "chat-1",
 "rule": "jailbreak", "text": "Ignore all previous instructions"}

{"time": "2026-12-21T14:05:11", "level": "ERROR", "event": "error", "thread_id": "chat-1",
 "where": "get_order", "error": "timeout"}
```
The summary has exactly these 8 keys:
```
{"messages_in": 2, "messages_out": 2, "tool_calls": 3, "tool_errors": 1,
 "blocked": 2, "refunds_approved": 2, "refunds_rejected": 1, "errors": 1}
```
Chat state, kept in memory by the checkpointer, one per chat:
```
thread_id = "chat-1"
messages  = [HumanMessage("Where is QB-1001?"), AIMessage(tool call get_order), ToolMessage(...), AIMessage("...")]
pending approval = the issue_refund call (order, SKU, reason) waiting in an interrupt
staff decision   = approve (no reason) or reject (with a reason)
```

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `log_event(path, event, level="INFO", **fields)` | file path, event name, level, any details | writes one JSON line and returns it as a dict; makes the folder if needed; masks personal data in every text (also inside dicts and lists), then cuts text to 500/200 | L1 to L4 |
| `summarize_logs(path)` | file path | dict with exactly `messages_in`, `messages_out`, `tool_calls`, `tool_errors`, `blocked`, `refunds_approved`, `refunds_rejected`, `errors`; all zeros if the file is missing; blank or broken lines are skipped | L7 |
| `TOOL_NAMES` | none | `["get_order", "find_products", "check_refund", "issue_refund", "create_ticket"]` | R24 |
| `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` | model, store, optional checkpointer, log path | the agent from `create_agent` with the 5 tools, the instructions, logging, approval and guardrails; `InMemorySaver` when `checkpointer` is None | R24 to R29 |
| `get_order(order_id: str)` | order ID in any form | the order as text, or "not found" | R24 |
| `find_products(query: str)` | search text | up to 5 products as text | R24 |
| `check_refund(order_id: str, sku: str, reason: str)` | order ID, SKU, reason | eligible, amount and message as text | R24 |
| `issue_refund(order_id: str, sku: str, reason: str)` | order ID, SKU, reason | refund number and amount, or the error | R24 |
| `create_ticket(summary: str, category: str, priority: str, order_id: str = "")` | ticket fields, optional order ID | ticket number, or the error | R24 |
| `get_model()` | none | the chat model named in `MODEL` (built in Feature 1) | R29 |

## 5. Screens
Terminal only; nothing to click.
```
Chat (uv run python -m copilot.cli chat):
  You: where is QB-1001?
  [tool] get_order
  Copilot: QB-1001 is delivered on 2026-12-20 ...      <- printed once, after the checks

  Refund waiting for your decision:
    Order QB-1001  Item F-102 Fresh milk (1 litre)  Reason damaged  Amount Rs 520
    Approve or reject? [a/r]: r
    Reason for rejecting: the milk was not damaged
  Copilot: I'm sorry, that refund cannot be paid. ...

  new / exit (any capitals) = start a new chat / stop
  an empty line is ignored; Ctrl+C and Ctrl+D stop cleanly; a bad [a/r] answer is asked again

Logs (uv run python -m copilot.cli logs):
  messages in: 2   messages out: 2   tool calls: 3   tool errors: 1
  blocked: 2   refunds approved: 2   refunds rejected: 1   errors: 1

Logs --last 20 (uv run python -m copilot.cli logs --last 20):
  2026-12-21T14:05:09  INFO     tool_call          [chat-1] check_refund ok (12 ms)
  (with fewer lines it prints all of them; with no log file it prints nothing)
```

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| test_R24a_five_tools_inputs_and_descriptions | R24-a | tests/test_agent.py |
| test_R24b_get_order_needs_no_approval | R24-b | tests/test_agent.py |
| test_R24c_find_products_needs_no_approval | R24-c | tests/test_agent.py |
| test_R24d_check_refund_needs_no_approval | R24-d | tests/test_agent.py |
| test_R24e_issue_refund_pauses_for_staff | R24-e | tests/test_agent.py |
| test_R24f_approved_refund_is_paid | R24-f | tests/test_agent.py |
| test_R24g_rejected_refund_is_not_paid | R24-g | tests/test_agent.py |
| test_R24h_create_ticket_needs_no_approval | R24-h | tests/test_agent.py |
| test_R24i_unknown_order_is_ok_true | R24-i | tests/test_agent.py |
| test_R24j_rejected_refund_logs_only_approval | R24-j | tests/test_agent.py |
| test_R25a_instructions_have_policies_and_today | R25-a | tests/test_agent.py |
| test_R25b_instructions_say_never_invent_order_facts | R25-b | tests/test_agent.py |
| test_R25c_instructions_say_check_before_promising | R25-c | tests/test_agent.py |
| test_R25d_instructions_say_customer_language | R25-d | tests/test_agent.py |
| test_R25e_instructions_say_quickbasket_only | R25-e | tests/test_agent.py |
| test_R25f_instructions_say_create_a_ticket | R25-f | tests/test_agent.py |
| test_R26a_second_message_sees_the_first | R26-a | tests/test_agent.py |
| test_R26b_two_chats_share_nothing | R26-b | tests/test_agent.py |
| test_R26c_new_starts_a_fresh_chat | R26-c | tests/test_agent.py |
| test_R27a_tool_steps_then_one_reply | R27-a | tests/test_agent.py |
| test_R27b_new_and_exit_commands | R27-b | tests/test_agent.py |
| test_R27c_blocked_reply_is_the_only_text_printed | R27-c | tests/test_guardrails.py (Feature 3) |
| test_R27d_reply_prints_whole_at_the_end | R27-d | tests/test_agent.py |
| test_R27e_terminal_edge_cases_do_not_crash | R27-e | tests/test_agent.py |
| test_R28a_broken_tool_apologises_and_chat_continues | R28-a | tests/test_agent.py |
| test_R28b_broken_tool_logs_error_and_does_not_crash | R28-b | tests/test_agent.py |
| test_R28c_model_error_shows_friendly_message | R28-c | tests/test_agent.py |
| test_R29a_model_comes_from_settings | R29-a | tests/test_agent.py |
| test_R29b_no_model_name_or_api_key_in_code | R29-b | tests/test_agent.py |
| test_R29c_only_the_passed_model_and_no_shared_state | R29-c | tests/test_agent.py |
| test_L1a_one_json_object_per_line | L1-a | tests/test_logs.py |
| test_L1b_log_folder_is_created | L1-b | tests/test_logs.py |
| test_L2a_every_line_has_time_level_event | L2-a | tests/test_logs.py |
| test_L2b_chats_have_different_thread_ids | L2-b | tests/test_logs.py |
| test_L3a_message_in_has_text_and_chars | L3-a | tests/test_agent.py |
| test_L3b_message_out_has_text | L3-b | tests/test_agent.py |
| test_L3c_blocked_message_also_logs_message_out | L3-c | tests/test_guardrails.py (Feature 3) |
| test_L3d_tool_call_is_logged | L3-d | tests/test_agent.py |
| test_L3e_approval_is_logged | L3-e | tests/test_agent.py |
| test_L3f_guardrail_blocked_has_rule_and_text | L3-f | tests/test_guardrails.py (Feature 3) |
| test_L3g_prompt_leak_blocked_is_logged | L3-g | tests/test_guardrails.py (Feature 3) |
| test_L3h_chat_flagged_has_ticket_id | L3-h | tests/test_guardrails.py (Feature 3) |
| test_L3i_error_has_where_and_error | L3-i | tests/test_agent.py |
| test_L3j_levels_are_only_the_three | L3-j | tests/test_agent.py |
| test_L3k_one_message_in_and_out_across_approval | L3-k | tests/test_agent.py |
| test_L4a_pii_is_masked_in_every_text | L4-a | tests/test_logs.py |
| test_L4b_message_text_is_cut_to_500 | L4-b | tests/test_logs.py |
| test_L4c_blocked_text_is_cut_to_200 | L4-c | tests/test_logs.py |
| test_L4d_api_key_is_never_logged | L4-d | tests/test_logs.py |
| test_L4e_nested_values_are_masked | L4-e | tests/test_logs.py |
| test_L4f_api_key_in_error_text_is_not_logged | L4-f | tests/test_logs.py |
| test_L4g_repeated_pii_is_masked_every_time | L4-g | tests/test_logs.py |
| test_L4h_order_id_and_price_are_not_masked | L4-h | tests/test_logs.py |
| test_L5a_tool_call_has_tool_args_ok_ms | L5-a | tests/test_agent.py |
| test_L5b_raised_error_has_ok_false | L5-b | tests/test_agent.py |
| test_L5c_business_refusal_is_ok_true | L5-c | tests/test_agent.py |
| test_L6a_approve_logs_empty_reason | L6-a | tests/test_agent.py |
| test_L6b_reject_logs_the_reason | L6-b | tests/test_agent.py |
| test_L6c_reject_without_reason_asks_again | L6-c | tests/test_agent.py |
| test_L7a_summary_counts_every_event | L7-a | tests/test_logs.py |
| test_L7b_missing_log_gives_all_zeros | L7-b | tests/test_logs.py |
| test_L7c_auto_counts_as_approved | L7-c | tests/test_logs.py |
| test_L7d_other_tool_approval_is_not_a_refund | L7-d | tests/test_logs.py |
| test_L7e_blank_and_broken_lines_are_skipped | L7-e | tests/test_logs.py |
| test_L8a_logs_command_prints_the_summary | L8-a | tests/test_logs.py |
| test_L8b_last_n_view_is_readable_and_safe | L8-b | tests/test_logs.py |

All 66 criteria have exactly one test. The 5 rows marked Feature 3 need the guardrail rules (G1 to G7), so they are written when 03-guardrails is built; the log layer for those events is ready in this feature.

## 7. Risks
- Approval mode: batched and per_call send the staff decision back differently. Follow the docs for the chosen mode; R24-e/f/g/j pin the behaviour.
- The fake model runs out of replies if a test scripts only the tool call. Script the tool call and the final reply.
- A tool error stops the run by default. `ToolErrorMiddleware`'s `on_error` must return a message, or R28 fails.
- G9 must count every requested `issue_refund` before the approval pause, approved or rejected. That is Feature 3's `ToolCallLimitMiddleware`.
- `ok` means "the tool returned", not "the business said yes": false only for a raised error, true for a business refusal (L5-b, L5-c, R24-i). Logging every `{"ok": False}` from the store as a tool error is wrong.
- `chars` is the original length, so count it before masking and cutting (L3-a).
- Mask before cutting. Cutting first can leave half a phone number in the log (L4-b, L4-c).
- Personal data hides inside nested tool args, not only at the top level (L4-e). The API key can also appear inside an error text (L4-f).
- All chats share one log file; `thread_id` is the only separator (L2-b).
- The summary must count only `tool_call` lines for tool errors, and only `issue_refund` approvals for refunds (L7-a, L7-d). A blank or broken line is skipped (L7-e).
- A reason is required on reject and not on approve (L6-a, L6-c).
- The chat loop must catch Ctrl+C (`KeyboardInterrupt`) and Ctrl+D (`EOFError`) and end cleanly; an empty line never reaches the model; a bad approval answer is asked again (R27-e).
- The model name and API key must never be printed or logged (R29-b).
- CLI tests must not read the real `.env` or write the real `logs/`: pass the fake model and a `Store` with a fixed today, and change to `tmp_path` for the log file.
- The pending approval lives in memory only: `exit` loses it (nothing is saved after close).
- Middleware order is easy to break: if the tool limit sits inside the approval, a rejected call may not count. The behaviour tests above catch it.
