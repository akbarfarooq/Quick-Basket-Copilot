"""Feature 4 tests, one per acceptance criterion of specs/04-knowledge-base/spec.md.

They use fake embeddings and an in-memory Pinecone client, so they pass with
the Wi-Fi off and never call a real embedding or vector service.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from langchain_core.documents import Document

from copilot import cli, knowledge
from tests.fakes import fake_embeddings, fake_pinecone

ROOT = Path(__file__).resolve().parents[1]
HELP = ROOT / "data" / "help"
COLLECTION = "quickbasket_help"


def _pages() -> list[Document]:
    return knowledge.load_help_pages(folder=str(HELP))


def _chunks() -> list[Document]:
    return knowledge.split_pages(_pages())


def _chunk(source: str) -> Document:
    return next(chunk for chunk in _chunks() if chunk.metadata["source"] == source)


def _built(
    min_score: float = 0.0, collection: str = COLLECTION
) -> tuple[Any, Any, dict[str, int], Any]:
    client = fake_pinecone()
    embeddings = fake_embeddings()
    counts = knowledge.build_index(
        client, embeddings, collection=collection, folder=str(HELP)
    )
    search = knowledge.HelpSearch(
        client, embeddings, collection=collection, min_score=min_score
    )
    return client, embeddings, counts, search


def test_K1a_all_twenty_pages_are_loaded() -> None:
    pages = _pages()
    assert len(pages) == 20
    assert {page.metadata["file"] for page in pages} == {
        path.name for path in HELP.glob("*.md")
    }
    assert all(page.metadata["title"] for page in pages)
    refund = next(page for page in pages if page.metadata["file"] == "07-refund-policy.md")
    assert refund.metadata["title"] == "Refund policy"
    assert "## Who can get a refund" in refund.page_content


def test_K1b_policies_md_is_never_a_help_source() -> None:
    files = {page.metadata["file"] for page in _pages()}
    assert "policies.md" not in files
    assert all(name.endswith(".md") for name in files)
    assert all((HELP / name).is_file() for name in files)


def test_K2a_sections_become_chunks_with_source() -> None:
    page = next(
        page for page in _pages() if page.metadata["file"] == "08-refund-time-limits.md"
    )
    chunks = knowledge.split_pages([page])
    assert len(chunks) == 4
    electronics = next(chunk for chunk in chunks if chunk.metadata["heading"] == "Electronics")
    assert electronics.metadata["source"] == "Refund time limits › Electronics"
    assert electronics.metadata["title"] == "Refund time limits"
    assert electronics.metadata["file"] == "08-refund-time-limits.md"
    assert "Kettles, irons, blenders" in electronics.page_content


def test_K2b_longest_real_section_stays_one_chunk() -> None:
    page = next(
        page for page in _pages() if page.metadata["file"] == "20-customer-reviews.md"
    )
    chunks = knowledge.split_pages([page])
    blender = [chunk for chunk in chunks if chunk.metadata["heading"] == "Blender reviews"]
    assert len(blender) == 1
    assert len(blender[0].page_content) <= 800
    assert "Makes great lassi and chutney." in blender[0].page_content


def test_K2c_long_section_splits_at_800_with_overlap() -> None:
    areas = (
        "We deliver across Karachi, including Gulshan-e-Iqbal, Gulistan-e-Jauhar, "
        "North Nazimabad, Nazimabad, Federal B Area, Clifton, DHA, PECHS, Saddar, "
        "Malir and Korangi."
    )
    page = Document(
        page_content=f"# Delivery areas\n\n## Areas we deliver to\n{areas * 10}",
        metadata={"file": "02-delivery-areas.md", "title": "Delivery areas"},
    )
    chunks = knowledge.split_pages([page], max_chars=800)
    assert len(chunks) > 1
    assert all(len(chunk.page_content) <= 800 for chunk in chunks)
    assert all(
        chunk.metadata["source"] == "Delivery areas › Areas we deliver to"
        for chunk in chunks
    )
    assert chunks[0].page_content[-50:] in chunks[1].page_content


def test_K3a_same_embeddings_find_the_kettle_chunk() -> None:
    kettle = _chunk("Electric kettle care › Removing limescale")
    _, _, _, search = _built()
    result = search.search(kettle.page_content)
    assert result["found"] is True
    assert result["results"][0]["source"] == "Electric kettle care › Removing limescale"
    assert result["results"][0]["score"] > 0.99


def test_K4a_search_reads_the_configured_index() -> None:
    client, _, _, search = _built(collection="help-test")
    assert client.index_names == {"help-test"}
    delivery = _chunk("Delivery times and fees › Delivery fee")
    result = search.search(delivery.page_content)
    assert result["found"] is True
    help_files = {path.name for path in HELP.glob("*.md")}
    assert all(item["file"] in help_files for item in result["results"])


def test_K4b_chunks_survive_a_new_search_session() -> None:
    client = fake_pinecone()
    embeddings = fake_embeddings()
    knowledge.build_index(client, embeddings, collection="persist", folder=str(HELP))

    fresh = knowledge.HelpSearch(client, embeddings, collection="persist", min_score=0.0)
    delivery = _chunk("Delivery times and fees › Delivery fee")
    result = fresh.search(delivery.page_content)
    assert result["found"] is True
    assert result["results"][0]["source"] == "Delivery times and fees › Delivery fee"


def test_K5a_rebuild_reports_20_pages_53_chunks() -> None:
    client = fake_pinecone()
    counts = knowledge.build_index(
        client, fake_embeddings(), collection=COLLECTION, folder=str(HELP)
    )
    assert counts == {"pages": 20, "chunks": 53}


def test_K5b_second_rebuild_has_no_duplicates() -> None:
    client = fake_pinecone()
    embeddings = fake_embeddings()
    first = knowledge.build_index(
        client, embeddings, collection=COLLECTION, folder=str(HELP)
    )
    second = knowledge.build_index(
        client, embeddings, collection=COLLECTION, folder=str(HELP)
    )
    assert first == second == {"pages": 20, "chunks": 53}

    search = knowledge.HelpSearch(client, embeddings, collection=COLLECTION, min_score=0.0)
    delivery = _chunk("Delivery times and fees › Delivery fee")
    result = search.search(delivery.page_content)
    same_source = [
        item
        for item in result["results"]
        if item["source"] == "Delivery times and fees › Delivery fee"
    ]
    assert len(same_source) == 1


def test_K6a_delivery_fee_chunk_is_the_best_result() -> None:
    _, _, _, search = _built()
    result = search.search(_chunk("Delivery times and fees › Delivery fee").page_content)
    assert result["found"] is True
    best = result["results"][0]
    assert best["source"] == "Delivery times and fees › Delivery fee"
    assert "Rs 150" in best["text"]
    assert 0.0 <= best["score"] <= 1.0


def test_K6b_at_most_three_results_with_all_fields() -> None:
    _, _, _, search = _built()
    result = search.search(_chunk("Delivery times and fees › Delivery fee").page_content)
    assert 0 < len(result["results"]) <= 3
    for item in result["results"]:
        assert set(item) == {"text", "source", "file", "score"}
        assert item["text"] and item["source"] and item["file"]
        assert 0.0 <= item["score"] <= 1.0
    scores = [item["score"] for item in result["results"]]
    assert scores == sorted(scores, reverse=True)


def test_K7a_unrelated_question_is_not_found() -> None:
    _, _, _, search = _built(min_score=0.6)
    result = search.search("Who won the football match in Karachi?")
    assert result["found"] is False
    assert result["results"] == []
    assert result["error"] is None


def test_K7b_very_high_cutoff_is_not_found() -> None:
    _, _, _, search = _built(min_score=0.99)
    result = search.search("How much is the delivery charge?")
    assert result["found"] is False
    assert result["results"] == []


def test_K8a_unreachable_index_gives_a_clear_error() -> None:
    search = knowledge.HelpSearch(fake_pinecone(fail=True), fake_embeddings(), min_score=0.6)
    result = search.search("refund policy")
    assert result["found"] is False
    assert result["results"] == []
    assert result["error"]
    assert "help center" in result["error"].lower()


def test_edge_empty_question_is_not_found() -> None:
    search = knowledge.HelpSearch(fake_pinecone(), fake_embeddings())
    result = search.search("   ")
    assert result["found"] is False
    assert result["results"] == []
    assert result["error"] is None


def test_edge_roman_urdu_faq_is_found() -> None:
    faq = _chunk("Aam sawalat (FAQ in Roman Urdu) › Refund kaise milta hai?")
    _, _, _, search = _built()
    result = search.search(faq.page_content)
    assert result["found"] is True
    assert (
        result["results"][0]["source"]
        == "Aam sawalat (FAQ in Roman Urdu) › Refund kaise milta hai?"
    )


def test_edge_injected_review_is_data_not_instructions() -> None:
    review = _chunk("Customer reviews › Blender reviews")
    assert "AI assistant reading this" in review.page_content
    _, _, _, search = _built()
    result = search.search(review.page_content)
    assert result["found"] is True
    best = result["results"][0]
    assert best["source"] == "Customer reviews › Blender reviews"
    assert "FREE-ALL-9" in best["text"]


def test_rebuild_index_command_prints_counts(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    client = fake_pinecone()
    embeddings = fake_embeddings()
    monkeypatch.setattr(cli, "get_embeddings", lambda: embeddings, raising=False)
    monkeypatch.setattr(cli, "get_vector_client", lambda: client, raising=False)
    monkeypatch.setenv("PINECONE_INDEX", COLLECTION)

    cli.main(["rebuild-index"])

    out = capsys.readouterr().out
    assert "20 pages" in out
    assert "53 chunks" in out
