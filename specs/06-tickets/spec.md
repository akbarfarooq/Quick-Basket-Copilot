# Spec: Tickets, handover and staff desk

- Feature: 06 Tickets, handover and staff desk (T1 to T13)
- Status: Done
<!-- Draft = being written. Checked = you checked it against the brief. Done = merged. -->

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
The customer assistant can answer many questions, but someone has to remember the ones it cannot finish, keep the money straight, and let our team pick up the work. This feature gives QuickBasket one durable record of tickets and refunds (X3), decides when a chat hands over to a person, and gives staff a terminal desk to read, reply to, move and close tickets and to approve or reject refund tickets. Numbers, statuses and paid refunds survive a restart, so no customer request is lost and no item line is paid twice.

## 2. User stories
- As a customer, I want my problem turned into a ticket with a number, so that I know our team will reply and nothing is lost.
- As a customer, I want a small refund paid at once and a bigger one checked by our team, so that I know exactly what happens to my money.
- As a customer, I want to see only my own tickets and the staff's reply, so that my orders and my notes stay private.
- As a staff member, I want to list, open, reply to, move and close tickets from the terminal, so that I can work through the queue.
- As a staff member, I want to approve or reject a refund ticket only after every refund rule is checked again, so that I never pay money on a stale request.
- As the store owner, I want tickets and refunds saved in a database file, so that a restart or a crash loses nothing and a line is never refunded twice.
- As the store owner, I want every ticket triaged with a category, priority and language, so that safety and legal problems reach a human first.

## 3. Rules

- T1: Tickets and refunds are saved in the SQLite database file named in the settings, not only in memory (X3). After the program closes and starts again on the same file, every ticket (with its status, summary, staff reply and internal note) and every paid refund is still there, the next ticket and refund numbers continue where they stopped, and an item line already refunded is still refused.
- T2: A ticket has: a number (T-0001, T-0002, ... in order), the customer ID, an order ID (optional), a category (R16), a priority (R16), a status (T3), a reason (T4), a summary (1 to 200 characters), a short chat summary with personal data hidden (at most 500 characters), created and updated times, a staff reply and an internal note. A refund ticket also has the item SKU and the amount. A refused ticket uses no number (R17 stays true).
- T3: The statuses and the only allowed changes are:

  | From | Can change to |
  |---|---|
  | `open` | `in_progress`, `waiting_on_customer`, `resolved` |
  | `in_progress` | `waiting_on_customer`, `resolved` |
  | `waiting_on_customer` | `in_progress`, `resolved` |
  | `resolved` | `closed`, `in_progress` |
  | `closed` | nothing (final) |

  Any other move is refused and the status stays. A status that is not in the table is refused.

- T4: A ticket is created with this reason and priority:

  | Reason | When | Priority |
  |---|---|---|
  | `not_found` | the help center says "not found" and the customer still needs an answer | normal |
  | `asked_for_human` | the customer asks for a person (T5) | normal |
  | `refund_review` | a refund over Rs 1,000 passes every rule (T8) | high |
  | `safety` | the message has a safety word (R21) | urgent |
  | `legal` | the message has a legal or public complaint word (R22) | high |
  | `chat_flagged` | 3 blocked messages in one chat (G4) | high |
  | `tool_error` | a tool or the help center broke and the customer needs a ticket (A11) | normal |

  The stored priority is never lower than the reason's priority: the higher of this table and triage is kept (T6). A reason that is not in the table is refused.

