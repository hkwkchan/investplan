"""Wikipedia investment principles knowledge base and RAG search."""

import os
from pathlib import Path
import re
from typing import Any

import requests

_WIKI_API_URL = "https://en.wikipedia.org/w/api.php"
_WIKI_BASE_URL = "https://en.wikipedia.org/wiki"
_PROJECT_ROOT = Path(__file__).resolve().parents[2]

CACHE_DIR = _PROJECT_ROOT / "data" / "wikipedia"
PERSIST_DIR = _PROJECT_ROOT / "data" / "chroma_langchain_db"
COLLECTION_NAME = "investment_principles"
EMBEDDING_MODEL = (
    os.environ.get("GOOGLE_EMBEDDING_MODEL") or "models/gemini-embedding-2"
)

_WIKI_TITLES = [
    "Investment",
    "Asset allocation",
    "Diversification (finance)",
    "Modern portfolio theory",
    "Rebalancing investments",
    "Efficient-market hypothesis",
    "Dollar cost averaging",
    "Buy and hold",
    "Value investing",
    "Index fund",
    "Passive management",
    "Risk–return spectrum",
    "Compound interest",
    "Trinity study",
    "Sharpe ratio",
    "Drawdown (economics)",
    "Behavioral economics",
    "Loss aversion",
]

__all__ = [
    "WikiArticleSearcher",
]


def _slugify_title(title: str) -> str:
    """Convert a Wikipedia title into a safe filename."""
    safe = re.sub(r"[^\w\-]+", "_", title.strip())
    return safe.strip("_")


def _fetch_wikipedia_extract(title: str) -> tuple[str, str] | None:
    """Fetch plain-text extract and canonical URL for a Wikipedia article."""
    params = {
        "action": "query",
        "titles": title,
        "prop": "extracts",
        "explaintext": 1,
        "redirects": 1,
        "format": "json",
        "formatversion": 2,
    }
    headers = {
        "User-Agent": "investplan-rag/0.1 (local educational project)"
    }
    try:
        response = requests.get(
            _WIKI_API_URL, params=params, headers=headers, timeout=20
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        return None

    pages = data.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing"):
        return None

    page = pages[0]
    canonical_title = page.get("title", title)
    extract = (page.get("extract") or "").strip()
    if not extract:
        return None

    url = f"{_WIKI_BASE_URL}/{canonical_title.replace(' ', '_')}"
    return extract, url


def _load_wikipedia_docs(
    titles: list[str] | None = None,
    cache_dir: Path = CACHE_DIR,
) -> list[Any]:
    """Load Wikipedia articles from local cache, fetching only if not cached."""
    try:
        from langchain_core.documents import Document
    except ImportError as error:
        raise ImportError(
            "Wikipedia RAG dependencies are missing. Install with "
            "`uv sync --extra app`."
        ) from error

    target_titles = titles or _WIKI_TITLES
    cache_dir.mkdir(parents=True, exist_ok=True)
    docs: list[Document] = []

    for title in target_titles:
        slug = _slugify_title(title)
        cache_path = cache_dir / f"{slug}.txt"
        url = f"{_WIKI_BASE_URL}/{title.replace(' ', '_')}"

        if cache_path.exists():
            text = cache_path.read_text(encoding="utf-8")
            lines = text.splitlines()
            if lines and lines[0].startswith("Source: "):
                url = lines[0].removeprefix("Source: ").strip()
                content = "\n".join(lines[2:]).strip()
            else:
                content = text.strip()
        else:
            fetched = _fetch_wikipedia_extract(title)
            if not fetched:
                continue
            content, url = fetched
            cache_path.write_text(
                f"Source: {url}\n\n{content}\n",
                encoding="utf-8",
            )

        docs.append(
            Document(
                page_content=content,
                metadata={"source": url, "title": title},
            )
        )

    return docs


def _wiki_db_exists(persist_directory: Path | str = PERSIST_DIR) -> bool:
    """Return True if the Chroma persistence directory exists and is non-empty."""
    db_path = Path(persist_directory)
    return db_path.is_dir() and any(db_path.iterdir())


def _create_vector_store(
    persist_directory: Path | str = PERSIST_DIR,
    collection_name: str = COLLECTION_NAME,
    embedding_model: str = EMBEDDING_MODEL,
) -> Any:
    """Instantiate the Chroma vector store with Google Gemini embeddings."""
    try:
        from langchain_chroma import Chroma
        from langchain_google_genai import GoogleGenerativeAIEmbeddings
    except ImportError as error:
        raise ImportError(
            "Wikipedia RAG dependencies are missing. Install `langchain-chroma` "
            "and `langchain-text-splitters` (or `uv sync --extra app`)."
        ) from error

    if not os.environ.get("GOOGLE_API_KEY"):
        raise ValueError(
            "GOOGLE_API_KEY environment variable is required for Wikipedia RAG embeddings."
        )

    embeddings = GoogleGenerativeAIEmbeddings(model=embedding_model)
    return Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=str(persist_directory),
    )


