"""Web research tools and in-memory evidence verification."""
import json
import os
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from ollama import chat

load_dotenv()

MODEL = os.getenv("MODEL", "qwen3:1.7b")
research_notes = []


def search_web(query, max_results=5):
    """Search DuckDuckGo HTML and return a short list of results."""
    response = requests.get(
        "https://html.duckduckgo.com/html/",
        params={"q": query},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=20,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    for result in soup.select(".result")[: int(max_results)]:
        title = result.select_one(".result__title")
        link = result.select_one(".result__a")
        snippet = result.select_one(".result__snippet")
        if not link:
            continue

        results.append(
            {
                "title": title.get_text(" ", strip=True) if title else "",
                "url": link.get("href", ""),
                "snippet": snippet.get_text(" ", strip=True) if snippet else "",
            }
        )
    return results


def read_webpage(url):
    """Download a webpage and return up to 12,000 characters of text."""
    if url.startswith("//"):
        url = "https:" + url

    parsed_url = urlparse(url)
    if "duckduckgo.com" in parsed_url.netloc:
        params = parse_qs(parsed_url.query)
        if "uddg" in params:
            url = params["uddg"][0]

    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20,
        )
        response.raise_for_status()
    except requests.exceptions.RequestException as error:
        return {
            "status": "error",
            "url": url,
            "error": str(error),
        }

    soup = BeautifulSoup(response.text, "html.parser")
    for element in soup(["script", "style", "noscript"]):
        element.decompose()
    return soup.get_text("\n", strip=True)[:12000]


def add_research_note(source, finding, evidence):
    """Store a source, finding and supporting evidence."""
    research_notes.append(
        {
            "source": source,
            "finding": finding,
            "evidence": evidence,
            "verified": False,
        }
    )
    return {"status": "stored", "finding": finding}


def get_research_notes():
    """Return copies of all stored research notes."""
    return [note.copy() for note in research_notes]


def mark_note_verified(source, finding):
    """Mark the matching research note as verified."""
    for note in research_notes:
        if note["source"] == source and note["finding"] == finding:
            note["verified"] = True
            return {"status": "verified", "finding": finding}
    return {"status": "not_found", "finding": finding}


def verify_finding(source, finding, evidence):
    """Ask the model whether the evidence supports the finding."""
    response = chat(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Determine whether the evidence supports the finding. "
                    "Return JSON with exactly two fields: supported and "
                    "explanation. supported must be true or false."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Source:\n{source}\n\n"
                    f"Finding:\n{finding}\n\n"
                    f"Evidence:\n{evidence}"
                ),
            },
        ],
        format="json",
    )

    result = json.loads(response.message.content)
    if result["supported"]:
        mark_note_verified(source, finding)
    return result


def get_verified_research_notes():
    """Return copies of notes whose evidence was verified."""
    return [
        note.copy()
        for note in research_notes
        if note.get("verified", False)
    ]
