# Plan: Customer web chat

- Spec: specs/07-web-chat/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Build the customer web chat as three static files (`web/index.html`, `web/app.js`, `web/styles.css`) served by the existing FastAPI backend at `/`, so the page and the API share one origin and no CORS setup is needed (TECH-REQUIREMENTS-PHASE-2, FRONTEND_ORIGIN note). The page calls only the Feature 5 endpoints: `/api/login`, `/api/chat`, `/api/tickets` and `/api/logout`. It holds no key and never calls Gemini or the vector database.

Work rule by rule in the brief's order W1 to W8. Each slice writes its tests first, exactly one test per acceptance criterion, named `test_W1a_...` after the criterion, in `tests/test_web.py`. The tests use FastAPI's `TestClient(create_app(...fakes...))` from Features 5 and 6 and read the served page and its files; no test needs `.env`, Gemini, Qdrant or the network.

The chat is client-side JavaScript, so pytest cannot press a real button. Each test checks the page contract (the served elements, the request targets, the state changes the script makes) and the backend answer the page depends on. The visual result is also checked by hand at 375 × 667 (see Risks). Phase 1, Feature 5 and Feature 6 behaviour stays intact: `copilot/api.py` only adds the static page, no API contract changes.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| web/index.html | new | The login view, the chat view and the My tickets view, with an id for every control |
| web/app.js | new | Calls the 4 backend endpoints, renders replies, sources and tickets, keeps the busy state, starts a new chat, logs out |
| web/styles.css | new | Phone-first layout, wrapping text, no sideways scrolling |
| copilot/api.py | changed | `create_app` also serves the web page and its files at `/`; no new API endpoint |
| tests/test_web.py | new | The 28 tests, one per acceptance criterion |
| tests/fakes.py | unchanged | Reuses Feature 5's fake model, fake search and fake desk |
| data/ | unchanged | Read only |

## 3. Data
Nothing new is stored on the server. The page keeps two small things in the browser:
```
session (sessionStorage) = {"token": "…", "customer_id": "C-101", "name": "Ayesha Siddiqui"}
conversation = [{"role": "customer", "text": "What is the delivery fee?"},
                {"role": "assistant", "text": "The delivery fee is Rs 150 per order.",
                 "sources": ["Delivery times and fees › Delivery fee"], "ticket": null}]
```
A ticket in a reply is only `{"ticket_id": "T-0001", "status": "open"}`. The My tickets view shows `{"ticket_id", "status", "summary", "staff_reply"}` from `/api/tickets`. The token is never written into the page source, a log or a reply, and Log out removes the session.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `login(customerId, last4)` | the two form fields | opens the chat on 200; shows the backend message on 401; shows the lock note and disables the button on 429 | W1 |
| `setBusy(on)` | true or false | disables Send and Talk, shows or hides "typing…" | W2, W6 |
| `sendMessage(text)` | the message | posts to `/api/chat`, adds the customer line, then the answer | W2 |
| `renderAnswer(answer)` | `{reply, sources, ticket}` | the answer text, its source line and its ticket line | W3, W4 |
| `renderSources(sources)` | list of strings | one line per source, each once, in order; nothing when empty | W3 |
| `renderTicket(ticket)` | `{ticket_id, status}` or null | "T-0001 · open"; the 24-hour sentence is not added twice | W4 |
| `loadTickets()` | none | fills the My tickets view from `/api/tickets`; an empty state when there are none | W5 |
| `talkToPerson()` | none | sends the handover message, disables the button while it runs, shows the returned ticket | W6 |
| `newChat()` | none | a new chat id and an empty conversation | W7 |
| `logout()` | none | clears the session and returns to the login view | W7 |
| `isStale(requestId)` | a request id | true after New chat or Log out, so a late answer is dropped | W7 |
| `create_app(...)` | settings or fakes | The same app as Feature 5, now also serving `/` and the web files | W8 |

