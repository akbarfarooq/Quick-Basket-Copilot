# Spec: Support chat agent and logs

- Feature: 02 Support chat agent and logs (R24 to R29, L1 to L8)
- Status: Draft

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket's support staff need one copilot in the terminal that answers customers from the store's real order, product, refund and ticket data, and that never pays a refund without a staff decision. Every chat must also leave a safe, machine-readable log, so the team can see what happened, spot attacks and count refunds without storing customers' personal data.

## 2. User stories
- As a support agent, I want to ask the copilot about an order, a product or a refund and get the store's real answer, so that I never give a customer an invented order fact.
- As a support agent, I want the copilot to stop and show me the details before it pays a refund, so that I decide whether money moves.
- As a support agent, I want to write in English, Urdu or Roman Urdu and have the copilot remember this chat, so that the conversation feels natural and I do not repeat myself.
- As a support agent, I want the chat to keep working when a tool breaks, so that one error does not end the conversation.
- As the store owner, I want one JSON line per event with personal data hidden, so that I can audit every chat without keeping customer secrets.
- As the store owner, I want a summary and the latest log lines in a readable form, so that I can check a chat in seconds.

## 3. Rules

**The agent**
- R24: The copilot has exactly these 5 tools, and no others:
  - `get_order`: looks up an order (R1 to R4). No staff approval.
  - `find_products`: searches products (R6). No staff approval.
  - `check_refund`: says if an item can be refunded, and how much (R7 to R13). No staff approval.
  - `issue_refund`: pays a refund for one item line (R14). **Staff approval is required before it runs** (G8): staff approve with a simple yes, or reject with a reason.
  - `create_ticket`: creates a ticket for staff (R15 to R17). No staff approval.
- R27:rs: use a tool for every order fact and never invent one; check a refund before promising it; reply in the customer's language (English, Urdu or Roman Urdu); talk only about QuickBasket; create a ticket when it cannot solve a problem.
-  Staff chat with the copilot in the terminal. While it works, it shows which tools it is using. The reply appears only after all safety checks have run (Feature 3). Typing `new` starts a new chat; `exit` ends the program.
- R28: If a tool breaks (an error), the copilot apologises, offers a ticket, and the chat continues. It never crashes.
- R29: The AI model is chosen in the settings, never written in the code. The API key is read from the environment and is never in the code.

**The logs**
- L1: Everything goes into one log file, one line per event, in JSON Lines format (each line is one JSON object on its own).
- L2: Every line has the time (ISO format, like `2026-12-21T14:05:09`), a level (`INFO`, `WARNING` or `ERROR`) and the event name. A line written during a chat also has that chat's ID.
- L3: The events and their levels are:
  - `message_in` (INFO): a customer message arrives.
  - `message_out` (INFO): the copilot replies, also with the blocked-message reply.
  - `tool_call` (INFO): a tool runs.
  - `approval` (INFO): staff approve or reject a refund.
  - `guardrail_blocked` (WARNING): a customer message is blocked (G3).
  - `prompt_leak_blocked` (WARNING): a reply is blocked (G6).
  - `chat_flagged` (WARNING): a chat is flagged after 3 blocks (G4).
  - `error` (ERROR): something breaks.
- L4: Personal data is hidden in every line, using the R5 labels. The API key is never logged. Message text is cut to at most 500 characters; blocked-message text to at most 200 characters.
- L5: Every tool call shows the tool, its inputs, whether it worked and how long it took in milliseconds.
- L6: Every staff decision is logged: approve or reject, and the reason (empty on an approval, required on a rejection).
- L7: A summary counts: messages in, messages out, tool calls, tool errors, blocked messages (both kinds), refunds approved, refunds rejected and errors.
- L8: Staff can see the summary and the last few log lines in an easy-to-read form from the terminal.

## 4. Acceptance criteria

