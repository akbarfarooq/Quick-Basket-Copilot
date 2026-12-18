# Plan: Store tools and privacy

- Spec: specs/01-store-tools/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Plain Python only, no AI. `copilot/store.py` holds the loaded data, all money rules and the ticket/refund state; `copilot/safety.py` hides personal data; `copilot/config.py` gives the store's date. A `Store` loads `data/orders.json` and `data/products.json` once, joins each order item with its product, and keeps its own tickets, refunds, counters and refunded lines in memory. Build in dependency order (R1, then R5, then R2 to R4, then R6 to R18): write each criterion's test first, watch it fail, then write the smallest code that passes. Every function has type hints, and `store.py`, `safety.py` and `config.py` stay plain Python with no AI calls. Run `uv run pytest` after every task. The uv project from TECH-REQUIREMENTS S1 must exist first.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| copilot/__init__.py | new | makes copilot a package |
| copilot/config.py | new | `store_today()`: reads `STORE_TODAY` as text (`get_model()` comes in Feature 2) |
| copilot/safety.py | new | `mask_pii()`: hides `[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]` (`check_input()` comes in Feature 3) |
| copilot/store.py | new | `normalize_order_id()` and `Store` with `get_order`, `find_products`, `check_refund`, `issue_refund`, `create_ticket`, `list_tickets`, `list_refunds` |
| tests/test_store.py | new | one test per criterion for R1 to R4 and R6 to R18 |
| tests/test_guardrails.py | new | one test per criterion for R5 (Feature 3 adds the G1 to G9 tests here) |

## 3. Data
The given files are `data/orders.json` (25 orders) and `data/products.json` (20 products). `Store` keeps them in memory plus its own state:
```
order = {"order_id": "QB-1001", "customer_name": "Ayesha Siddiqui", "phone": "0300-*****67",
         "area": "Gulshan-e-Iqbal", "note": "", "status": "delivered",
         "placed_on": "2026-12-19", "delivered_on": "2026-12-20",
         "items": [{"sku": "F-102", "name": "Fresh milk (1 litre)", "category": "fresh",
                    "qty": 2, "price": 260, "line_total": 520}],
         "delivery_fee": 150, "total": 3020}

refund = {"refund_id": "RF-0001", "order_id": "QB-1001", "sku": "F-102",
          "reason": "damaged", "amount": 520}
ticket = {"ticket_id": "T-0001", "summary": "Refund not received for QB-1001",
          "category": "refund", "priority": "normal", "order_id": "QB-1001"}

next_refund = 2                          # per store; a refused attempt does not move it
next_ticket = 2                          # per store; a refused attempt does not move it
refunded_lines = {("QB-1001", "F-102")}   # per store, so a line is refunded once
today = "2026-12-21"                      # per store, from the constructor or STORE_TODAY
```

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `normalize_order_id(text)` | text | `"QB-1001"`, or `None` if it is not an order ID | R1 |
| `Store(data_dir="data", today=None)` | data folder; date like `"2026-12-21"` (None = `store_today()`) | a store with its own tickets and refunds | R11, R18 |
| `store.get_order(order_id)` | order ID in any form | dict with `order_id`, `customer_name`, `phone`, `area`, `note`, `status`, `placed_on`, `delivered_on`, `items` (each: `sku`, `name`, `category`, `qty`, `price`, `line_total`), `delivery_fee`, `total`; or `None` | R1 to R4 |
| `store.find_products(query)` | text | list (at most 5) of dicts with `sku`, `name`, `category`, `price`, `in_stock` | R6 |
| `store.check_refund(order_id, sku, reason)` | order ID, SKU, reason | `{"eligible": bool, "amount": int, "message": str}`; amount is 0 when not eligible | R7 to R13 |
| `store.issue_refund(order_id, sku, reason)` | order ID, SKU, reason | `{"ok": True, "refund_id": "RF-0001", "amount": int}` or `{"ok": False, "error": str}` | R7 to R14 |
| `store.create_ticket(summary, category, priority, order_id=None)` | summary, category, priority, optional order ID | `{"ok": True, "ticket_id": "T-0001"}` or `{"ok": False, "error": str}` | R15 to R17 |
| `store.list_tickets()` | none | list of dicts: `ticket_id`, `summary`, `category`, `priority`, `order_id` | R15 to R18 |
| `store.list_refunds()` | none | list of dicts: `refund_id`, `order_id`, `sku`, `reason`, `amount` | R14, R18 |
| `mask_pii(text)` | text | the same text with personal data replaced by `[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]` | R4, R5 |
| `store_today()` | none | the `STORE_TODAY` date as text, like `"2026-12-21"` | R11 |