## 5. Screens
- **Login screen:** the QuickBasket name, "Customer ID" (for example C-101), "Last 4 digits of your phone", a Log in button, and one message line for a wrong login or a lock.
- **Chat screen:** a header with the customer's name and the buttons "My tickets", "New chat" and "Log out"; the conversation; a message box; Send; "Talk to a person". While the assistant works, Send and Talk are disabled and "typing…" shows. Under each answer: its sources ("Refund policy › How refunds are paid") and, when a ticket was made, "T-0001 · open" with the 24-hour line.
- **My tickets view:** one row per ticket with number, status, summary and the staff reply; "You have no tickets yet." when the list is empty.
- **Phone:** at 375 × 667 everything is reachable, the text wraps, and there is no sideways scrolling.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| test_W1a_login_opens_chat | W1-a | tests/test_web.py |
| test_W1b_same_message_for_wrong_id_and_digits | W1-b | tests/test_web.py |
| test_W1c_lock_message_after_five_tries | W1-c | tests/test_web.py |
| test_W1d_login_trims_and_ignores_case | W1-d | tests/test_web.py |
| test_W2a_send_disabled_and_typing_while_working | W2-a | tests/test_web.py |
| test_W2b_answer_clears_typing_and_enables_send | W2-b | tests/test_web.py |
| test_W2c_no_double_send | W2-c | tests/test_web.py |
| test_W3a_source_under_refund_answer | W3-a | tests/test_web.py |
| test_W3b_two_sources_once_in_order | W3-b | tests/test_web.py |
| test_W3c_no_source_line_without_help_search | W3-c | tests/test_web.py |
| test_W4a_ticket_number_status_and_24_hours | W4-a | tests/test_web.py |
| test_W4b_existing_ticket_shows_current_status | W4-b | tests/test_web.py |
| test_W4c_refund_ticket_shows_no_refund_number | W4-c | tests/test_web.py |
| test_W5a_only_my_tickets_with_staff_reply | W5-a | tests/test_web.py |
| test_W5b_internal_note_is_hidden | W5-b | tests/test_web.py |
| test_W5c_empty_ticket_list | W5-c | tests/test_web.py |
| test_W5d_all_my_tickets_any_status | W5-d | tests/test_web.py |
| test_W6a_talk_to_person_creates_asked_for_human | W6-a | tests/test_web.py |
| test_W6b_talk_to_person_reuses_the_active_ticket | W6-b | tests/test_web.py |
| test_W6c_talk_to_person_button_is_disabled_while_running | W6-c | tests/test_web.py |
| test_W7a_new_chat_forgets_the_old_one | W7-a | tests/test_web.py |
| test_W7b_logout_forgets_the_session | W7-b | tests/test_web.py |
| test_W7c_back_after_logout_stays_logged_out | W7-c | tests/test_web.py |
| test_W7d_new_login_starts_a_fresh_chat | W7-d | tests/test_web.py |
| test_W8a_no_secrets_and_only_the_backend | W8-a | tests/test_web.py |
| test_W8b_no_password_pin_cnic_or_card_field | W8-b | tests/test_web.py |
| test_W8c_phone_screen_has_every_control | W8-c | tests/test_web.py |
| test_W8d_long_source_wraps_on_a_phone | W8-d | tests/test_web.py |

All 28 acceptance criteria have exactly one test, all in `tests/test_web.py`.

## 7. Risks
- **No browser automation:** pytest cannot click a real button, and no browser test tool is installed. Without the client's OK I will not add one (for example Playwright). The tests check the served page contract and the API answers; the visual states (typing, disabled buttons, phone layout) are checked by hand at 375 × 667. Ask the client before adding a browser test tool.
- **Static page vs. separate origin:** serving the page from FastAPI avoids CORS. If the client wants the web chat on its own address, `FRONTEND_ORIGIN` must be set and W8's request check follows it.
- **Secrets:** keys stay in `.env`. A test reads every file in `web/` and fails on a key-like value, so a copied key cannot slip in.
- **Late answers:** a slow reply can arrive after New chat or Log out. The request id check drops it; a test pins that.
- **Double send:** Send is disabled before the request, not after the answer, so a quick second press cannot send twice.
- **The 24-hour line:** the backend already ends the reply with it (T9). The page shows the reply as it is and must not add a second sentence.
- **W1-c lock (G16):** the real lock belongs to Feature 8. Until then the page only handles a 429 politely; the full lock is tested with Feature 8.
- **Long Urdu or Roman Urdu text:** CSS wrapping (`overflow-wrap`) is used and checked by hand, because pytest cannot measure the rendered width.
- **Ticket duplication:** the UI does not decide; the backend's one-active-ticket rule (T7) does, and the page shows the returned number.
- **Logout with a request in flight:** the token is cleared and the late answer is dropped; no request is sent with the dead token.