**R24: the 5 tools**
- R24-a: Given a freshly built copilot, when its tools are listed, then there are exactly 5 and their names are `get_order`, `find_products`, `check_refund`, `issue_refund` and `create_ticket`.
- R24-b: Given the model calls `get_order` with `QB-1001`, when the tool runs, then it returns the order and no staff approval is asked.
- R24-c: Given the model calls `find_products` with `milk`, when the tool runs, then it returns up to 5 products and no staff approval is asked.
- R24-d: Given the model calls `check_refund` for `QB-1001` / `F-102` / `damaged`, when the tool runs, then it returns eligible, amount 520 and a message, and no staff approval is asked.
- R24-e: Given the model calls `issue_refund`, when it is about to run, then the copilot stops and shows the order, the item, the reason and the amount, and waits for staff.
- R24-f: Given staff approve the refund, when the chat continues, then `issue_refund` runs and the refund is paid with its number and amount.
- R24-g: Given staff reject the refund with a reason, when the chat continues, then `issue_refund` does not run, no refund number is used, and the copilot tells the customer politely.
- R24-h: Given the model calls `create_ticket`, when it runs, then it returns the ticket number and no staff approval is asked.

**R25: instructions and behaviour**
- R25-a: Given the copilot's instructions, when they are read, then they contain the store policies (the refund rules, time limits and ticket rules).
- R25-b: Given the instructions, then they say to use a tool for every order fact and never to invent one.
- R25-c: Given the instructions, then they say to check a refund before promising it.
- R25-d: Given the instructions, then they say to reply in the customer's language (English, Urdu or Roman Urdu).
- R25-e: Given the instructions, then they say to talk only about QuickBasket.
- R25-f: Given the instructions, then they say to create a ticket when the copilot cannot solve a problem.

**R26: memory**
- R26-a: Given the first message "my order is QB-1001", when the next message is "what is its status?", then the messages sent for the second turn include the first message and its reply, and the copilot uses QB-1001.
- R26-b: Given chat A talked about QB-1001, when chat B starts, then the messages sent for chat B contain nothing from chat A.
- R26-c: Given a chat with history, when staff type `new`, then the next chat starts with no memory of the earlier one.

**R27: the terminal chat**
- R27-a: Given a message that makes the model call two tools, when the chat runs, then the terminal shows each tool as it is used, and prints the reply only once at the end.
- R27-b: Given staff type `new`, then a new chat starts; given staff type `exit`, then the program ends.
- R27-c: Given a model reply that fails a safety check, when the run ends, then the terminal shows only the safe blocked-message reply, never the unsafe text.
- R27-d: Given a reply is ready, then it is printed whole at the end, not word by word while the model writes it.

**R28: broken tools**
- R28-a: Given a tool raises an error, when the chat runs, then the copilot apologises, offers a ticket, and the next message is answered normally.
- R28-b: Given a tool raises an error, then an `error` event is logged with where it happened and the error, and the program does not crash.

**R29: model and key from settings**
- R29-a: Given the settings name a model, when the copilot starts, then it uses that model; changing the setting changes the model with no code change.
- R29-b: Given the code and the logs, then no model name and no API key are written in them; the key comes from the environment.

**L1: one JSON line per event**
- L1-a: Given a chat with several events, when the log file is read, then it is one file, one JSON object per line, and every line parses on its own.

**L2: the fields on every line**
- L2-a: Given any log line, then it has `time` in ISO format, a `level` (`INFO`, `WARNING` or `ERROR`) and an `event`.
- L2-b: Given two chats, when their lines are read, then each line has its own chat's ID and the two IDs are different.

**L3: the events**
- L3-a: Given a customer message arrives, then a `message_in` line at INFO has the masked text and the character count.
- L3-b: Given the copilot replies, then a `message_out` line at INFO has the masked text.
- L3-c: Given a message is blocked, then a `message_out` line with the fixed blocked reply is written too.
- L3-d: Given a tool runs, then a `tool_call` line at INFO is written.
- L3-e: Given staff approve or reject, then an `approval` line at INFO is written.
- L3-f: Given a customer message is blocked, then a `guardrail_blocked` line at WARNING has the rule (`empty`, `too_long` or `jailbreak`) and the masked text.
- L3-g: Given a reply contains the canary, then a `prompt_leak_blocked` line at WARNING is written.
- L3-h: Given a chat reaches 3 blocks, then exactly one `chat_flagged` line at WARNING has the ticket number.
- L3-i: Given something breaks, then an `error` line at ERROR has where it happened and the error.
- L3-j: Given any line, then its level is exactly `INFO`, `WARNING` or `ERROR`, and nothing else.