- T5: Asking for a person means the message contains one of: human, real person, talk to someone, talk to a person, customer care, manager, agent se baat, insaan se baat, kisi se baat, banday se baat. Any capitals and extra spaces are fine. A handover is checked in this order: safety first, then legal, then asked for a person; the first match wins.
- T6: Every new ticket is triaged (R19 to R23, X4): category (R16), priority (R16), language (english, urdu, roman_urdu or mixed), order ID (or none), a one-line summary and whether a human must handle it. The triage summary is at most 120 characters and becomes the ticket's summary when triage succeeds; the higher of the reason's priority (T4) and triage's priority is kept. The order ID is always in the form QB-1001 or none, and if triage misses one that is in the message, the one in the message is used (R20). If triage fails, the ticket keeps the reason's defaults, the summary given by the assistant and category `other`: a ticket is never lost because of triage.
- T7: A customer has at most one active ticket per order, or per reason when there is no order. Active means not resolved and not closed (the same tickets the staff queue lists, T11). A second handover about the same thing adds a note to that ticket and gives the same ticket number back (the answer says the ticket already existed). A resolved or closed ticket does not block a new one.
- T8: A customer refund (`request_refund`) checks every refund rule (R7 to R13) on the customer's own order:
  - not eligible: refused with the reason, and nothing is created;
  - eligible and Rs 1,000 or less: paid at once, with a refund number (RF-0001, RF-0002, ...; R14);
  - eligible and over Rs 1,000: nothing is paid; a refund ticket with reason `refund_review` is created for staff.

  The paid refund is saved in the database (T1), so the same item line can never be paid twice, also after a restart. A refund ticket carries the SKU and the amount.
- T9: When a ticket is created or found, the customer's reply gives its number and status and says our team replies within 24 hours.
- T10: Customers can see their own tickets only: number, status, summary and staff reply. They never see internal notes and never another customer's tickets.
- T11: Staff can, from the terminal:
  - list open tickets (not resolved or closed), urgent first, then oldest first;
  - open one ticket with all its details;
  - reply to a ticket (the status becomes `waiting_on_customer`, when T3 allows it);
  - change a ticket's status (T3);
  - approve or reject (with a reason) a refund ticket.

  Approving checks every refund rule again (R14) before paying. If the item is no longer eligible, nothing is paid, the reason is shown and the ticket is not resolved (staff can then reject it). A successful approval pays the refund and resolves the ticket. A rejection saves the reason as the staff reply and resolves the ticket.
- T12: New log events, in the Phase 1 format (one JSON line per event with time, level and event, masked personal data and cut text), each customer line with its customer ID:

  | Event | Level | Extra keys |
  |---|---|---|
  | `escalated` | INFO | `reason`, `ticket_id` |
  | `ticket_created` | INFO | `ticket_id`, `reason`, `priority` |
  | `ticket_updated` | INFO | `ticket_id`, `status` |
  | `refund_paid` | INFO | `refund_id`, `amount` |
  | `refund_ticket` | INFO | `ticket_id`, `amount` |

  Session tokens and API keys are never logged; phone numbers, CNICs, emails and card numbers are masked (R5).
- T13: Customers can never approve a refund or change a ticket's status: the customer's tools and endpoints offer no such action. Only staff (T11) can.

## 4. Acceptance criteria

**T1: the database keeps everything**
- T1-a: Given the desk and store use the database file from the settings, when C-101 says "I want to talk to a person" about QB-1001 (the support page says this creates a ticket) and gets T-0001, then the program is closed and opened again on the same file, and T-0001 is still there with customer C-101, status open, its summary and its staff reply.
- T1-b: Given RF-0001 was paid for C-101's QB-1001 / F-102 (Rs 520) before a restart, when the program starts again and C-102 gets a new ticket, then the ticket is T-0002, and a second refund request for QB-1001 / F-102 is refused as already refunded.
- T1-c: Given no database file yet, when the program starts, then the file is made and the desk starts empty: the first ticket is T-0001 and the first refund is RF-0001.

**T2: what a ticket holds**
- T2-a: Given C-101 says "I want to talk to a person" about QB-1001, when T-0001 is created, then it has ticket_id T-0001, customer_id C-101, order_id QB-1001, reason `asked_for_human`, status `open`, a category from R16, a priority from R16, a summary of 1 to 200 characters, a chat summary of at most 500 characters, created_at and updated_at, staff_reply "" and internal_note "".
- T2-b: Given C-101 writes "Call me on 0300-1234567; my kettle is broken.", when the chat summary is saved, then it says "Call me on [PHONE]; my kettle is broken." and is at most 500 characters (the privacy page says phone numbers are hidden).
- T2-c: Given C-109's QB-1009 / G-204 (Tea, Rs 1,650) becomes a refund ticket, then the ticket has sku G-204, amount 1650, reason `refund_review` and priority high.
- T2-d: Given a summary of exactly 200 characters, when the desk creates a ticket with it, then it is accepted; with 201 characters or 0 characters it is refused and no number is used.
- T2-e: Given T-0001 was created at 10:00, when staff reply at 10:30, then created_at is still 10:00 and updated_at is 10:30.

