"""Build the SJSU IT knowledge base that the Knowledge agent retrieves from.

Two commands, with committed files between them so the index can be rebuilt offline:

    python -m techassist.rag.ingest fetch   # network: data/sources.yaml -> data/raw/<slug>.txt
    python -m techassist.rag.ingest build   # offline: data/raw/*.txt -> Chroma at CHROMA_PATH

`fetch` downloads each official page with a generic user agent, one request at a time with
a pause between them, keeps the page only if it returned its own content (some sjsu.edu
URLs redirect to the generic IT Service Desk page), and records the final URL and fetch
date in data/sources.yaml. `build` splits the saved text into overlapping chunks and
recreates the collection from nothing in a fixed order with fixed IDs, so two builds of
the same files give the same index.
"""

from __future__ import annotations

import argparse
import io
import re
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import yaml

from techassist.config import PROJECT_ROOT, load_settings

SOURCES_PATH = PROJECT_ROOT / "data" / "sources.yaml"
RAW_DIR = PROJECT_ROOT / "data" / "raw"

SERVICE_DESK_URL = "https://www.sjsu.edu/it/services/support/it-service-desk/index.php"
# A plain browser user agent: requests carry nothing that identifies the student or project.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
REQUEST_PAUSE_SECONDS = 1.5
MIN_PAGE_CHARS = 300  # less than this means the page did not return its own content

CHUNK_SIZE = 800
CHUNK_OVERLAP = 150
# A heading closes the current chunk once it holds at least this much text.
MIN_SECTION_CHARS = 200

_HEADING = re.compile(r"^#{1,6}\s")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


# --- Pure helpers (unit-tested) -------------------------------------------------------


def slugify(url: str) -> str:
    """A stable, filesystem-safe name for a page, taken from its URL path."""
    path = urlparse(url).path.strip("/")
    path = re.sub(r"(^|/)index\.php$", "", path)
    path = re.sub(r"\.php$", "", path)
    slug = re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-")
    return slug or urlparse(url).netloc.replace(".", "-")


def _normalise(url: str) -> str:
    parsed = urlparse(url)
    path = re.sub(r"index\.php$", "", parsed.path).rstrip("/")
    return f"{parsed.netloc.lower()}{path.lower()}"


def is_generic_redirect(requested: str, final: str) -> bool:
    """True when a page we asked for landed on the generic IT Service Desk page instead."""
    desk = _normalise(SERVICE_DESK_URL)
    return _normalise(final) == desk and _normalise(requested) != desk


def _split_long(block: str, limit: int) -> list[str]:
    """Split a block longer than `limit` on sentence ends, then on spaces if it must."""
    if len(block) <= limit:
        return [block]
    pieces: list[str] = []
    current = ""
    for sentence in _SENTENCE_END.split(block):
        while len(sentence) > limit:  # one very long sentence: cut on a space
            cut = sentence.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            if current:
                pieces.append(current)
                current = ""
            pieces.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if current and len(current) + 1 + len(sentence) > limit:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        pieces.append(current)
    return [p for p in pieces if p]


def _units(text: str, limit: int) -> list[str]:
    """Paragraphs and headings, in order, each at most `limit` characters."""
    units: list[str] = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [line.rstrip() for line in block.strip().splitlines() if line.strip()]
        # A heading inside a block becomes its own unit so it can open a chunk.
        paragraph: list[str] = []
        for line in lines:
            if _HEADING.match(line):
                if paragraph:
                    units.extend(_split_long("\n".join(paragraph), limit))
                    paragraph = []
                units.append(line)
            else:
                paragraph.append(line)
        if paragraph:
            units.extend(_split_long("\n".join(paragraph), limit))
    return units


