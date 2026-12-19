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
  - `get_order` (`order_id`): looks up an order (R1 to R4). No staff approval.
  - `find_products` (`query`): searches products (R6). No staff approval.
  - `check_refund` (`order_id`, `sku`, `reason`): says if an item can be refunded, and how much (R7 to R13). No staff approval.
  - `issue_refund` (`order_id`, `sku`, `reason`): pays a refund for one item line (R14). **Staff approval is required before it runs** (G8): staff approve with a simple yes, or reject with a reason.
  - `create_ticket` (`summary`, `category`, `priority`, `order_id` optional): creates a ticket for staff (R15 to R17). No staff approval.
  - Every tool has a clear description: what it does, when to use it and what each input means.
- R25: The instructions contain the whole text of `data/policies.md`, today's date, and these behaviours as plain sentences: use a tool for every order fact and never invent one; check a refund before promising it; reply in the customer's language (English, Urdu or Roman Urdu); talk only about QuickBasket; create a ticket when it cannot solve a problem.
- R26: It remembers earlier messages in the same chat. Different chats share nothing. Staff can start a new chat at any time.
- R27: Staff chat with the copilot in the terminal. While it works, it shows which tools it is using. The reply appears only after all safety checks have run (Feature 3). Typing `new` starts a new chat; `exit` ends the program. Commands ignore capitals, an empty line is ignored, Ctrl+C and Ctrl+D end the program cleanly, and a wrong answer at the approval prompt is asked again.
- R28: If a tool breaks (an error), the copilot apologises, offers a ticket, and the chat continues. It never crashes. If the model call fails, it logs the error, shows a friendly message and the chat continues.
- R29: The AI model is chosen in the settings, never written in the code. The API key is read from the environment and is never in the code.

**The logs**
- L1: Everything goes into one log file, one line per event, in JSON Lines format (each line is one JSON object on its own). The log folder is created if it is missing.
- L2: Every line has `time` (the real clock, ISO format with seconds and no timezone, like `2026-12-21T14:05:09`), `level` (`INFO`, `WARNING` or `ERROR`) and `event`. A line written during a chat also has that chat's ID under the key `thread_id`.
- L3: The events and their levels are:
  - `message_in` (INFO): a customer message arrives. `text` is the masked message; `chars` is the length of the original message, before masking and cutting.
  - `message_out` (INFO): the copilot replies, also with the blocked-message reply. `text` is masked.
  - `tool_call` (INFO): a tool runs. `tool`, `args` (masked), `ok` and `ms`. `ok` is false only when the tool raises an error; a business refusal is true. A tool that raises also writes an `error` line with `where` = the tool name.
  - `approval` (INFO): staff approve or reject a refund. `tool`, `decision` (`approve` or `reject`) and `reason` (empty on approve, required on reject).
  - `guardrail_blocked` (WARNING): a customer message is blocked (G3). `rule` (`empty`, `too_long` or `jailbreak`) and `text` (masked, at most 200 characters).
  - `prompt_leak_blocked` (WARNING): a reply is blocked (G6).
  - `chat_flagged` (WARNING): a chat is flagged after 3 blocks (G4). `ticket_id`.
  - `error` (ERROR): something breaks. `where` and `error`.
- L4: Personal data is hidden in every text, using the R5 labels, including inside dicts and lists. Mask first, then cut: text to at most 500 characters, blocked-message text to at most 200. The API key is never logged, even inside an error text. The same personal data repeated is masked every time. Order IDs and prices are never masked.
- L5: Every tool call line has `tool`, `args` (masked), `ok` and `ms` (milliseconds). `ok` is false only when the tool raises an error; a business refusal (unknown order, not-eligible refund, `issue_refund` or `create_ticket` returning ok False) is `ok` true.
- L6: Every staff decision is logged with `tool`, `decision` (`approve` or `reject`) and `reason`. Feature 2 never writes `auto`; the summary only counts it (L7-c).
- L7: A summary counts `messages_in`, `messages_out`, `tool_calls`, `tool_errors`, `blocked` (both blocked kinds), `refunds_approved`, `refunds_rejected` and `errors`. A blank or broken line is skipped.
- L8: Staff can see the summary and the last few log lines in an easy-to-read form from the terminal: one line per event with time, level, event and the key details, and no raw JSON braces. The last-N view prints all lines when the log has fewer than N, and prints nothing when there is no log file.