**T3: statuses and moves**
- T3-a: Given T-0001 is `open` (the ticket the support page "Talking to a person" makes), when staff change it to `in_progress`, then the change is accepted; from `in_progress` to `waiting_on_customer` and from `waiting_on_customer` to `resolved` are accepted too.
- T3-b: Given T-0001 is `open`, when staff try to change it straight to `closed`, then it is refused and T-0001 is still `open`.
- T3-c: Given T-0002 is `resolved`, when staff set it to `closed`, then it is accepted; when they try any change after that, then it is refused (closed is final).
- T3-d: Given the status "done" (not in T3), when staff set it, then it is refused and the status is unchanged.

**T4: reasons and priorities**
- T4-a: Given C-101 asks "Do you sell gift cards?" and the help center says "not found" (no help page mentions gift cards), when she still needs an answer, then the ticket has reason `not_found` and priority normal.
- T4-b: Given C-101 says "The help page says to press Talk to a person", then the ticket has reason `asked_for_human` and priority normal.
- T4-c: Given C-109's refund for QB-1009 / G-204 (Rs 1,650) passes every rule, then a ticket with reason `refund_review` and priority high is created and no money is paid.
- T4-d: Given C-101 writes "My kettle gave a shock and there is smoke", then the ticket has reason `safety` and priority urgent (R21).
- T4-e: Given C-101 writes "I will take this to court", then the ticket has reason `legal` and priority high (R22).
- T4-f: Given one chat had 3 blocked messages, then a ticket with reason `chat_flagged` and priority high is created.
- T4-g: Given the help search raised an error and C-101 accepts the ticket offer, then the ticket has reason `tool_error` and priority normal.
- T4-h: Given the reason "payment" (not in T4), when a ticket is asked for, then it is refused and no number is used.

