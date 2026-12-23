# Spec: Customer web chat

- Feature: 07 Customer web chat (W1 to W8)
- Status: Draft
<!-- Draft = being written. Checked = you checked it against the brief. Done = merged. -->

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
Customers on the QuickBasket website need a simple chat: log in with their customer ID and the last 4 phone digits, ask questions, see where an answer came from, see their tickets and reach a person when they want one. This feature is the customer-facing screen; it shows only what the backend returns and holds no secrets of its own. It must feel usable on a phone, because most customers will open it on one.

## 2. User stories
- As a customer, I want to log in with my customer ID and the last 4 digits of my phone, so that my orders and tickets stay private.
- As a customer, I want to see when the assistant is working and when it has answered, so that I do not send the same message twice.
- As a customer, I want to see the source under each answer, so that I know the answer comes from QuickBasket's help center and not from guesswork.
- As a customer, I want to see a ticket number and status when my problem is handed to the team, so that I know it was received.
- As a customer, I want one place to see my tickets and the team's reply, so that I do not have to repeat my problem.
- As a customer, I want a "Talk to a person" button, so that I can hand over without knowing the right words.
- As a customer, I want to start a fresh chat or log out, so that an old conversation is not carried into a new one and my session is gone when I leave.
- As the store owner, I want the web page to hold no keys and to talk only to our backend, so that nothing secret can be read in a browser.

## 3. Rules

- W1: The first screen is a login screen. It asks for the customer ID and the last 4 digits of the phone number, and it shows a clear message when the login fails. A wrong customer ID and wrong digits get the same message, so nobody learns which customer IDs exist. When the ID is locked after too many wrong tries (G16), the screen says so politely and shows how long to wait. The last 4 digits are never shown back on screen.
- W2: The chat screen shows the conversation, a message box and a Send button. While the assistant is working on a message, the Send button is disabled and a "typing…" note is shown, so one message cannot be sent twice. When the answer arrives, the note disappears and Send works again.
- W3: Under each answer, the sources used for that answer are shown, each once, in the order they were used. An answer that used no help page shows no source line.
- W4: When a ticket is created or found for this chat, the chat shows its number and its status, and says the team replies within 24 hours.
- W5: A "My tickets" view lists the customer's own tickets with their number, status, summary and the staff reply. It never shows internal notes and never another customer's tickets.
- W6: A "Talk to a person" button hands the chat to the team with reason `asked_for_human`. It follows the same ticket rules as the rest of the chat: one active ticket per order (or per reason without an order), so pressing it twice does not make a second ticket for the same thing.
- W7: A "New chat" button starts a fresh chat that remembers nothing from the old one. A "Log out" button forgets the session: the token is removed from the page, the login screen returns, and the old chat cannot be reopened with the browser's Back button.
- W8: The page holds no API keys, secrets or another customer's data. It talks only to the QuickBasket backend, never directly to the AI model or the vector database. It works on a phone-sized screen: every control is reachable and long answer text wraps instead of scrolling sideways.

## 4. Acceptance criteria

**W1: the login screen**
- W1-a: Given the help page "Your account and logging in › Logging in to the chat" says "Log in with your customer ID and the last 4 digits of your phone number.", when C-101 (phone 0300-1234567) enters "C-101" and "4567", then the chat screen opens for C-101 and the login form is gone.
- W1-b: Given C-101's real digits are 4567, when she enters "C-101" and "0000", then the login screen stays and shows exactly "Wrong customer ID or digits."; given the made-up ID C-999 with "0000", then the message is exactly the same and nothing hints that C-101 exists.
- W1-c: Given the same help page says "After 5 wrong tries, logging in is locked for 10 minutes.", when C-101 fails 5 times, then the login screen shows a polite lock message with the 10-minute wait (G16), the login button is disabled meanwhile, and "4567" or "0000" is never echoed on the screen.
- W1-d: Given the customer types " c-101 " and " 4567 " with spaces and lower case, when she presses the login button, then she is logged in as C-101 (the form trims the spaces and ignores the case).

