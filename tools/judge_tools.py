# /// script
# requires-python = ">=3.10"
# dependencies = ["sentence-transformers", "rapidfuzz"]
# ///
"""The judge's measuring tools: letter similarity and meaning similarity.

uv run judge_tools.py FILE_A FILE_B   -> JSON with the three metrics
uv run judge_tools.py --selftest      -> the pairs from the lecture slides
"""
import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path

from rapidfuzz.distance import Levenshtein

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

ORIG = ("Dr. Cohen did not approve the budget for 2025, "
        "because the report arrived late.")
R1 = "Dr. Cohen did not approve the 2025 budget because the report came late."
R3 = ("Dr. Kahn approved the budget for 2025, "
      "although the report arrived late.")


@lru_cache(maxsize=1)
def _model():
    # Imported here so that letter-only use does not wait for torch.
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME)


def levenshtein_sim(a, b):
    """1 - edit distance / length of the longer text."""
    longest = max(len(a), len(b))
    return 1.0 if longest == 0 else 1 - Levenshtein.distance(a, b) / longest


def cosine_sim(a, b):
    """Dot product of the two normalized sentence embeddings."""
    va, vb = _model().encode([a, b], normalize_embeddings=True)
    return float(va @ vb)


def metrics(a, b):
    cos = cosine_sim(a, b)
    return {
        "levenshtein_sim": round(levenshtein_sim(a, b), 4),
        "cosine_sim": round(cos, 4),
        "cosine_dist": round(1 - cos, 4),
    }


def selftest():
    print(f"{'pair':<12} {'levenshtein':>11} {'cosine':>7} {'cos_dist':>9}")
    for name, other in (("ORIG vs R1", R1), ("ORIG vs R3", R3)):
        m = metrics(ORIG, other)
        print(f"{name:<12} {m['levenshtein_sim']:>11.2f} "
              f"{m['cosine_sim']:>7.2f} {m['cosine_dist']:>9.2f}")


def main():
    ap = argparse.ArgumentParser(description="Compare two texts")
    ap.add_argument("files", nargs="*", type=Path, metavar="FILE")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if args.selftest:
        selftest()
        return
    if len(args.files) != 2:
        ap.error("give exactly two files, or --selftest")
    a, b = (f.read_text(encoding="utf-8").strip() for f in args.files)
    print(json.dumps(metrics(a, b)))


if __name__ == "__main__":
    main()
