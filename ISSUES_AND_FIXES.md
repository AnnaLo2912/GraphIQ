# GraphIQ — Issues & Fixes

Retrieval was returning math-notation noise (`A`, `D`, `E`, `#{ a | ϕ}`) instead of
real concepts (`GraphRAG`, `LightRAG`, `RAG`). This document lists every issue
found, the root cause, and the fix applied.

---

## Issue 1 — Extraction emitted noise entities

**Symptom:** the knowledge graph contained thousands of junk entity names:
single letters (`A`, `D`, `E`), math fragments (`#{ a | ϕ}`, `E*`, `D(·)`, `?y`),
and sentence fragments (`A.`, `D.`).

**Root cause:** Gemma 3 4B was asked to extract "entities" from math-heavy
research-paper text with no constraints, so it happily returned LaTeX/notation
fragments. Nothing on the way into the graph rejected them.

**Fix:**

1. **Prompt hardening** — `backend/app/llm/extraction.py` `USER_TEMPLATE` now
   explicitly forbids single letters, math symbols/variables, punctuation-only
   strings, and sentence fragments as entities.
2. **Validation filter** — new `is_valid_entity(name)` predicate in
   `backend/app/llm/extraction.py` (exported as
   `app.llm.extraction.is_valid_entity`) rejects:
   - names with fewer than 2 alphanumeric characters (`A`, `x`, `E*`),
   - symbol-dominated strings (`#{ a | ϕ}`, `D(·)`, `?y`),
   - multi-token names where every token is a single letter.
   It keeps real concepts (`GraphRAG`, `Knowledge Graph`) and short acronyms
   (`RAG`, `EM`, `AR`).
3. **Applied at three layers:**
   - `_validate()` in `extraction.py` — drops noise entities *and* relationships
     whose endpoints are noise, at extraction time.
   - `write_extraction_record()` in `backend/app/graph/graph_builder.py` —
     filters again at graph-write time, so **existing** extraction JSON files
     are cleaned without re-running the (hours-long) LLM extraction.
   - `fetch_entity_names()` in `backend/app/retrieval/entity_linker.py` —
     never even offers noise names to the matcher.

---

## Issue 2 — Substring matching made every short entity "match"

**Symptom:** for the query *"How does GraphRAG relate to RAG?"* the linker
returned `A`, `D`, `E`, `Es`, `D(·)`… — entities with zero relevance.

**Root cause:** `match_entities()` used raw substring search on the normalized
query:

```python
if norm_name in norm_query:   # "a" in "how does graphrag relate to rag" → True
    matched.append(name)
```

Any 1–2 character entity is a substring of almost any longer word, so noise
matched everything. Results were also returned in graph order (alphabetical),
so `#{ a | ϕ}`, `A`, `A.`, `D`… filled the `max_entities=10` cap before any
real concept could appear.

**Fix** — `backend/app/retrieval/entity_linker.py` rewritten:

- **Word-boundary matching:** the entity must appear as a whole token sequence
  in the query (`" graphrag "` inside `" how does graphrag relate to rag "`),
  not as an arbitrary substring.
- **Noise entities never match:** `_score_entity()` returns 0 for anything
  `is_valid_entity()` rejects.
- **Relevance ranking:** whole-name hits (score `100 + len`) outrank loose
  token-overlap hits (score `50 + token_len`); longer/more specific names win
  ties. Real concepts now surface first instead of alphabetical junk.
- **Generic-word guard:** standalone matches on `systems`, `models`,
  `methods`… are rejected (they only count inside multi-word names like
  `RAG systems`).
- **Case-variant dedup:** `RAG` and `rag` collapse to one match.

---

## Issue 3 — Graph built from dirty extractions

**Symptom:** even with a fixed linker, Neo4j still held 4 065 entities of which
a large fraction were noise; evidence chunks reported `mentions ['A']`.

**Root cause:** the Phase 5 build wrote whatever the extraction files contained.

**Fix:** graph rebuilt with the filtered writer:

```text
python -m scripts.build_knowledge_graph --clear
→ 566 chunks, 4 126 relationships, 3 952 entities, 3 451 entity-entity triples
```