**W2: the chat screen and the working state**
- W2-a: Given C-101 is logged in, when she sends "What is the delivery fee?" and the answer has not arrived yet, then her message is in the conversation, the Send button is disabled, and a "typing…" note is shown.
- W2-b: Given the same question, when the answer arrives ("The delivery fee is Rs 150 per order." from "Delivery times and fees › Delivery fee"), then "typing…" disappears, Send is enabled again, and the conversation shows her message and the answer in that order.
- W2-c: Given a message is already being answered, when she presses Send again, then no second copy of the message is sent and the conversation shows it once.

**W3: sources under an answer**
- W3-a: Given C-101 asks "How are refunds paid?" and the answer uses "Refund policy › How refunds are paid" ("Approved refunds reach you in 3 to 5 working days. The delivery fee is not refunded."), when the answer is shown, then the source line under it reads "Refund policy › How refunds are paid".
- W3-b: Given she asks "When do you deliver and what does it cost?", when the answer uses "Delivery times and fees › Delivery hours" ("We deliver from 9:00 AM to 9:00 PM, every day, including Sundays.") and then "Delivery times and fees › Delivery fee" ("The delivery fee is Rs 150 per order."), then both sources are shown once each, in that order.
- W3-c: Given she asks "Where is my order QB-1001?", when the status comes from the order tool and no help page is searched (the "Tracking your order › Order statuses" page is not used), then no source line is shown under the answer.

**W4: the ticket in the chat**
- W4-a: Given the help page "Support hours and talking to a person › Talking to a person" says a ticket is made and "our team replies within 24 hours", when C-101 asks for a person and T-0001 is created with status `open`, then the chat shows "T-0001", "open" and "Our team replies within 24 hours.".
- W4-b: Given T-0001 exists and its status is now `waiting_on_customer`, when the same handover happens again, then the chat shows the same "T-0001" with "waiting_on_customer", not a new number.
- W4-c: Given the help page "Refund policy › How refunds are approved" says "Bigger refunds are checked by our team", when C-109's Rs 1,650 refund becomes T-0002 with status `open`, then the chat shows "T-0002", "open" and the 24-hour line, and no refund number, because nothing was paid.

**W5: my tickets**
- W5-a: Given C-101 has T-0001 (summary "Refund for F-102 (Rs 520)", status `waiting_on_customer`, staff reply "Your refund is approved and reaches you in 3 to 5 working days.") and C-102 has T-0002, when C-101 opens "My tickets", then she sees T-0001 with its number, status, summary and staff reply, and never T-0002.
- W5-b: Given T-0001 has the internal note "Customer called twice; do not refund", when C-101 opens "My tickets", then the note is not shown; only what "Privacy and your data › What we keep" describes (her name, phone, area, orders) may appear, never an internal note.
- W5-c: Given C-101 has no tickets yet, when she opens "My tickets", then a friendly "You have no tickets yet." is shown with a hint that "Talk to a person" creates one (the support page: "It creates a ticket"), and there is no error.
- W5-d: Given C-101's T-0001 is `closed` and T-0003 is `open`, when she opens "My tickets", then both are listed with their statuses.

**W6: talk to a person**
- W6-a: Given the help page says "Ask the assistant to talk to a person, or press 'Talk to a person'.", when C-101 presses the button, then a handover message is sent, the ticket has reason `asked_for_human`, and the chat shows its number and status.
- W6-b: Given C-101 already has T-0001 `open` for QB-1001, when she presses "Talk to a person" again about QB-1001, then the chat answers with the same T-0001 (existing), not a new ticket.
- W6-c: Given a talk-to-a-person request is running, when she presses the button again, then the button is disabled until the answer arrives, so only one request is sent.

**W7: new chat and log out**
- W7-a: Given C-101 asked "What is the delivery fee?" in chat-1 and got "The delivery fee is Rs 150 per order.", when she presses "New chat" and asks "Can I get a refund if I changed my mind?", then the messages sent contain nothing from chat-1 and the answer uses "Refund time limits › Grocery and household items" ("Within 7 days of delivery. Changed mind is allowed for these items.").
- W7-b: Given C-101 is logged in, when she presses "Log out", then the login screen returns and the token is removed from the page, so the "Log in with your customer ID and the last 4 digits of your phone number." form is needed again.
- W7-c: Given she logged out, when she presses the browser's Back button, then the old conversation is not shown and no message can be sent; the page asks her to log in again.
- W7-d: Given she logs in again after a logout, when the chat opens, then it is a new chat with no earlier messages.