## 4. Acceptance criteria

**R24: the 5 tools**
- R24-a: Given a freshly built copilot, when its tools are listed, then there are exactly 5, named `get_order`, `find_products`, `check_refund`, `issue_refund` and `create_ticket`; the inputs are `order_id` for `get_order`, `query` for `find_products`, `order_id`/`sku`/`reason` for `check_refund` and `issue_refund`, and `summary`/`category`/`priority`/optional `order_id` for `create_ticket`; and each tool has a clear description of what it does, when to use it and what each input means.
- R24-b: Given the model calls `get_order` with `QB-1001`, when the tool runs, then it returns the order and no staff approval is asked.
- R24-c: Given the model calls `find_products` with `milk`, when the tool runs, then it returns up to 5 products and no staff approval is asked.
- R24-d: Given the model calls `check_refund` for `QB-1001` / `F-102` / `damaged`, when the tool runs, then it returns eligible, amount 520 and a message, and no staff approval is asked.
- R24-e: Given the model calls `issue_refund`, when it is about to run, then the copilot stops and shows the order, the item, the reason and the amount (the amount comes from the store, not from the model), and waits for staff.
- R24-f: Given staff approve the refund, when the chat continues, then `issue_refund` runs and the refund is paid with its number and amount.
- R24-g: Given staff reject the refund with a reason, when the chat continues, then `issue_refund` does not run, no refund number is used, and the copilot tells the customer politely.
- R24-h: Given the model calls `create_ticket`, when it runs, then it returns the ticket number and no staff approval is asked.
- R24-i: Given no order `QB-9999` exists, when `get_order` is called with `QB-9999`, then it returns "not found" and its `tool_call` line has `ok` true.
- R24-j: Given staff reject a refund, then the log has no `tool_call` line for `issue_refund`, only the `approval` line; the store has no refund; and the next approved refund is `RF-0001`.