def _tail(text: str, length: int) -> str:
    """The last `length` characters of `text`, starting at a word boundary."""
    tail = text[-length:]
    space = tail.find(" ")
    return tail[space + 1 :].strip() if 0 <= space < len(tail) - 1 else tail.strip()


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text on headings and paragraphs into chunks of about `size` characters.

    Each chunk after the first repeats the last ~`overlap` characters of the one before,
    so a step that straddles a boundary is still readable in one passage. A heading starts
    a new chunk with no overlap: a section begins clean.
    """
    if not text or not text.strip():
        return []
    chunks: list[str] = []
    body: list[str] = []
    carry = ""

    def current() -> str:
        return "\n\n".join(([carry] if carry else []) + body)

    for unit in _units(text, max(size - overlap, 1)):
        is_heading = bool(_HEADING.match(unit))
        text_so_far = current()
        if is_heading and body and len(text_so_far) >= MIN_SECTION_CHARS:
            chunks.append(text_so_far)
            body, carry = [], ""
        elif is_heading and not body:
            carry = ""
        elif body and len(text_so_far) + 2 + len(unit) > size:
            chunks.append(text_so_far)
            body, carry = [], _tail(text_so_far, overlap)
        body.append(unit)
    if body:
        chunks.append(current())
    return chunks


def chunk_records(source: dict, text: str) -> list[dict]:
    """Chroma records for one page: fixed IDs `<slug>-000`, `<slug>-001`, … and metadata."""
    records = []
    for number, chunk in enumerate(chunk_text(text)):
        chunk_id = f"{source['slug']}-{number:03d}"
        records.append(
            {
                "id": chunk_id,
                "document": chunk,
                "metadata": {
                    "title": source["title"],
                    "url": source["final_url"],
                    "category": source["category"],
                    "chunk_id": chunk_id,
                },
            }
        )
    return records


# --- Sources file -----------------------------------------------------------------------


def load_sources(path: Path = SOURCES_PATH) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return list(data.get("sources", []))


def save_sources(sources: list[dict], path: Path = SOURCES_PATH) -> None:
    header = (
        "# Official SJSU pages indexed by Spartan TechAssist.\n"
        "# Edit title/url/category by hand; `python -m techassist.rag.ingest fetch` fills in\n"
        "# final_url, slug, kind, chars, fetched and status.\n"
    )
    body = yaml.safe_dump({"sources": sources}, sort_keys=False, allow_unicode=True, width=100)
    path.write_text(header + body, encoding="utf-8")


# --- Fetch (network) ----------------------------------------------------------------------


def _extract_html(html: str, url: str) -> str:
    import trafilatura

    text = trafilatura.extract(
        html,
        url=url,
        output_format="markdown",
        include_formatting=True,
        include_comments=False,
        include_tables=True,
        include_links=False,
        favor_recall=True,
    )
    return (text or "").strip()


def _extract_pdf(content: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    pages = [(page.extract_text() or "").strip() for page in reader.pages]
    return "\n\n".join(p for p in pages if p)


def _page_title(html: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else ""


def fetch_one(client, source: dict) -> dict:
    """Download one page and save its text. Returns the source entry with fetch results."""
    entry = {k: source[k] for k in ("title", "url", "category") if k in source}
    try:
        response = client.get(source["url"])
    except Exception as error:  # network trouble is recorded, not raised
        return {**entry, "status": f"failed: {type(error).__name__}"}
    final_url = str(response.url)
    if response.status_code != 200:
        return {**entry, "status": f"failed: HTTP {response.status_code}"}
    if is_generic_redirect(source["url"], final_url):
        return {**entry, "status": "failed: redirected to the IT Service Desk page"}

    is_pdf = "pdf" in response.headers.get("content-type", "") or final_url.endswith(".pdf")
    text = _extract_pdf(response.content) if is_pdf else _extract_html(response.text, final_url)
    if len(text) < MIN_PAGE_CHARS:
        return {**entry, "status": f"failed: only {len(text)} characters of text"}

    slug = slugify(final_url)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / f"{slug}.txt").write_text(text + "\n", encoding="utf-8")
    return {
        **entry,
        "final_url": final_url,
        "page_title": "" if is_pdf else _page_title(response.text),
        "slug": slug,
        "kind": "pdf" if is_pdf else "html",
        "chars": len(text),
        "fetched": date.today().isoformat(),
        "status": "ok",
    }


def fetch_all(sources: list[dict]) -> list[dict]:
    import httpx

    results = []
    with httpx.Client(
        headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=45
    ) as client:
        for number, source in enumerate(sources):
            if number:
                time.sleep(REQUEST_PAUSE_SECONDS)
            result = fetch_one(client, source)
            print(f"{result['status']:<48} {source['url']}")
            results.append(result)
    return results


# --- Build (offline) ------------------------------------------------------------------------


def build_index(sources: list[dict], chroma_path: Path, collection_name: str) -> dict[str, int]:
    """Recreate the collection from the saved raw text. Returns chunk counts per slug."""
    from techassist.rag.retrieve import create_collection, open_client

    client = open_client(chroma_path)
    collection = create_collection(client, collection_name)
    counts: dict[str, int] = {}
    for source in sources:
        if source.get("status") != "ok":
            continue
        text = (RAW_DIR / f"{source['slug']}.txt").read_text(encoding="utf-8")
        records = chunk_records(source, text)
        if records:
            collection.add(
                ids=[r["id"] for r in records],
                documents=[r["document"] for r in records],
                metadatas=[r["metadata"] for r in records],
            )
        counts[source["slug"]] = len(records)
    return counts


def ensure_index(chroma_path: Path, collection_name: str,
                 sources: list[dict] | None = None) -> dict[str, int] | None:
    """Build the index from the committed page text if it is missing or empty.

    A fresh server (Streamlit Community Cloud) starts without data/chroma, which is
    gitignored. Returns the chunk counts when it built the index, None when one was there.
    """
    from techassist.rag.retrieve import open_client

    client = open_client(chroma_path)
    if collection_name in {c.name for c in client.list_collections()}:
        if client.get_collection(collection_name).count() > 0:
            return None
    return build_index(load_sources() if sources is None else sources, chroma_path,
                       collection_name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["fetch", "build"])
    args = parser.parse_args(argv)

    sources = load_sources()
    if args.command == "fetch":
        results = fetch_all(sources)
        save_sources(results)
        failed = [r for r in results if r["status"] != "ok"]
        print(f"{len(results) - len(failed)} fetched, {len(failed)} failed")
        return 1 if failed else 0

    settings = load_settings()
    counts = build_index(sources, settings.chroma_path, settings.chroma_collection)
    for slug, count in counts.items():
        print(f"{count:4d} chunks  {slug}")
    print(f"{sum(counts.values())} chunks from {len(counts)} sources -> {settings.chroma_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
