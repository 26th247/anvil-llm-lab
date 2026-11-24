"""Search + get_file tools over the Evidently docs index (with disk cache)."""

from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any, Dict, List

from gitsource import GithubRepositoryDataReader
from minsearch import Highlighter, Index, Tokenizer
from minsearch.tokenizer import DEFAULT_ENGLISH_STOP_WORDS


class SearchTools:
    """Provides search and file retrieval over an indexed docs store."""

    def __init__(
        self,
        index: Index,
        highlighter: Highlighter,
        file_index: Dict[str, str],
    ) -> None:
        self.index = index
        self.highlighter = highlighter
        self.file_index = file_index

    def search(self, query: str) -> List[Dict[str, Any]]:
        """Search the index and return highlighted snippets."""
        search_results = self.index.search(query=query, num_results=5)
        return self.highlighter.highlight(query, search_results)

    def get_file(self, filename: str) -> str:
        """Return full file contents, or an error string if missing."""
        if filename in self.file_index:
            return self.file_index[filename]
        return f"file {filename} does not exist"


def download_documentation_data():
    reader = GithubRepositoryDataReader(
        repo_owner="evidentlyai",
        repo_name="docs",
        allowed_extensions={"md", "mdx"},
    )
    files = reader.read()
    return [doc.parse() for doc in files]


def build_index(parsed_docs):
    index = Index(
        text_fields=["title", "description", "content"],
        keyword_fields=["filename"],
    )
    index.fit(parsed_docs)
    return index


def create_highlighter():
    stopwords = DEFAULT_ENGLISH_STOP_WORDS | {"evidently"}
    return Highlighter(
        highlight_fields=["content"],
        max_matches=3,
        snippet_size=50,
        tokenizer=Tokenizer(stemmer="snowball", stop_words=stopwords),
    )


def create_documentation_tools():
    parsed_docs = download_documentation_data()
    index = build_index(parsed_docs)
    highlighter = create_highlighter()
    file_index = {doc["filename"]: doc["content"] for doc in parsed_docs}
    return SearchTools(index=index, highlighter=highlighter, file_index=file_index)


def create_documentation_tools_cached():
    """Load tools from .cache/ if present; otherwise build and pickle the index."""
    cache_dir = Path(".cache")
    cache_dir.mkdir(exist_ok=True)
    cache_file = cache_dir / "documentation_tools.pkl"

    if cache_file.exists():
        print(f"Loading documentation tools from {cache_file}...")
        with open(cache_file, "rb") as f:
            cache = pickle.load(f)
        return SearchTools(
            index=cache["index"],
            highlighter=create_highlighter(),
            file_index=cache["file_index"],
        )

    print("Cache not found, creating documentation tools...")
    parsed_docs = download_documentation_data()
    index = build_index(parsed_docs)
    file_index = {doc["filename"]: doc["content"] for doc in parsed_docs}

    with open(cache_file, "wb") as f:
        pickle.dump({"index": index, "file_index": file_index}, f)

    print(f"Documentation tools cached to {cache_file}.")
    return SearchTools(
        index=index,
        highlighter=create_highlighter(),
        file_index=file_index,
    )
