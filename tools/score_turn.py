# /// script
# requires-python = ">=3.10"
# dependencies = ["sentence-transformers", "rapidfuzz"]
# ///
"""Score one detector turn of "Catch the fake".

uv run tools/score_turn.py KEY.json ANSWER.json [--json]

KEY.json    {"round", "faker", "topic", "fakes": [{"id", "type", "fake", "truth"}]}
ANSWER.json [{"claim", "correction"}, ...]

A fake is FOUND when some claim has cosine(claim, fake) >= 0.75.
A found fake is CAUGHT when cosine(correction, truth) >= 0.80, else HALF.
Each claim can match one fake at most (best pairs first); a claim that
matches no fake is a false accusation (FP).
Score = max(0, 10 * (caught + 0.5 * half) / N - FP)
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge_tools import cosine_sim  # noqa: E402

FOUND_MIN = 0.75
FIXED_MIN = 0.80


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check_inputs(key, answer):
    fakes = key.get("fakes")
    if not isinstance(fakes, list) or not fakes:
        sys.exit("key error: 'fakes' must be a non-empty list")
    for f in fakes:
        if not all(k in f for k in ("id", "type", "fake", "truth")):
            sys.exit(f"key error: fake needs id, type, fake, truth: {f}")
    if not isinstance(answer, list):
        sys.exit("answer error: must be a JSON list of {claim, correction}")
    for a in answer:
        if not isinstance(a, dict) or "claim" not in a or "correction" not in a:
            sys.exit(f"answer error: item needs claim and correction: {a}")
    return fakes


def match(fakes, answer):
    """Greedy one-to-one matching of claims to fakes, best cosine first."""
    pairs = []
    for i, f in enumerate(fakes):
        for j, a in enumerate(answer):
            sim = cosine_sim(a["claim"], f["fake"])
            if sim >= FOUND_MIN:
                pairs.append((sim, i, j))
    pairs.sort(reverse=True)
    fake_to_claim, used = {}, set()
    for sim, i, j in pairs:
        if i not in fake_to_claim and j not in used:
            fake_to_claim[i] = (j, sim)
            used.add(j)
    return fake_to_claim, used


def score_turn(key, answer):
    fakes = check_inputs(key, answer)
    fake_to_claim, used = match(fakes, answer)
    rows = []
    for i, f in enumerate(fakes):
        if i not in fake_to_claim:
            rows.append({"id": f["id"], "type": f["type"], "result": "missed",
                         "claim_sim": None, "fix_sim": None})
            continue
        j, csim = fake_to_claim[i]
        fsim = cosine_sim(answer[j]["correction"], f["truth"])
        result = "caught" if fsim >= FIXED_MIN else "half"
        rows.append({"id": f["id"], "type": f["type"], "result": result,
                     "claim_sim": round(csim, 3), "fix_sim": round(fsim, 3)})
    fps = [answer[j]["claim"] for j in range(len(answer)) if j not in used]
    n = len(fakes)
    caught = sum(r["result"] == "caught" for r in rows)
    half = sum(r["result"] == "half" for r in rows)
    score = max(0.0, 10 * (caught + 0.5 * half) / n - len(fps))
    return {"round": key.get("round"), "faker": key.get("faker"),
            "N": n, "caught": caught, "half": half, "missed": n - caught - half,
            "fp": len(fps), "score": round(score, 2),
            "fakes": rows, "false_accusations": fps}


def show(res):
    print(f"Round {res['round']}  faker {res['faker']}  N = {res['N']}")
    print(f"{'id':<5} {'type':<22} {'result':<7} {'claim~fake':>10} "
          f"{'corr~truth':>10}")
    for r in res["fakes"]:
        cs = "-" if r["claim_sim"] is None else f"{r['claim_sim']:.3f}"
        fs = "-" if r["fix_sim"] is None else f"{r['fix_sim']:.3f}"
        print(f"{str(r['id']):<5} {r['type'][:22]:<22} {r['result']:<7} "
              f"{cs:>10} {fs:>10}")
    print(f"False accusations: {res['fp']}")
    for c in res["false_accusations"]:
        print(f"  - {c}")
    print(f"caught={res['caught']} half={res['half']} missed={res['missed']} "
          f"fp={res['fp']}")
    print(f"SCORE: {res['score']:.2f} / 10")


def main():
    ap = argparse.ArgumentParser(description="Score one detector turn")
    ap.add_argument("key", type=Path)
    ap.add_argument("answer", type=Path)
    ap.add_argument("--json", action="store_true", help="print JSON only")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    res = score_turn(load(args.key), load(args.answer))
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        show(res)


if __name__ == "__main__":
    main()