(113 noise entities and their relationships removed. Re-run is safe — the build
is MERGE-based/idempotent.)

---

## Issue 4 — Unicode crash at the end of the graph build

**Symptom:** `build_knowledge_graph` finished writing, then died with:

```text
UnicodeEncodeError: 'charmap' codec can't encode character '\u03d5'
  File "scripts/build_knowledge_graph.py", line 100, in main
```

**Root cause:** Windows console defaults to `cp1252`, which cannot encode math
symbols that survived in old entity names; `print()` raised after the DB work
was already done.

**Fix:** diagnostic `print()` calls in
`backend/scripts/build_knowledge_graph.py` and
`backend/scripts/query_graph.py` now use `!r` (repr), which escapes non-ASCII
safely. Run scripts with `$env:PYTHONIOENCODING='utf-8'` for full UTF-8 output.

---

## Issue 5 — Tests encoded the old (buggy) behaviour

**Symptom:** after the fixes, 3 tests failed because they used `A` / `B` as
valid entities.

**Root cause:** tests were written against the unfiltered behaviour.

**Fix** — tests updated to reflect intended behaviour:

- `tests/test_extraction.py`: new `test_is_valid_entity_rejects_single_letters_and_math_noise`,
  `test_is_valid_entity_accepts_real_concepts_and_acronyms`,
  `test_validate_drops_noise_entities_and_their_relationships`; fixtures switched
  from `A`/`B` to `GraphRAG`/`RAG`.
- `tests/test_graph_build.py`: new `test_write_extraction_record_skips_noise_entities`;
  unsafe-relation test now uses real entity names.

**Result: 74 passed, 0 failed.**

---

## Before / after (same three queries)

| Query | Before (matched) | After (matched) |
|---|---|---|
| How does GraphRAG relate to RAG? | `#{ a \| ϕ}`, `A`, `A.`, `D`, `D(·)`, `E`, `ES`, `Es`, `E∗`… | **`GraphRAG`, `RAG`** |
| What are the limitations of RAG systems? | `#{ a \| ϕ}`, `?y`, `A`, `AR`, `EM`, `G`, `H`… | **`RAG systems`, `RAG`** |
| How does LightRAG improve upon traditional RAG? | `A`, `D`, `D(·)`, `E`, `ES`… | **`LightRAG`, `RAG`** |

Sample edges after the fix:

```text
(GraphRAG)  -[IS_A]->           (RAG)
(GraphRAG)  -[PROPOSES]->       (RAG)
(RAG systems)-[HAS_LIMITATIONS]-> (flat data representations)
(RAG systems)-[HAS_LIMITATIONS]-> (contextual awareness)
(LightRAG)  -[USES]->           (graph structures)
```

---

## Files changed

| File | Change |
|---|---|
| `backend/app/llm/extraction.py` | `is_valid_entity()`, prompt rules, `_validate()` filtering |
| `backend/app/retrieval/entity_linker.py` | word-boundary match, ranking, generic/case guards, noise filter |
| `backend/app/graph/graph_builder.py` | filter noise entities & relationship endpoints at write time |
| `backend/scripts/build_knowledge_graph.py` | Unicode-safe printing |
| `backend/scripts/query_graph.py` | Unicode-safe printing |
| `backend/tests/test_extraction.py` | noise-filter tests, fixtures updated |
| `backend/tests/test_graph_build.py` | noise-skip test, fixtures updated |

## Verification

```bash
cd backend
python -m pytest tests/ -q                 # 74 passed
python -m scripts.build_knowledge_graph --clear   # rebuild clean graph
python -m scripts.query_graph "How does GraphRAG relate to RAG?"
```

---

## Known remaining limitations (not bugs, next-phase work)

1. **Edge fan-out is large** for hub entities (`RAG` has ~700 edges) — fine for
   retrieval, but a future "top-k edges by relevance" cap would help generation.
2. **Keyword matching only** — Phase 8 (embeddings) will replace/augment the
   keyword linker for paraphrased questions ("why does retrieval fail?").
3. **Some extraction noise survives** (e.g. `8k`, `10747`, dates) — these pass
   `is_valid_entity` because they are multi-character; a corpus-level frequency
   or type filter is the natural next step.
