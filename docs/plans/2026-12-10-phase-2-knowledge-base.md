# Phase 2: Knowledge Base Implementation Plan

> **For agentic workers:** Steps use checkbox (`- [ ]`) syntax for tracking. Executed inline in the build session.

**Goal:** A rebuildable Chroma index of 5–10 official SJSU IT pages, a `retrieve()` function the Knowledge agent can call, a retrieval eval with hit@1/hit@3, and a calibrated `RETRIEVAL_MIN_SCORE`.

**Architecture:** Two steps with a committed hand-off between them. `ingest fetch` (network) downloads each page in `data/sources.yaml`, extracts the main text and writes `data/raw/<slug>.txt` plus the final URL, title and fetch date back into the YAML. `ingest build` (offline) chunks the raw files and rebuilds the Chroma collection from nothing, in a fixed order with fixed IDs, so two builds give the same index. `retrieve()` embeds the question with the same default ONNX model and turns cosine distance into a score.

**Tech Stack:** httpx, trafilatura (HTML), pypdf (PDF), chromadb 1.5.9 `PersistentClient` with `configuration={"hnsw": {"space": "cosine"}}`, default ONNX `all-MiniLM-L6-v2`, PyYAML, pytest.

**Spec:** `BUILD_PROMPT.md`, Phase 2 (RAG 1–7, 10).

## Global Constraints

- Only public, official sjsu.edu pages (blogs.sjsu.edu counts). No student records, no credentials.
- Generic browser user agent, at least 1 s between requests; nothing in requests names the student or the project.
- A page is kept only if it returns its own content. A redirect to the generic IT Service Desk page is a failure.
- 5–10 sources, at least two per in-scope category; GENERAL holds the IT Service Desk page.
- Chunks of about 800 characters with about 150 characters of overlap, split on headings and paragraphs.
- Chroma metadata per chunk: `{title, url, category, chunk_id}`.
- score = 1 − cosine distance. Category filter = that category plus GENERAL; empty result falls back to all.
- Targets: hit@3 ≥ 80% on ≥ 15 cases; threshold from ≥ 10 in-scope and ≥ 10 off-topic questions.

---

### Task 1: Verify the seed list

- [ ] Probe all 10 seeds and the spare with a generic user agent, 1.2 s apart; record status, final URL and title
- [ ] Replace any failure with another official page in the same category
- [ ] Write `data/sources.yaml` (title, url, category; fetch fills in final_url, fetched, slug, kind)

### Task 2: Chunking and helpers (test first)

**Files:** `techassist/rag/ingest.py`, `tests/test_ingest.py`

**Produces:** `slugify(url) -> str`, `chunk_text(text, size=800, overlap=150) -> list[str]`, `is_generic_redirect(requested, final) -> bool`, `chunk_records(source, text) -> list[dict]`

- [ ] Tests: slug is stable and filesystem-safe; no chunk exceeds `size` + slack; consecutive chunks share ~`overlap` characters; a heading starts a new chunk; short text gives one chunk; empty text gives none; every word of the input appears in some chunk; redirect to the service desk page is flagged unless that page was requested
- [ ] Run: fail. Implement. Run: pass.

### Task 3: Fetch and build commands

- [ ] `python -m techassist.rag.ingest fetch`: download, extract (trafilatura markdown for HTML, pypdf for PDF), save raw text, update YAML
- [ ] `python -m techassist.rag.ingest build`: delete and recreate the collection, add chunks sorted by source then chunk number
- [ ] Test (slow, uses the ONNX model): building twice from the same raw files gives identical IDs, documents, metadata and query results; every source has at least one chunk

### Task 4: Retrieval (test first)

**Files:** `techassist/rag/retrieve.py`, `tests/test_retrieve.py`

**Produces:** `Passage(text, title, url, category, chunk_id, score)`, `score_from_distance(d) -> float`, `category_where(category) -> dict | None`, `retrieve(query, category=None, k=4) -> list[Passage]`

- [ ] Tests: score = 1 − distance; filter includes GENERAL; UNKNOWN/None means no filter; results sorted by score; category filter keeps only that category and GENERAL; a category with no chunks falls back to all
- [ ] Run: fail. Implement. Run: pass.

### Task 5: Retrieval eval

**Files:** `eval/retrieval_cases.yaml`, `eval/retrieval_eval.py`, `tests/test_retrieval_eval.py`, `eval/results/retrieval.md`

- [ ] ≥ 15 student-style questions, each with its expected source URL, spread over the three categories
- [ ] `hit_at_k(urls, expected, k)` tested first; the script writes hit@1, hit@3 and every miss to `eval/results/retrieval.md`
- [ ] The test asserts hit@3 ≥ 0.80

### Task 6: Threshold calibration

**Files:** `eval/threshold_questions.yaml`, `eval/calibrate_threshold.py`, `eval/results/threshold.md`

- [ ] `pick_threshold(in_scores, off_scores) -> float` tested first: the cutoff with the fewest misclassified questions, midway between neighbouring scores, ties broken by the widest margin
- [ ] Score ≥ 10 in-scope and ≥ 10 off-topic questions; write both distributions and the choice
- [ ] Set `DEFAULT_MIN_SCORE` and `.env.example` to the chosen value; log it in `docs/decisions.md`

### Task 7: Check and commit

- [ ] Full pytest run; index has chunks from every source; hit@3 meets target or misses explained; threshold recorded
- [ ] Commit "phase 2: knowledge base", push, report in ≤ 5 lines