def _build_wiki_db(
    titles: list[str] | None = None,
    cache_dir: Path = CACHE_DIR,
    persist_directory: Path | str = PERSIST_DIR,
    collection_name: str = COLLECTION_NAME,
    embedding_model: str = EMBEDDING_MODEL,
) -> Any:
    """Fetch, split, and index Wikipedia investment articles into Chroma."""
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except ImportError as error:
        raise ImportError(
            "Wikipedia RAG dependencies are missing. Install `langchain-chroma` "
            "and `langchain-text-splitters` (or `uv sync --extra app`)."
        ) from error

    print("Loading Wikipedia articles...")
    docs = _load_wikipedia_docs(titles=titles, cache_dir=cache_dir)
    if not docs:
        raise RuntimeError("No Wikipedia articles could be loaded.")

    print(f"Loaded {len(docs)} Wikipedia articles. Starting text splitting...")
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
    )
    all_splits = text_splitter.split_documents(docs)

    print(f"Split into {len(all_splits)} chunks. Creating vector store...")
    vector_store = _create_vector_store(
        persist_directory=persist_directory,
        collection_name=collection_name,
        embedding_model=embedding_model,
    )
    chunk_ids = [
        f"{_slugify_title(doc.metadata['title'])}_{idx}"
        for idx, doc in enumerate(all_splits)
    ]
    vector_store.add_documents(documents=all_splits, ids=chunk_ids)
    print("Vector store created and documents added.")
    return vector_store


def _ensure_wiki_db(
    persist_directory: Path | str = PERSIST_DIR,
    collection_name: str = COLLECTION_NAME,
    embedding_model: str = EMBEDDING_MODEL,
) -> Any:
    """Build the Wikipedia Chroma DB if it does not exist yet.

    Return the vector store for searching.
    """
    if _wiki_db_exists(persist_directory):
        return _create_vector_store(
            persist_directory=persist_directory,
            collection_name=collection_name,
            embedding_model=embedding_model,
        )

    return _build_wiki_db(
        persist_directory=persist_directory,
        collection_name=collection_name,
        embedding_model=embedding_model,
    )


class WikiArticleSearcher:
    """Search the Wikipedia investment principles vector database."""

    def __init__(
        self,
        persist_directory: Path | str = PERSIST_DIR,
        collection_name: str = COLLECTION_NAME,
        embedding_model: str = EMBEDDING_MODEL,
    ) -> None:
        self.vector_store = _ensure_wiki_db(
            persist_directory=persist_directory,
            collection_name=collection_name,
            embedding_model=embedding_model,
        )
        self.persist_directory = Path(persist_directory)
        self.collection_name = collection_name
        self.embedding_model = embedding_model

    def search(self, query: str, k: int = 4) -> dict[str, Any]:
        """Search for Wikipedia article chunks matching a query."""
        if not query or not query.strip():
            return {"error": "query must be a non-empty string"}

        try:
            retrieved_docs = self.vector_store.similarity_search(query, k=k)
        except (ImportError, ValueError, RuntimeError, OSError) as error:
            return {"error": str(error)}

        return {
            "query": query,
            "results": [
                {
                    "title": doc.metadata.get("title", "unknown"),
                    "source": doc.metadata.get("source", "unknown"),
                    "content": doc.page_content,
                }
                for doc in retrieved_docs
            ],
        }
