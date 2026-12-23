"""Feature 4: the help center knowledge base (K1 to K8).

The help pages in ``data/help/`` are loaded, split into chunks, embedded and
stored in the configured Pinecone index. Searching uses the same embeddings
and returns at most 3 chunks with their source and score.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from pinecone import ServerlessSpec

DEFAULT_COLLECTION = "quickbasket_help"
CHUNK_OVERLAP = 100
UPSERT_BATCH = 100
ERROR_TEXT = "The help center is not available right now."


def _read_page(path: Path) -> Document:
    """Read one help page: its text, file name and ``#`` title (K1)."""
    text = path.read_text(encoding="utf-8")
    title = path.stem
    for line in text.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            break
    return Document(page_content=text, metadata={"file": path.name, "title": title})


def load_help_pages(folder: str = "data/help") -> list[Document]:
    """Load every Markdown help page in the folder, one Document each (K1)."""
    base = Path(folder)
    if not base.is_dir():
        raise FileNotFoundError(f"Help folder not found: {folder}")
    return [_read_page(path) for path in sorted(base.glob("*.md"))]


def _split_section(
    page: Document, heading: str, text: str, max_chars: int
) -> list[Document]:
    """Cut one section into chunks of at most ``max_chars`` with overlap (K2)."""
    body = text.strip()
    if not body:
        return []
    metadata = {
        "file": page.metadata["file"],
        "title": page.metadata["title"],
        "heading": heading,
        "source": f"{page.metadata['title']} › {heading}",
    }
    step = max(1, max_chars - CHUNK_OVERLAP)
    chunks: list[Document] = []
    for start in range(0, len(body), step):
        chunks.append(
            Document(page_content=body[start : start + max_chars], metadata=dict(metadata))
        )
        if start + max_chars >= len(body):
            break
    return chunks


def split_pages(pages: list[Document], max_chars: int = 800) -> list[Document]:
    """Split pages at ``##`` headings, then by size, keeping the source (K2)."""
    chunks: list[Document] = []
    for page in pages:
        lines = page.page_content.splitlines()
        title_at = next(
            (number for number, line in enumerate(lines) if line.startswith("# ")), None
        )
        if title_at is not None:
            lines = lines[title_at + 1 :]

        heading = page.metadata["title"]
        body: list[str] = []
        sections: list[tuple[str, list[str]]] = []
        for line in lines:
            if line.startswith("## "):
                if any(part.strip() for part in body):
                    sections.append((heading, body))
                heading = line[3:].strip()
                body = []
            else:
                body.append(line)
        if any(part.strip() for part in body):
            sections.append((heading, body))

        for heading, body in sections:
            chunks.extend(_split_section(page, heading, "\n".join(body), max_chars))
    return chunks


def _index_names(client: Any) -> set[str]:
    """The names of the indexes in the Pinecone project (K4)."""
    return {index.name for index in client.list_indexes()}


def build_index(
    client: Any,
    embeddings: Embeddings,
    collection: str = DEFAULT_COLLECTION,
    folder: str = "data/help",
) -> dict[str, int]:
    """Delete and recreate the help index, store every chunk, return counts (K5)."""
    pages = load_help_pages(folder)
    chunks = split_pages(pages)
    dimension = len(embeddings.embed_query("QuickBasket help center"))

    if collection in _index_names(client):
        client.delete_index(collection)
    client.create_index(
        name=collection,
        dimension=dimension,
        metric="cosine",
        spec=ServerlessSpec(
            cloud=os.environ.get("PINECONE_CLOUD", "aws"),
            region=os.environ.get("PINECONE_REGION", "us-east-1"),
        ),
    )

    index = client.Index(collection)
    for start in range(0, len(chunks), UPSERT_BATCH):
        batch = chunks[start : start + UPSERT_BATCH]
        vectors = embeddings.embed_documents([chunk.page_content for chunk in batch])
        index.upsert(
            vectors=[
                {
                    "id": (
                        f"{chunk.metadata['file']}#{chunk.metadata['heading']}#{number}"
                    ),
                    "values": vector,
                    "metadata": {
                        "text": chunk.page_content,
                        "source": chunk.metadata["source"],
                        "file": chunk.metadata["file"],
                    },
                }
                for number, (chunk, vector) in enumerate(
                    zip(batch, vectors), start=start
                )
            ]
        )
    return {"pages": len(pages), "chunks": len(chunks)}


def _to_score(raw: float) -> float:
    """Clamp a Pinecone cosine score to 0..1 (K6)."""
    return max(0.0, min(1.0, float(raw)))


class HelpSearch:
    """Search the help center index (K4, K6, K7, K8)."""

    def __init__(
        self,
        client: Any,
        embeddings: Embeddings,
        collection: str = DEFAULT_COLLECTION,
        min_score: float = 0.6,
    ) -> None:
        self.client = client
        self.embeddings = embeddings
        self.collection = collection
        self.min_score = min_score

    def search(self, query: str) -> dict[str, Any]:
        """Return the 3 best chunks, or not found, or a clear error (K6 to K8)."""
        if not query.strip():
            return {"found": False, "results": [], "error": None}

        try:
            index = self.client.Index(self.collection)
            response = index.query(
                vector=self.embeddings.embed_query(query),
                top_k=3,
                include_metadata=True,
            )
        except Exception:
            return {"found": False, "results": [], "error": ERROR_TEXT}

        results = [
            {
                "text": (match.metadata or {}).get("text", ""),
                "source": (match.metadata or {}).get("source", ""),
                "file": (match.metadata or {}).get("file", ""),
                "score": _to_score(match.score),
            }
            for match in response.matches
        ]
        if not results or results[0]["score"] < self.min_score:
            return {"found": False, "results": [], "error": None}
        return {"found": True, "results": results, "error": None}
