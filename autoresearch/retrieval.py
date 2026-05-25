from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List

import requests

from .schemas import Snippet
from .utils import dedupe_preserve_order

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetrievalConfig:
    timeout: int = 15
    max_snippets_per_source: int = 3
    user_agent: str = "autoresearch/1.0 (educational use)"


class WebRetriever:
    def __init__(self, config: RetrievalConfig | None = None) -> None:
        self.config = config or RetrievalConfig()
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.config.user_agent})

    def retrieve(self, query: str, keywords: List[str]) -> List[Snippet]:
        terms = dedupe_preserve_order([query, *keywords])

        snippets: List[Snippet] = []
        for candidate in self._candidate_queries(query, keywords):
            snippets.extend(self._from_wikipedia(candidate))
            if snippets:
                break

        ddg_query = " ".join(terms[:8]).strip() or query
        snippets.extend(self._from_duckduckgo(ddg_query))
        return self._dedupe_snippets(snippets)

    def _candidate_queries(self, query: str, keywords: List[str]) -> List[str]:
        candidates = [query.strip()]
        if keywords:
            candidates.append(" ".join(keywords[:6]).strip())
            candidates.extend(k.strip() for k in keywords[:3] if k.strip())
        return dedupe_preserve_order(candidates)

    def _from_wikipedia(self, query: str) -> List[Snippet]:
        if not query:
            return []

        try:
            search_url = "https://en.wikipedia.org/w/api.php"
            resp = self.session.get(
                search_url,
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": query,
                    "format": "json",
                    "srlimit": self.config.max_snippets_per_source,
                },
                timeout=self.config.timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            results = data.get("query", {}).get("search", [])

            snippets: List[Snippet] = []
            for item in results:
                title = item.get("title", "Wikipedia result")
                page_url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
                summary = self._wikipedia_extract(title)
                if not summary:
                    summary = (item.get("snippet") or "").strip()
                if summary:
                    snippets.append(Snippet(text=summary, url=page_url, title=title))
            return snippets
        except Exception:
            logger.exception("Wikipedia retrieval failed for query=%r", query)
            return []

    def _wikipedia_extract(self, title: str) -> str:
        try:
            resp = self.session.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "prop": "extracts",
                    "exintro": 1,
                    "explaintext": 1,
                    "titles": title,
                    "format": "json",
                },
                timeout=self.config.timeout,
            )
            resp.raise_for_status()
            pages = resp.json().get("query", {}).get("pages", {})
            for page in pages.values():
                extract = page.get("extract", "")
                if extract:
                    return extract.strip()
        except Exception:
            logger.exception("Wikipedia extract failed for title=%r", title)
        return ""

    def _from_duckduckgo(self, query: str) -> List[Snippet]:
        try:
            resp = self.session.get(
                "https://api.duckduckgo.com/",
                params={
                    "q": query,
                    "format": "json",
                    "no_html": 1,
                    "skip_disambig": 1,
                    "no_redirect": 1,
                },
                timeout=self.config.timeout,
            )
            resp.raise_for_status()
            data = resp.json()

            snippets: List[Snippet] = []

            abstract = (data.get("AbstractText") or "").strip()
            abstract_url = (data.get("AbstractURL") or "").strip()
            heading = data.get("Heading") or "DuckDuckGo result"
            if abstract and abstract_url:
                snippets.append(Snippet(text=abstract, url=abstract_url, title=heading))

            for item in self._flatten_related_topics(data.get("RelatedTopics", []))[
                : self.config.max_snippets_per_source
            ]:
                text = (item.get("Text") or "").strip()
                url = (item.get("FirstURL") or "").strip()
                if text and url:
                    snippets.append(
                        Snippet(
                            text=text,
                            url=url,
                            title=text.split(" - ")[0][:120],
                        )
                    )
            return snippets
        except Exception:
            logger.exception("DuckDuckGo retrieval failed for query=%r", query)
            return []

    def _flatten_related_topics(self, topics):
        flattened = []
        for item in topics or []:
            if isinstance(item, dict) and "Topics" in item:
                flattened.extend(self._flatten_related_topics(item.get("Topics", [])))
            else:
                flattened.append(item)
        return flattened

    @staticmethod
    def _dedupe_snippets(snippets: List[Snippet]) -> List[Snippet]:
        seen = set()
        out: List[Snippet] = []
        for snippet in snippets:
            key = (snippet.url.strip().lower(), snippet.text.strip().lower())
            if key not in seen:
                seen.add(key)
                out.append(snippet)
        return out
