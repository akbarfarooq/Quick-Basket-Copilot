# Tasks: Customer web chat

- Plan: specs/07-web-chat/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] 1 (W1): Write tests W1-a and W1-b (a good login opens the chat; a wrong ID and wrong digits get the same message) | Files: tests/test_web.py | Done when: the 2 tests run and fail.
- [ ] 2 (W1, W8): Build the served page shell and the login view: customer ID, last 4 digits, Log in, one message line; serve it from the backend at `/` | Files: web/index.html, web/styles.css, copilot/api.py | Done when: W1-a and W1-b pass.
- [ ] 3 (W1): Write tests W1-c and W1-d (the 429 lock note with the button disabled; spaces and lower case are trimmed) | Files: tests/test_web.py | Done when: the 2 tests run and fail.
- [ ] 4 (W1): Build the login handling: trim and uppercase, show the backend's message, handle 401 and 429, disable the button while it runs | Files: web/app.js | Done when: W1-c and W1-d pass.
- [ ] 5 (W2): Write tests W2-a, W2-b and W2-c (typing and disabled Send while working; the answer clears them; no double send) | Files: tests/test_web.py | Done when: the 3 tests run and fail.
- [ ] 6 (W2): Build the chat view and `setBusy`: conversation, message box, Send, "typing…", one send per press | Files: web/index.html, web/app.js, web/styles.css | Done when: W2-a to W2-c pass.
- [ ] 7 (W3): Write tests W3-a, W3-b and W3-c (one source under the refund answer; two sources once each in order; no source line without a help search) | Files: tests/test_web.py | Done when: the 3 tests run and fail.
- [ ] 8 (W3): Build the source line under each answer: full "Title › Heading", each once, in order, nothing when empty | Files: web/app.js, web/styles.css | Done when: W3-a to W3-c pass.
- [ ] 9 (W4): Write tests W4-a, W4-b and W4-c (number, status and the 24-hour line; an existing ticket's current status; a refund ticket shows no refund number) | Files: tests/test_web.py | Done when: the 3 tests run and fail.
- [ ] 10 (W4): Build the ticket line in the chat: number, status, and the 24-hour sentence only once | Files: web/app.js | Done when: W4-a to W4-c pass.
- [ ] 11 (W5): Write tests W5-a to W5-d (only my tickets with the staff reply; no internal note; the empty state; every status) | Files: tests/test_web.py | Done when: the 4 tests run and fail.
- [ ] 12 (W5): Build the My tickets view from `/api/tickets`: number, status, summary, staff reply, empty state | Files: web/index.html, web/app.js | Done when: W5-a to W5-d pass.
- [ ] 13 (W6): Write tests W6-a, W6-b and W6-c (Talk to a person makes an `asked_for_human` ticket; it reuses the active ticket; the button is disabled while running) | Files: tests/test_web.py | Done when: the 3 tests run and fail.
- [ ] 14 (W6): Build the Talk to a person button: send the handover message, disable while it runs, show the returned ticket | Files: web/index.html, web/app.js | Done when: W6-a to W6-c pass.
- [ ] 15 (W7): Write tests W7-a to W7-d (New chat forgets the old chat; Log out forgets the session; Back does not reopen it; a new login starts fresh) | Files: tests/test_web.py | Done when: the 4 tests run and fail.
- [ ] 16 (W7): Build New chat and Log out: new chat id, empty conversation, clear the session, return to login, drop late answers | Files: web/app.js | Done when: W7-a to W7-d pass.
- [ ] 17 (W8): Write tests W8-a to W8-d (no secrets and only backend calls; no password/PIN/CNIC/card field; every control on a phone; a long source wraps) | Files: tests/test_web.py | Done when: the 4 tests run and fail.
- [ ] 18 (W8): Finish the safe phone layout: no key in `web/`, only `/api/...` calls, no secret fields, phone-sized CSS with wrapping | Files: web/index.html, web/app.js, web/styles.css | Done when: W8-a to W8-d pass.
- [ ] Last: run `uv run pytest`, check the page by hand at 375 × 667, set the spec status to Done | Done when: all tests are green and the hand check passes.

All 28 acceptance criteria are covered exactly once: W1-a to W1-d, W2-a to W2-c, W3-a to W3-c, W4-a to W4-c, W5-a to W5-d, W6-a to W6-c, W7-a to W7-d and W8-a to W8-d, each with one test in `tests/test_web.py`. Every task writes its tests before its code, and each task is sized for 30 minutes or less.