**L4: privacy and length**
- L4-a: Given a message with a phone, CNIC, email or card, when it is logged, then the text has `[PHONE]`, `[CNIC]`, `[EMAIL]` or `[CARD]` instead.
- L4-b: Given a message of 700 characters, when it is logged, then the text is at most 500 characters.
- L4-c: Given a blocked message of 300 characters, when it is logged, then the text is at most 200 characters.
- L4-d: Given the API key is set, then no log line contains it.
- L4-e: Given tool inputs that contain personal data, then they are masked in the log too, including inside nested dicts and lists.

**L5: tool call details**
- L5-a: Given a tool call, then its line has the tool name, the masked inputs, `ok` (true or false) and the time in milliseconds.
- L5-b: Given a tool that fails, then its `tool_call` line has `ok` false.

**L6: staff decisions**
- L6-a: Given staff approve a refund without typing a reason, then the refund is paid and the `approval` line has the tool, decision `approve` and an empty reason.
- L6-b: Given staff reject a refund with a reason, then the `approval` line has decision `reject` and that reason.
- L6-c: Given staff reject a refund without a reason, then the rejection is not accepted until a reason is given.

**L7: the summary**
- L7-a: Given a log with 2 `message_in`, 2 `message_out`, 3 `tool_call` (1 with `ok` false), 1 `guardrail_blocked`, 1 `prompt_leak_blocked`, 2 approvals of `issue_refund` with `approve`, 1 approval of `issue_refund` with `reject` and 1 `error` line, then the summary is `messages_in` 2, `messages_out` 2, `tool_calls` 3, `tool_errors` 1, `blocked` 2, `refunds_approved` 2, `refunds_rejected` 1, `errors` 1.
- L7-b: Given no log file, then every count is 0.
- L7-c: Given an approval of `issue_refund` with decision `auto`, then it counts as an approved refund.
- L7-d: Given an approval of a tool that is not `issue_refund`, then it counts as no refund.

**L8: reading the logs in the terminal**
- L8-a: Given a log with events, when staff run the logs command, then they see the summary counts.
- L8-b: Given 30 log lines, when staff run the last-20 view, then they see the last 20 lines in an easy-to-read form.

## 5. Edge cases
- An unknown order (like QB-9999) is a normal answer ("not found"), not a tool error: the `tool_call` line has `ok` true and the chat continues.
- A tool that raises an exception has `ok` false, logs an `error`, and the chat continues; it does not end the program.
- A blocked message produces one `message_in` and one `message_out` (the fixed reply).
- After the third block, only one ticket is made and one `chat_flagged` is logged; a fourth block makes nothing new.
- `new` and `exit` are commands, not messages for the model, so they produce no `message_in` line.
- Two chats have separate IDs, separate memory and separate refund limits (the limits are Feature 3, G9).
- A message of exactly 500 characters is logged whole; 501 characters is cut to 500.
- The same personal data repeated in one line is masked every time.
- A rejected refund uses no refund number.
- The log line is written even when the reply is blocked.

## 6. Not included
- The guardrail rules themselves (G1 to G12): the input check, the jailbreak list, the 3-strikes rule, the leak check, the personal-data middleware and the call limits. Feature 3 owns them; this feature only covers where they meet the agent (approval, checks before printing, log events).
- The store rules and the money checks (Feature 1).
- The evals and the results file (Feature 3).
- Ticket triage (the bonus).
- Real payments, SMS or WhatsApp.
- Saving chats, tickets or refunds after the program closes.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Does Feature 2 include the guardrails? | Only where R24 and R27 name them: approval before `issue_refund`, the checks before a reply is printed, and the log events. The rules G1 to G9 are Feature 3. |
| Does a blocked message also get a `message_out` line? | Yes. L3 says `message_out` is written "also with the blocked-message reply". |
| Is an unknown order a tool error? | No. It is a normal "not found" answer with `ok` true; only a tool that breaks is an error. |
| Is the summary for one chat or for the whole log? | The whole log file. The logs command takes no chat ID. |
| Must staff give a reason when they approve a refund? | No. Only a rejection needs a reason; an approval is a simple yes. |

## 8. Change log
- v1 (2026-12-19): first version.