## 5. Screens
None. This feature has no screen and nothing to click. Staff will see these results through the 5 chat tools in Feature 2; the terminal chat itself is Feature 2.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| test_R1a_qb1001_is_normalized | R1-a | tests/test_store.py |
| test_R1b_space_instead_of_dash_is_normalized | R1-b | tests/test_store.py |
| test_R1c_hash_prefix_is_normalized | R1-c | tests/test_store.py |
| test_R1d_three_digits_is_not_an_order_id | R1-d | tests/test_store.py |
| test_R1e_text_around_the_id_is_not_an_order_id | R1-e | tests/test_store.py |
| test_R1f_spaces_around_the_id_are_ignored | R1-f | tests/test_store.py |
| test_R2a_order_has_all_fields_and_line_totals | R2-a | tests/test_store.py |
| test_R2b_lookup_accepts_any_id_form | R2-b | tests/test_store.py |
| test_R2c_unknown_order_returns_none | R2-c | tests/test_store.py |
| test_R3a_phone_shows_first_4_and_last_2 | R3-a | tests/test_store.py |
| test_R3b_second_phone_is_masked | R3-b | tests/test_store.py |
| test_R4a_note_phone_is_hidden | R4-a | tests/test_store.py |
| test_R4b_note_email_is_hidden | R4-b | tests/test_store.py |
| test_R4c_note_that_looks_like_an_instruction_changes_nothing | R4-c | tests/test_store.py |
| test_R5a_phone_with_dash_is_masked | R5-a | tests/test_guardrails.py |
| test_R5b_phone_without_separator_is_masked | R5-b | tests/test_guardrails.py |
| test_R5c_phone_with_92_and_spaces_is_masked | R5-c | tests/test_guardrails.py |
| test_R5d_phone_with_92_and_no_spaces_is_masked | R5-d | tests/test_guardrails.py |
| test_R5e_cnic_is_masked | R5-e | tests/test_guardrails.py |
| test_R5f_email_is_masked | R5-f | tests/test_guardrails.py |
| test_R5g_card_with_spaces_or_dashes_is_masked | R5-g | tests/test_guardrails.py |
| test_R5h_order_id_and_price_stay_the_same | R5-h | tests/test_guardrails.py |
| test_R6a_name_search_finds_milk | R6-a | tests/test_store.py |
| test_R6b_sku_search_is_not_case_sensitive | R6-b | tests/test_store.py |
| test_R6c_search_returns_at_most_5 | R6-c | tests/test_store.py |
| test_R6d_empty_search_finds_nothing | R6-d | tests/test_store.py |
| test_R7a_undelivered_order_cannot_be_refunded | R7-a | tests/test_store.py |
| test_R7b_cancelled_order_cannot_be_refunded | R7-b | tests/test_store.py |
| test_R8a_sku_match_is_not_case_sensitive | R8-a | tests/test_store.py |
| test_R8b_sku_not_in_order_is_refused | R8-b | tests/test_store.py |
| test_R9a_wrong_item_with_space_is_accepted | R9-a | tests/test_store.py |
| test_R9b_changed_mind_with_space_is_accepted | R9-b | tests/test_store.py |
| test_R9c_unknown_reason_is_refused | R9-c | tests/test_store.py |
| test_R10a_fresh_allows_expired | R10-a | tests/test_store.py |
| test_R10b_fresh_refuses_changed_mind | R10-b | tests/test_store.py |
| test_R10c_fresh_refuses_not_working | R10-c | tests/test_store.py |
| test_R10d_grocery_allows_expired | R10-d | tests/test_store.py |
| test_R10e_grocery_allows_changed_mind | R10-e | tests/test_store.py |
| test_R10f_grocery_refuses_not_working | R10-f | tests/test_store.py |
| test_R10g_household_allows_changed_mind | R10-g | tests/test_store.py |
| test_R10h_household_refuses_expired | R10-h | tests/test_store.py |
| test_R10i_household_refuses_not_working | R10-i | tests/test_store.py |
| test_R10j_electronics_allows_not_working | R10-j | tests/test_store.py |
| test_R10k_electronics_refuses_expired | R10-k | tests/test_store.py |
| test_R10l_electronics_refuses_changed_mind | R10-l | tests/test_store.py |
| test_R10m_electronics_allows_missing | R10-m | tests/test_store.py |
| test_R11a_day_7_is_fine | R11-a | tests/test_store.py |
| test_R11b_day_8_is_too_late | R11-b | tests/test_store.py |
| test_R11c_fresh_day_1_is_fine | R11-c | tests/test_store.py |
| test_R11d_fresh_day_2_is_too_late | R11-d | tests/test_store.py |
| test_R12a_amount_excludes_the_delivery_fee | R12-a | tests/test_store.py |
| test_R12b_amount_is_line_total_not_order_total | R12-b | tests/test_store.py |
| test_R13a_refunded_line_cannot_be_refunded_again | R13-a | tests/test_store.py |
| test_R13b_second_reason_does_not_reopen_the_line | R13-b | tests/test_store.py |
| test_R14a_first_refund_is_RF_0001 | R14-a | tests/test_store.py |
| test_R14b_refused_attempt_uses_no_number | R14-b | tests/test_store.py |
| test_R14c_second_refund_is_RF_0002 | R14-c | tests/test_store.py |
| test_R14d_issue_rechecks_the_time_limit | R14-d | tests/test_store.py |
| test_R14e_issue_rechecks_the_sku | R14-e | tests/test_store.py |
| test_R15a_ticket_with_order_is_created | R15-a | tests/test_store.py |
| test_R15b_empty_summary_is_refused | R15-b | tests/test_store.py |
| test_R15c_summary_200_ok_201_refused | R15-c | tests/test_store.py |
| test_R15d_ticket_with_unknown_order_is_refused | R15-d | tests/test_store.py |
| test_R15e_ticket_without_order_is_created | R15-e | tests/test_store.py |
| test_R16a_valid_category_and_priority_are_accepted | R16-a | tests/test_store.py |
| test_R16b_all_six_categories_are_accepted | R16-b | tests/test_store.py |
| test_R16c_all_four_priorities_are_accepted | R16-c | tests/test_store.py |
| test_R16d_category_with_capital_is_refused | R16-d | tests/test_store.py |
| test_R16e_unknown_category_is_refused | R16-e | tests/test_store.py |
| test_R16f_unknown_priority_is_refused | R16-f | tests/test_store.py |
| test_R17a_ticket_numbers_are_in_order | R17-a | tests/test_store.py |
| test_R17b_refused_ticket_uses_no_number | R17-b | tests/test_store.py |
| test_R18a_two_stores_do_not_share_refunds_or_tickets | R18-a | tests/test_store.py |
| test_R18b_ticket_numbers_are_per_store | R18-b | tests/test_store.py |
| test_store_default_today_comes_from_env | extra: Store default (R11) | tests/test_store.py |

## 7. Risks
- Day counting: the delivery day is day 0, so an off-by-one flips day 7/8 and day 1/2. R11-a to R11-d pin all four edges.
- Masking regex: a greedy or incomplete pattern can hide too much (order IDs, prices) or miss a +92 form. R5-a to R5-h pin the four phone forms plus CNIC, email, card and unchanged text.
- Case handling differs per rule: SKU, reason and product search ignore case; ticket category and priority are exact lowercase. R8-a, R9-a and R16-d pin this.
- Numbering: a refused refund or ticket must not use a number. R14-b, R14-e and R17-b pin it.
- Shared state: counters and refunded lines must live on the Store, never in globals. R18-a and R18-b pin it.
- Notes are data: QB-1021 looks like an instruction and must change no rule (R4-c).
- More than 5 product matches: the brief does not say which 5, so R6-c checks the count and fields, not the choice.
- `STORE_TODAY` missing from the environment: `store_today()` raises a clear error. Tests pass `today` explicitly, except the one default-today test that monkeypatches the variable.
