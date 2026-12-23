# Tasks: Help center knowledge base

- Plan: specs/04-knowledge-base/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (K1): Write the page-loading tests K1-a and K1-b | Files: tests/test_knowledge.py | Done when: `uv run pytest tests/test_knowledge.py -k K1` runs and both tests fail.
- [x] 2 (K1): Build `load_help_pages(folder="data/help")` | Files: copilot/knowledge.py | Done when: the task 1 tests pass.
- [x] 3 (K2): Write the splitting tests K2-a, K2-b and K2-c | Files: tests/test_knowledge.py | Done when: the 3 tests run and fail.
- [x] 4 (K2): Build `split_pages(pages, max_chars=800)` with the heading split, the 800-character limit, a 100-character overlap and the `source` metadata | Files: copilot/knowledge.py | Done when: the task 3 tests pass.
- [x] 5 (K4): Add `PINECONE_CLOUD` and `PINECONE_REGION` to `.env.example` and `.env` | Files: .env.example, .env | Done when: both keys exist and no value is printed.
- [x] 6 (K4, K5): Add `FakePinecone` and `FakeIndex` to the fakes, then write the rebuild tests K5-a and K5-b | Files: tests/fakes.py, tests/test_knowledge.py | Done when: the 2 tests run and fail.
- [x] 7 (K3, K4, K5): Build `build_index(...)`: delete the index if it exists, create it with the embedding size, upsert every chunk in batches, return the counts | Files: copilot/knowledge.py | Done when: the task 6 tests pass.
- [x] 8 (K3, K4, K6): Write the search tests K3-a, K4-a, K4-b, K6-a and K6-b | Files: tests/test_knowledge.py | Done when: the 5 tests run and fail.
- [x] 9 (K6): Build `HelpSearch` and `search(query)`: top 3, best first, text/source/file/score, score clamped to 0..1 | Files: copilot/knowledge.py | Done when: the task 8 tests pass.
- [x] 10 (K7): Write the cutoff tests K7-a and K7-b | Files: tests/test_knowledge.py | Done when: the 2 tests run and fail.
- [x] 11 (K7): Add the `min_score` cutoff: below it, `found` is False and `results` is empty | Files: copilot/knowledge.py | Done when: the task 10 tests pass.
- [x] 12 (K8): Write the unreachable-index test K8-a with a failing fake client | Files: tests/test_knowledge.py | Done when: the test runs and fails.
- [x] 13 (K8): Catch index errors in `search` and return a clear error with no crash | Files: copilot/knowledge.py | Done when: the task 12 test passes.
- [x] 14 (K5): Write the CLI test with the fake client, then add `rebuild-index` to the CLI | Files: tests/test_knowledge.py, copilot/cli.py | Done when: the command prints "20 pages, 53 chunks" and the test passes.
- [x] 15 (K1, K2, K6, K7): Write the edge tests: empty question, Roman Urdu FAQ, injected review | Files: tests/test_knowledge.py | Done when: all 3 edge tests pass.
- [x] Last: Run `uv run pytest`, set the spec status to Done | Done when: all tests are green.
