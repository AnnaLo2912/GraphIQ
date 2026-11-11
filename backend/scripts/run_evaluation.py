"""Phase 13 — run the benchmark: retrieval + answer quality across modes.

Scores every mode (vector / graph / hybrid) against the gold question set in
``app/evaluation/questions.py``, optionally generates grounded answers for a
faithfulness score, and writes the results to
``data/processed/evaluation/results.json`` (served by
``GET /api/evaluation/results`` and rendered on the Evaluation page).

Run from the ``backend/`` directory (venv active):

    python -m scripts.run_evaluation

Optional flags:

    --modes vector graph hybrid   modes to benchmark (default: all three)
    --top-k N                     retrieval depth per question (default 5)
    --skip-generation             retrieval metrics only (much faster; no
                                  faithfulness scores)
    --limit N                     first N gold questions only
    --out PATH                    alternate results file
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.evaluation import run_benchmark  # noqa: E402
from app.evaluation.questions import get_questions  # noqa: E402


def _fmt(value: float | None, digits: int = 3) -> str:
    if value is None:
        return "  n/a"
    return f"{value:.{digits}f}"


async def main(modes: list[str], top_k: int, generate: bool, limit: int | None,
               out: str | None) -> None:
    questions = get_questions()
    if limit is not None:
        questions = questions[:max(1, limit)]

    print(f"GraphIQ benchmark — {len(questions)} questions, top_k={top_k}, "
          f"modes={','.join(modes)}, generation={'on' if generate else 'off'}")
    print("Services: Neo4j + Chroma index" + (" + Ollama" if generate else ""))

    payload = await run_benchmark(
        modes=modes,
        top_k=top_k,
        generate=generate,
        questions=questions,
        path=Path(out) if out else None,
    )

    header = (f"{'mode':<8} {'hit@k':>7} {'recall':>7} {'faith':>7} "
              f"{'latency':>10} {'n':>4}")
    print(f"\n{header}\n{'-' * len(header)}")
    for run in payload["runs"]:
        latency = f"{run['avg_latency_ms']:.0f} ms"
        print(f"{run['mode']:<8} {_fmt(run['hit_at_k']):>7} "
              f"{_fmt(run['recall']):>7} {_fmt(run['faithfulness']):>7} "
              f"{latency:>10} {run['n_questions']:>4}")

    from app.evaluation.runner import DEFAULT_RESULTS_PATH

    saved = out or str(DEFAULT_RESULTS_PATH)
    print(f"\nSaved -> {saved}")
    print("View  -> Evaluation page (GET /api/evaluation/results)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run the GraphIQ retrieval/answer benchmark (Phase 13).")
    parser.add_argument("--modes", nargs="+", default=["vector", "graph", "hybrid"],
                        choices=["vector", "graph", "hybrid"],
                        help="which modes to benchmark (default: all)")
    parser.add_argument("--top-k", type=int, default=5,
                        help="retrieval depth per question (default 5)")
    parser.add_argument("--skip-generation", action="store_true",
                        help="skip LLM answers (no faithfulness metric)")
    parser.add_argument("--limit", type=int, default=None,
                        help="benchmark only the first N questions")
    parser.add_argument("--out", default=None,
                        help="alternate results file path")
    args = parser.parse_args()
    asyncio.run(main(
        modes=args.modes,
        top_k=args.top_k,
        generate=not args.skip_generation,
        limit=args.limit,
        out=args.out,
    ))
