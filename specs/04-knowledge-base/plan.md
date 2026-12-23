# Plan: Help center knowledge base

- Spec: specs/04-knowledge-base/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Build the help center as plain Python in `copilot/knowledge.py`, with exactly the names in TECH-REQUIREMENTS-PHASE-2 section 4: `load_help_pages`, `split_pages`, `build_index` and `HelpSearch` (with `search`). Read the 20 Markdown pages, split at `##` headings and again at 800 characters with a 100-character overlap, embed with the embeddings passed in, store in the Pinecone index named in the settings, and search it with the same embeddings. `config.py` already supplies `get_embeddings()` and `get_vector_client()`; this feature never creates a model. Tests use fake embeddings and an in-memory fake Pinecone client, so they pass with the Wi-Fi off. No agent and no middleware in this feature.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| copilot/knowledge.py | new | load_help_pages, split_pages, build_index, HelpSearch |
| tests/test_knowledge.py | new | one test per acceptance criterion, plus the edge cases and the CLI wiring |
| tests/fakes.py | changed | FakePinecone and FakeIndex: an in-memory stand-in, no network |
| copilot/cli.py | changed | the `rebuild-index` command |
| .env.example | changed | PINECONE_CLOUD and PINECONE_REGION for index creation |
| .env | changed | the same two settings (values never printed) |
| copilot/config.py | no change | get_embeddings() and get_vector_client() already exist from setup |

## 3. Data
```
page  = {"text": "# Refund policy\n\n## Who can get a refund\n...",
         "metadata": {"file": "07-refund-policy.md", "title": "Refund policy"}}
chunk = {"text": "Only delivered orders can get a refund, one item line at a time...",
         "metadata": {"file": "07-refund-policy.md", "title": "Refund policy",
                      "heading": "Who can get a refund",
                      "source": "Refund policy › Who can get a refund"}}
stored vector = {"id": "07-refund-policy.md#Who can get a refund#0",
                 "values": [0.12, ... 768 numbers],
                 "metadata": {"text": "...", "source": "...", "file": "..."}}
search = {"found": True,
          "results": [{"text": "...", "source": "Refund time limits › Electronics",
                       "file": "08-refund-time-limits.md", "score": 0.83}],
          "error": None}
```

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `load_help_pages(folder="data/help")` | folder | list of Documents: one per `.md`, metadata `file` and `title` | K1 |
| `split_pages(pages, max_chars=800)` | pages, max size | list of chunk Documents: metadata `file`, `title`, `heading`, `source` | K2 |
| `build_index(client, embeddings, collection="quickbasket_help", folder="data/help")` | client, embeddings, collection, folder | `{"pages": int, "chunks": int}` | K3, K4, K5 |
| `HelpSearch(client, embeddings, collection="quickbasket_help", min_score=0.6)` | client, embeddings, collection, cutoff | the search object | K4, K6, K7, K8 |
| `HelpSearch.search(query)` | question text | `{"found": bool, "results": [{"text", "source", "file", "score"}], "error": str or None}` | K6, K7, K8 |

Internal helpers (not part of the contract):
- `_read_page(path)`: one page file becomes a Document with its title.
- `_split_section(...)`: cuts one section at `max_chars` with a 100-character overlap.
- `_to_score(raw)`: clamps the Pinecone cosine score to 0..1.
- `_index(client, collection)`: opens the Pinecone index by name.

## 5. Screens
No new screen. `rebuild-index` prints `20 pages, 53 chunks` in the terminal. Sources appear under answers in the web chat (Feature 7, later).

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| test_K1a_all_twenty_pages_are_loaded | K1-a | tests/test_knowledge.py |
| test_K1b_policies_md_is_never_a_help_source | K1-b | tests/test_knowledge.py |
| test_K2a_sections_become_chunks_with_source | K2-a | tests/test_knowledge.py |
| test_K2b_longest_real_section_stays_one_chunk | K2-b | tests/test_knowledge.py |
| test_K2c_long_section_splits_at_800_with_overlap | K2-c | tests/test_knowledge.py |
| test_K3a_same_embeddings_find_the_kettle_chunk | K3-a | tests/test_knowledge.py |
| test_K4a_search_reads_the_configured_index | K4-a | tests/test_knowledge.py |
| test_K4b_chunks_survive_a_new_search_session | K4-b | tests/test_knowledge.py |
| test_K5a_rebuild_reports_20_pages_53_chunks | K5-a | tests/test_knowledge.py |
| test_K5b_second_rebuild_has_no_duplicates | K5-b | tests/test_knowledge.py |
| test_K6a_delivery_fee_chunk_is_the_best_result | K6-a | tests/test_knowledge.py |
| test_K6b_at_most_three_results_with_all_fields | K6-b | tests/test_knowledge.py |
| test_K7a_unrelated_question_is_not_found | K7-a | tests/test_knowledge.py |
| test_K7b_very_high_cutoff_is_not_found | K7-b | tests/test_knowledge.py |
| test_K8a_unreachable_index_gives_a_clear_error | K8-a | tests/test_knowledge.py |
| test_edge_empty_question_is_not_found | spec edge: empty question | tests/test_knowledge.py |
| test_edge_roman_urdu_faq_is_found | spec edge: Roman Urdu | tests/test_knowledge.py |
| test_edge_injected_review_is_data_not_instructions | spec edge: G13 review | tests/test_knowledge.py |

## 7. Risks
- Pinecone index creation is slow (serverless can take about a minute) and needs a cloud and region. Settings get defaults, and tests use the fake, so tests stay instant.
- Pinecone index names cannot contain underscores. `.env` uses `quickbasket-help`; the contract default stays `quickbasket_help`, and callers pass `PINECONE_INDEX`.
- Fake embeddings are not semantic. Tests search exact chunk text (TECH section 8) and use an unrelated question whose score is safely below 0.6; this is checked when the test is written.
- Pinecone's per-vector metadata limit: 53 chunks of at most 800 characters plus source and file are far below it.
- The brief still says Qdrant, so hidden Qdrant-based tests may fail. The client chose Pinecone.
- Cosine scores below 0 are clamped to 0, so `MIN_SCORE` never sees a negative score.
