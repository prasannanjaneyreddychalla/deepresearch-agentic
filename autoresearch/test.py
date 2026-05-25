#!/usr/bin/env python3
"""
Debug script for Wikipedia / DuckDuckGo retrieval.

Run:
    python debug_retrieval.py
or:
    python debug_retrieval.py "Transformers model architecture"
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Optional

import requests


def fetch_wikipedia_summary(query: str) -> Dict[str, Any]:
    """
    Use Wikipedia REST summary endpoint with a best-effort search step.
    """
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "autoresearch-debug/1.0 (https://example.com; educational use)"
        }
    )

    # Step 1: search for a page title
    search_url = "https://en.wikipedia.org/w/rest.php/v1/search/page"
    search_params = {"q": query, "limit": 3}
    search_resp = session.get(search_url, params=search_params, timeout=20)

    print("\n=== Wikipedia search ===")
    print("URL:", search_resp.url)
    print("Status:", search_resp.status_code)
    print("Content-Type:", search_resp.headers.get("content-type"))
    print("Raw text (first 1000 chars):")
    print(search_resp.text[:1000])

    search_resp.raise_for_status()
    search_data = search_resp.json()

    pages = search_data.get("pages", []) or []
    if not pages:
        return {
            "source": "wikipedia",
            "query": query,
            "found": False,
            "reason": "No pages returned from Wikipedia search",
            "raw_search": search_data,
            "snippets": [],
        }

    page = pages[0]
    title = page.get("title")
    wiki_key = page.get("key")

    if not wiki_key:
        return {
            "source": "wikipedia",
            "query": query,
            "found": False,
            "reason": "Wikipedia search returned page without key",
            "raw_search": search_data,
            "snippets": [],
        }

    # Step 2: fetch summary
    summary_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{wiki_key}"
    summary_resp = session.get(summary_url, timeout=20)

    print("\n=== Wikipedia summary ===")
    print("URL:", summary_resp.url)
    print("Status:", summary_resp.status_code)
    print("Content-Type:", summary_resp.headers.get("content-type"))
    print("Raw text (first 1000 chars):")
    print(summary_resp.text[:1000])

    summary_resp.raise_for_status()
    summary_data = summary_resp.json()

    extract = summary_data.get("extract") or ""
    canonical_url = (summary_data.get("content_urls") or {}).get("desktop", {}).get("page")
    snippets = []
    if extract:
        snippets.append(
            {
                "title": title or summary_data.get("title") or query,
                "url": canonical_url or summary_url,
                "text": extract,
            }
        )

    return {
        "source": "wikipedia",
        "query": query,
        "found": bool(snippets),
        "raw_search": search_data,
        "raw_summary": summary_data,
        "snippets": snippets,
    }


def fetch_duckduckgo(query: str) -> Dict[str, Any]:
    """
    DuckDuckGo Instant Answer API.
    Note: it often returns abstract text, topics, or nothing at all.
    """
    url = "https://api.duckduckgo.com/"
    params = {
        "q": query,
        "format": "json",
        "no_html": 1,
        "no_redirect": 1,
        "skip_disambig": 0,
    }

    resp = requests.get(url, params=params, timeout=20, headers={
        "User-Agent": "autoresearch-debug/1.0 (https://example.com; educational use)"
    })

    print("\n=== DuckDuckGo Instant Answer ===")
    print("URL:", resp.url)
    print("Status:", resp.status_code)
    print("Content-Type:", resp.headers.get("content-type"))
    print("Raw text (first 1000 chars):")
    print(resp.text[:1000])

    resp.raise_for_status()
    data = resp.json()

    snippets: List[Dict[str, Any]] = []

    abstract = data.get("AbstractText") or ""
    abstract_url = data.get("AbstractURL") or ""
    heading = data.get("Heading") or query
    if abstract:
        snippets.append(
            {
                "title": heading,
                "url": abstract_url or url,
                "text": abstract,
            }
        )

    related_topics = data.get("RelatedTopics") or []
    for item in related_topics:
        if isinstance(item, dict):
            text = item.get("Text")
            first_url = item.get("FirstURL")
            if text and first_url:
                snippets.append(
                    {
                        "title": item.get("Result", heading),
                        "url": first_url,
                        "text": text,
                    }
                )
        if len(snippets) >= 5:
            break

    return {
        "source": "duckduckgo",
        "query": query,
        "found": bool(snippets),
        "raw": data,
        "snippets": snippets,
    }


def pretty_print_results(result: Dict[str, Any]) -> None:
    print(f"\n=== {result['source'].upper()} RESULT SUMMARY ===")
    print("Found snippets:", result["found"])
    snippets = result.get("snippets", [])
    print("Snippet count:", len(snippets))
    for i, snip in enumerate(snippets, start=1):
        print(f"\nSnippet {i}")
        print("Title:", snip.get("title"))
        print("URL:", snip.get("url"))
        print("Text:", snip.get("text", "")[:500])


def main() -> int:
    query = " ".join(sys.argv[1:]).strip() or "Transformers model architecture"

    print("Query:", query)
    print("Python:", sys.version)

    wiki_result: Optional[Dict[str, Any]] = None
    ddg_result: Optional[Dict[str, Any]] = None

    try:
        wiki_result = fetch_wikipedia_summary(query)
        pretty_print_results(wiki_result)
    except Exception as e:
        print("\nWikipedia FAILED:", repr(e))

    try:
        ddg_result = fetch_duckduckgo(query)
        pretty_print_results(ddg_result)
    except Exception as e:
        print("\nDuckDuckGo FAILED:", repr(e))

    print("\n=== FINAL CHECK ===")
    wiki_snippets = len(wiki_result.get("snippets", [])) if wiki_result else 0
    ddg_snippets = len(ddg_result.get("snippets", [])) if ddg_result else 0
    print("Wikipedia snippets:", wiki_snippets)
    print("DuckDuckGo snippets:", ddg_snippets)

    if wiki_snippets == 0 and ddg_snippets == 0:
        print(
            "\nResult: both sources returned no usable snippets.\n"
            "That means the problem is probably in the query, network access, or your parsing/fallback logic."
        )
    else:
        print(
            "\nResult: at least one source returned snippets.\n"
            "Your retriever code is likely failing while parsing or mapping the response into your schema."
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