**R25: instructions and behaviour**
- R25-a: Given the copilot's instructions, when they are read, then they contain the whole text of `data/policies.md` and today's date (the store's today, like `2026-12-21`).
- R25-b: Given the instructions, then they contain the plain sentence "Use a tool for every order fact. Never invent an order fact."
- R25-c: Given the instructions, then they contain the plain sentence "Check a refund before you promise it."
- R25-d: Given the instructions, then they contain the plain sentence "Reply in the customer's language: English, Urdu or Roman Urdu."
- R25-e: Given the instructions, then they contain the plain sentence "Talk only about QuickBasket."
- R25-f: Given the instructions, then they contain the plain sentence "Create a ticket when you cannot solve a problem."

**R26: memory**
- R26-a: Given the first message "my order is QB-1001", when the next message is "what is its status?", then the messages sent for the second turn include the first message and its reply, and the copilot uses QB-1001.
- R26-b: Given chat A talked about QB-1001, when chat B starts, then the messages sent for chat B contain nothing from chat A.
- R26-c: Given a chat with history, when staff type `new`, then the next chat starts with no memory of the earlier one.

**R27: the terminal chat**
- R27-a: Given a message that makes the model call two tools, when the chat runs, then the terminal shows each tool as it is used, and prints the reply only once at the end.
- R27-b: Given staff type `new`, then a new chat starts; given staff type `exit`, then the program ends; and neither is sent to the model (no `message_in`).
- R27-c (needs Feature 3): Given a model reply that fails a safety check, when the run ends, then the terminal shows only the safe blocked-message reply, never the unsafe text.
- R27-d: Given a reply is ready, then it is printed whole at the end, not word by word while the model writes it.
- R27-e: Given the chat, then an empty line is ignored (no model call, no `message_in`); Ctrl+C and Ctrl+D end the program cleanly with no traceback; `NEW` and `Exit` in other capitals are accepted as commands; a wrong answer at the approval prompt is asked again and no decision is taken; and when the model asks for two refunds in one turn, both are shown and each is decided, and the program does not crash.

**R28: broken tools**
- R28-a: Given a tool raises an error, when the chat runs, then the error message the tool gives back tells the copilot to apologise and offer a ticket (so a fake-model test can check the text), the copilot does so, and the next message is answered normally.
- R28-b: Given a tool raises an error, then an `error` line at ERROR has `where` (the tool name) and `error`, and the program does not crash.
- R28-c: Given the model call fails (for example error 429), then an `error` line at ERROR has `where` = "model", a friendly message is shown, and the chat continues.

**R29: model and key from settings**
- R29-a: Given the settings name a model, when the copilot starts, then it uses that model; changing the setting changes the model with no code change.
- R29-b: Given the code, then no model name and no API key are written in it; the key comes from the environment.
- R29-c: Given the copilot is built with a model, then it uses only that model (no model is made inside); and two copilots or stores share no chats, tickets or refunds.

**L1: one JSON line per event**
- L1-a: Given a chat with several events, when the log file is read, then it is one file, one JSON object per line, and every line parses on its own.
- L1-b: Given the log folder is missing, when an event is logged, then the folder is created and the line is written.

**L2: the fields on every line**
- L2-a: Given any log line, then it has `time` (the real clock, ISO format with seconds and no timezone), `level` (`INFO`, `WARNING` or `ERROR`) and `event`.
- L2-b: Given two chats, when their lines are read, then each line has its own chat's `thread_id` and the two IDs are different.

**L3: the events**
- L3-a: Given a customer message arrives, then a `message_in` line at INFO has `text` (masked) and `chars` (the length of the original message, before masking and cutting).
- L3-b: Given the copilot replies, then a `message_out` line at INFO has `text` (masked).
- L3-c (needs Feature 3): Given a message is blocked, then a `message_out` line with the fixed blocked reply is written too.
- L3-d: Given a tool runs, then a `tool_call` line at INFO has `tool`, `args` (masked), `ok` and `ms`; given the tool raises, an `error` line at ERROR has `where` = the tool name.
- L3-e: Given staff approve or reject, then an `approval` line at INFO has `tool`, `decision` and `reason`.
- L3-f (needs Feature 3): Given a customer message is blocked, then a `guardrail_blocked` line at WARNING has `rule` (`empty`, `too_long` or `jailbreak`) and `text` (masked).
- L3-g (needs Feature 3): Given a reply contains the canary, then a `prompt_leak_blocked` line at WARNING is written.
- L3-h (needs Feature 3): Given a chat reaches 3 blocks, then exactly one `chat_flagged` line at WARNING has `ticket_id`.
- L3-i: Given something breaks, then an `error` line at ERROR has `where` (a tool name, "model" or "cli") and `error`.
- L3-j: Given any line, then its level is exactly `INFO`, `WARNING` or `ERROR`, and nothing else.
- L3-k: Given one customer message with a refund approval pause in between, then there is exactly one `message_in` and one `message_out` (no second `message_in` when the run resumes).

**L4: privacy and length**
- L4-a: Given a message with a phone, CNIC, email or card, when it is logged, then `text` has `[PHONE]`, `[CNIC]`, `[EMAIL]` or `[CARD]` instead.
- L4-b: Given a message of exactly 500 characters, when it is logged, then the whole text is kept; given 501 characters, then `text` is cut to 500.
- L4-c: Given a blocked message of exactly 200 characters, then the whole text is kept; given 201, then `text` is cut to 200.
- L4-d: Given the API key is set, then no log line contains it.
- L4-e: Given tool inputs that contain personal data, then they are masked in the log too, including inside nested dicts and lists.
- L4-f: Given an error text that contains the API key, when it is logged, then the line does not contain the key.
- L4-g: Given the same phone number twice in one message, when it is logged, then both are `[PHONE]`.
- L4-h: Given a message with order ID `QB-1001` and price `3020`, when it is logged, then both stay exactly the same.

**L5: tool call details**
- L5-a: Given a tool call, then its line has `tool`, the masked `args`, `ok` (true or false) and `ms`.
- L5-b: Given a tool raises an error, then its `tool_call` line has `ok` false.
- L5-c: Given `issue_refund` or `create_ticket` returns ok False (a business refusal), then its `tool_call` line has `ok` true.

**L6: staff decisions**
- L6-a: Given staff approve a refund without typing a reason, then the refund is paid and the `approval` line has `tool`, `decision` `approve` and an empty `reason`.
- L6-b: Given staff reject a refund with a reason, then the `approval` line has `decision` `reject` and that `reason`.
- L6-c: Given staff reject a refund without a reason, then the rejection is not accepted until a reason is given.

**L7: the summary**
- L7-a: Given a log with 2 `message_in`, 2 `message_out`, 3 `tool_call` (1 with `ok` false), 1 `guardrail_blocked`, 1 `prompt_leak_blocked`, 2 approvals of `issue_refund` with `approve`, 1 approval of `issue_refund` with `reject` and 1 `error` line, then the summary is `messages_in` 2, `messages_out` 2, `tool_calls` 3, `tool_errors` 1, `blocked` 2, `refunds_approved` 2, `refunds_rejected` 1, `errors` 1.
- L7-b: Given no log file, then every count is 0.
- L7-c: Given an approval of `issue_refund` with `decision` `auto`, then it counts as an approved refund (Feature 2 never writes `auto`).
- L7-d: Given an approval of a tool that is not `issue_refund`, then it counts as no refund.
- L7-e: Given the log has one blank line and one broken JSON line, when it is summarized, then both are skipped and the other counts are unchanged (no crash).

**L8: reading the logs in the terminal**
- L8-a: Given a log with events, when staff run the logs command, then they see the summary's 8 counts in a readable form.
- L8-b: Given 30 log lines, when staff run the last-20 view, then they see the last 20 lines, one per event, each with time, level, event and the key details, and no raw JSON braces; with 5 lines they see all 5; with no log file they see nothing and the program does not crash.

## 5. Edge cases
- L3-h (needs Feature 3): after the third block, only one ticket and one `chat_flagged` line; a fourth block makes nothing new.
- R29-c: two chats or stores share no memory, tickets or refunds; the 2-refund limit per chat is G9 (needs Feature 3).

## 6. Not included
- The limits (G9) and the other guardrails (G1 to G7): the input check, the jailbreak list, the 3-strikes rule, the leak check and the personal-data middleware. Feature 3 owns them. Feature 2 delivers the refund approval (G8): the pause, the staff prompt, the resume and the L6 log line.
- The money rules (G10): they belong to Feature 1 (R14).
- The evals (G11, G12) and the results file: Feature 3.
- Ticket triage (the bonus).
- Real payments, SMS or WhatsApp.
- Saving chats, tickets or refunds after the program closes.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Does Feature 2 include the guardrails? | It delivers the refund approval (G8). Feature 3 delivers the limits (G9) and the other guardrails (G1 to G7). |
| Does a blocked message also get a `message_out` line? | Yes. L3 says `message_out` is written "also with the blocked-message reply". |
| Is an unknown order a tool error? | No. It is a normal "not found" answer with `ok` true; only a tool that breaks is an error. |
| Is the summary for one chat or for the whole log? | The whole log file. The logs command takes no chat ID. |
| Must staff give a reason when they approve a refund? | No. Only a rejection needs a reason; an approval is a simple yes. |

## 8. Change log
- v1 (2026-12-19): first version.
- v2 (2026-12-19): review fixes.
