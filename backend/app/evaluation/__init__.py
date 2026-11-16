"""Evaluation / benchmarking (Phase 13)."""

from .metrics import aggregate, faithfulness, score_ranking, score_retrieval
from .questions import GOLD_QUESTIONS, GoldQuestion, get_questions
from .runner import load_results, run_benchmark, save_results

__all__ = [
    "aggregate",
    "faithfulness",
    "score_ranking",
    "score_retrieval",
    "GOLD_QUESTIONS",
    "GoldQuestion",
    "get_questions",
    "load_results",
    "run_benchmark",
    "save_results",
]