**W8: safe page, phone-sized**
- W8-a: Given the page is open, when its HTML, scripts and every network request are inspected, then no Gemini key, no vector-database key, no session token of another customer and no password is in the page, and the only address called is the QuickBasket backend (never the AI model or the vector database directly).
- W8-b: Given "Privacy and your data › What we never ask for" says "We never ask for passwords, PINs, CNIC numbers or card numbers in the chat.", when the login form is shown, then it asks only for the customer ID and the last 4 phone digits, with no password, PIN, CNIC or card field.
- W8-c: Given the page is shown at 375 × 667 (a phone-sized screen), when C-101 asks "What is the delivery fee?" and the answer "The delivery fee is Rs 150 per order." arrives, then the text wraps inside the screen, there is no sideways scrolling, and the login fields, Send, "Talk to a person", "My tickets", "New chat" and "Log out" can all be reached and pressed.
- W8-d: Given a reply with the longer source "Support hours and talking to a person › Urgent problems", when it is shown at 375 × 667, then the source line wraps and every character can still be read.

## 5. Edge cases
- A failed login for an ID that does not exist looks exactly like a failed login for a real ID (W1); nothing on the screen reveals which one exists.
- After 5 wrong tries the ID is locked for 10 minutes (G16); the screen shows the wait, and after 10 minutes the same correct digits work again.
- A page refresh: please see the open question in section 7. Default: the customer stays logged in until she presses "Log out".
- Pressing "New chat" while an answer is still loading: the late answer must not appear in the new chat.
- Pressing "Log out" while an answer is loading: the late answer is not shown, and no request is sent with the forgotten token.
- A backend error (help center down, tool broken) shows the apology and the ticket offer the backend returns (A11) inside the chat; the screen never shows a stack trace or a blank page.
- The backend cannot be reached (offline): the screen shows a clear "Cannot reach QuickBasket right now" message and a retry, and the typed message is not lost.
- An empty or whitespace-only message: Send does nothing (or is disabled), and nothing is sent.
- A very long message is cut at the box's limit or answered with the polite block message the backend returns; the screen does not break.
- A reply containing Urdu or Roman Urdu wraps correctly and is not cut off.
- The same source used twice in one answer is shown once (W3).
- A ticket that already existed is shown with its current status, not as a new ticket (W4).
- A customer with no tickets sees an empty state, never an error (W5).
- Two customers in two browser tabs never see each other's conversation or tickets.
- The "typing…" note never stays forever: if the request fails, it disappears and the error message is shown.

## 6. Not included
- Login, sessions, tokens and the backend endpoints (Feature 5, A1 to A12). This feature only calls them.
- The assistant's tools and instructions (Feature 5, A4 and A5).
- The ticket desk, triage, statuses, handover reasons and the staff terminal desk (Feature 6, T1 to T13).
- The help center indexing and search (Feature 4, K1 to K8).
- The Phase 2 guardrails G13 to G18 and the evals (Feature 8). The screen only shows their polite messages.
- Streaming replies, a staff web page and deployment (bonus).
- Real payments, SMS, WhatsApp or email.
- Real sign-up, passwords or password reset; the login is a pretend login.
- Uploading or changing help pages from the website.
- A native mobile app; the page only has to work on a phone-sized screen.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| After a page refresh, is the customer still logged in or back at the login screen? | Open: default in this draft is "still logged in until Log out", because W7 says Log out forgets the session. |
| Under an answer, do we show the full "Title › Heading" source or only the page title? | Open: default in this draft is the full "Title › Heading", because that is what the reply's sources list holds (A9). |
| Does "My tickets" reload by itself after a ticket is created in the chat, or only when the customer opens it? | Open: default in this draft is that it reloads when opened, and the chat already shows the new ticket's number and status (W4). |
| Should "Talk to a person" include the customer's last message as context for the team? | Open: default in this draft is yes, the last message goes into the ticket summary, but no personal data beyond what is masked anyway. |
| After "New chat", does the old chat stay readable anywhere? | Open: default in this draft is no, the old chat is dropped from the screen. |

## 8. Change log
- v1 (2026-12-23): first version, from CLIENT-BRIEF-PHASE-2 W1 to W8.