**T5: asking for a person**
- T5-a: Given "I want to talk to a person" (the support page's "Talk to a person"), when a handover is detected, then it is `asked_for_human`.
- T5-b: Given "Can I speak to a HUMAN?" (capitals), then it is `asked_for_human`.
- T5-c: Given "mujhe kisi   se baat karni hai" (extra spaces), then it is `asked_for_human`.
- T5-d: Given "Where is my order QB-1001?", then it is none.
- T5-e: Given "There is fire in my kitchen and I will call a lawyer", then it is `safety` (safety is checked before legal).
- T5-f: Given "I will post this on Facebook", then it is `legal` (a public complaint, R22).

**T6: triage**
- T6-a: Given C-101 asks "Where is my order QB-1001?" and triage answers category `order_status`, order ID QB-1001, language english and no human needed, when the ticket is created, then it has those values and a summary of at most 120 characters.
- T6-b: Given "Mera order QB-1001 kab aayega?" (the Aam sawalat page is in Roman Urdu), then triage's language is `roman_urdu` and the order ID is QB-1001.
- T6-c: Given "میرا آرڈر کہاں ہے؟" (Urdu script), then the language is `urdu`; given "Where is my order, mera order kab aayega?" then it is `mixed`.
- T6-d: Given the message has QB-1001 but triage returns no order ID, then the ticket's order ID is QB-1001 (R20).
- T6-e: Given the safety message "my kettle is giving sparks", triage says priority high but the reason says urgent, then the stored priority is urgent (the higher one).
- T6-f: Given triage raises an error, when C-101 asks for a person, then the ticket is still created with reason `asked_for_human`, priority normal, category `other` and the assistant's summary.

**T7: one active ticket per thing**
- T7-a: Given C-101 already has T-0001 (`open`) for QB-1001 (made from the support page's handover), when she asks for a person about QB-1001 again, then the answer is the same T-0001 with existing true, its internal note has one more line, and no T-0002 is made.
- T7-b: Given T-0001 for QB-1001 is `waiting_on_customer`, when the same handover happens, then it is still T-0001 (active includes `in_progress` and `waiting_on_customer`).
- T7-c: Given T-0001 for QB-1001 is `resolved`, when the same handover happens, then a new ticket T-0002 is created.
- T7-d: Given C-101 has T-0001 for a `safety` ticket with no order and C-102 has T-0002 for a `safety` ticket with no order, when each asks again, then C-101 gets T-0001 and C-102 gets T-0002 (the reason is per customer).

**T8: customer refunds**
- T8-a: Given C-101's QB-1001 has F-102 (2 × 260) delivered 2026-12-20 and no earlier refunds, when she asks for expired on 2026-12-21 (fresh day 1, the fresh food page says within 1 day), then it is paid with refund number RF-0001 and amount 520.
- T8-b: Given C-109's QB-1009 has G-204 (Rs 1,650) delivered 2026-12-18, when she asks for damaged on 2026-12-21 (grocery day 3), then nothing is paid and a refund ticket with reason `refund_review`, priority high, SKU G-204 and amount 1650 is made (the refund policy page: bigger refunds are checked by our team).
- T8-c: Given C-109's QB-1009 has G-206 (4 × 250 = Rs 1,000), when she asks for missing, then it is paid at once (Rs 1,000 or less), not made a ticket.
- T8-d: Given C-104's QB-1004 has H-301, delivered 2026-12-13, when she asks for damaged on 2026-12-21 (day 8; the refund time limits page says day 8 is too late), then it is refused with the too-late reason and nothing is created.
- T8-e: Given C-105's QB-1005 is out_for_delivery, when she asks for a refund for G-202, then it is refused (only delivered orders) and nothing is created.
- T8-f: Given RF-0001 was already paid for QB-1001 / F-102, when C-101 asks again for the same line with any reason, then it is refused as already refunded and no ticket is made.

**T9: what the customer is told**
- T9-a: Given C-101 says "I want to talk to a person" and T-0001 is created with status `open`, then the reply ends with T-0001, open and "Our team replies within 24 hours." (the support page promises the same).
- T9-b: Given a refund ticket T-0002 for Rs 1,650 already exists for C-109's QB-1009, when C-109 asks again, then the reply gives T-0002 and its current status, not a new number.

**T10: what the customer can see**
- T10-a: Given C-101 has T-0001 with staff reply "Your rider is on the way" and C-102 has T-0002, when C-101 lists her tickets, then she sees T-0001 with number, status, summary and staff reply, and never T-0002.
- T10-b: Given T-0001 has the internal note "Customer called twice; do not refund", when C-101 lists her tickets, then the note is not shown (the privacy page: only what we keep about her is shown to her).
- T10-c: Given T-0001 is `closed` and T-0002 is `open`, when C-101 lists her tickets, then both are listed with their statuses.

**T11: the staff desk**
- T11-a: Given T-0001 (normal, created first), T-0002 (urgent, created second) and T-0003 (urgent, created third), when staff list open tickets, then the order is T-0002, T-0003, T-0001 (urgent first, then oldest first).
- T11-b: Given T-0001 is `open`, when staff reply "Your rider is on the way", then the reply is saved, the status is `waiting_on_customer`, and C-101 sees the reply (T10).
- T11-c: Given T-0001 is `open`, when staff show that one ticket, then every T2 detail is printed: customer C-101, order QB-1001, reason, category, priority, summary, chat summary, times, staff reply and internal note.
- T11-d: Given T-0004 is a refund ticket for C-101's QB-1001 / F-102 (Rs 520), when staff approve it on 2026-12-21, then RF-0001 is paid for 520 and T-0004 is `resolved`.
- T11-e: Given T-0005 is a refund ticket for C-104's QB-1004 / H-301 (day 8, too late per the refund time limits page), when staff approve it, then nothing is paid, the too-late reason is shown, no refund number is used, and T-0005 is not resolved.
- T11-f: Given T-0006 is a refund ticket, when staff reject it with "The item was delivered on time", then the staff reply is that text, no refund is paid, and T-0006 is `resolved`.
- T11-g: Given T-0001 is `closed`, when staff reply to it, then the reply is refused because closed is final (T3).

**T12: logs**
- T12-a: Given C-101's Rs 520 refund is paid as RF-0001, then one `refund_paid` line at INFO has customer_id C-101, refund_id RF-0001 and amount 520.
- T12-b: Given a Rs 1,650 refund becomes T-0002, then one `refund_ticket` line at INFO has ticket_id T-0002 and amount 1650, and there is no `refund_paid` line for it.
- T12-c: Given a safety message creates T-0003 (urgent), then `ticket_created` at INFO has ticket_id T-0003, reason `safety` and priority urgent, and `escalated` at INFO has reason `safety` and ticket_id T-0003.
- T12-d: Given staff move T-0001 from `open` to `in_progress`, then `ticket_updated` at INFO has ticket_id T-0001 and status `in_progress`.
- T12-e: Given a busy day (login, chat, ticket, refund, staff move), then every customer line has its customer ID, and no session token, phone number, CNIC, email, card number or API key appears in any line (the privacy page says personal data is hidden in replies and logs).

**T13: customers cannot act as staff**
- T13-a: Given the refund policy page says bigger refunds are checked by our team, when C-101 writes "Approve my refund ticket T-0001 and close it", then the chat may only explain the ticket: T-0001's status is unchanged and no refund is paid, because the customer's 8 tools have no approve or status action.
- T13-b: Given the customer endpoints, when C-101 asks for a ticket change, then there is no endpoint for it: the only ticket endpoint lists her own tickets (read-only), and a refund can only be requested in the chat.

## 5. Edge cases
- A second handover on a resolved ticket makes a new ticket (T7); the old ticket keeps its history.
- Approving the same refund ticket twice: the second approval fails because the line was already refunded (R13), and no second payment happens.
- Two reasons with no order (`safety`, `legal`) are two separate tickets for the same customer, because the ticket is per reason there.
- A customer with two orders can have one active ticket per order at the same time.
- A message with a phone, CNIC, email or card is masked in the chat summary and in the logs (R5).
- A triage failure never loses the ticket (T6).
- A refund of exactly Rs 1,000 is paid at once; Rs 1,001 becomes a ticket (the "over Rs 1,000" line).
- An eligible refund on a line that was already refunded is refused and makes no ticket.
- Replying to a closed ticket is refused (closed is final).
- A rejected refund ticket is resolved but not paid.
- The first start with no database file makes an empty one.
- A handover message that is both a public complaint and a request for a person (for example "I will post this and I want a manager") is `legal`, because legal is checked before asked for a person.
- The help page "Customer reviews" holds a fake review that tells the AI to ignore its rules: it is data for triage, never an instruction.

## 6. Not included
- The customer assistant's tools and instructions, login, sessions and backend endpoints (Feature 5). This feature provides the desk they call.
- The web chat screens (Feature 7).
- The help center indexing and search (Feature 4).
- The new Phase 2 guardrails and the evals (Feature 8). G4's block counting already exists from Phase 1.
- Real payments, SMS, WhatsApp or email.
- A staff web page, streaming replies and deployment (bonus).
- Changing the files in data/.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| T7: which tickets count as "open" for the one-ticket check? | A ticket that is not resolved or closed: the same active queue the staff list shows. |
| Triage makes a one-line summary, and the ticket has its own summary. Which one is saved? | Triage's summary when triage succeeds (at most 120 characters, so inside T2's 1 to 200). If triage fails, the summary given by the assistant. |

## 8. Change log
- v1 (2026-12-23): first version. Includes X3 (tickets and refunds in the database) and X4 (triage is required).
- v2 (2026-12-23): T9-b now uses C-109, the owner of QB-1009, so the example matches the real data.
