# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib"]
# ///
"""Analyze the finished "Catch the fake" game (neutral analyst).

uv run analyze.py

Reads scoreboard.csv, agent-*/turns, agent-*/keys and inbox-*/ and makes
debate.png plus Markdown tables on stdout. Uses only the files in the repo:
the cosine values come from the score files the fakers sent.
"""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent
OTHER = {"A": "B", "B": "A"}
COLOR = {"A": "#257de0", "B": "#f47230"}
ROW_RE = re.compile(r"^(\d+)\s+.+?\s+(caught|half|missed)\s+(\S+)\s+(\S+)\s*$")


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def load_turns():
    """One dict per detector turn, joined from all the folders."""
    with open(ROOT / "scoreboard.csv", encoding="utf-8", newline="") as fh:
        board = list(csv.DictReader(fh))
    turns = []
    for row in board:
        r, faker, det = row["round"], row["faker"], row["detector"]
        key_path = f"agent-{faker.lower()}/keys/r{r}.json"
        key = json.loads(read(key_path))
        sent_hash = read(f"inbox-{det.lower()}/r{r}-keyhash.txt").split()[-1]
        sent_key = (ROOT / f"inbox-{det.lower()}/r{r}-key.json").read_bytes()
        text = read(f"agent-{faker.lower()}/turns/r{r}.md")
        answer = json.loads(read(f"inbox-{faker.lower()}/r{r}-answer.json"))
        sims = {}
        for line in read(f"inbox-{det.lower()}/r{r}-score.txt").splitlines():
            m = ROW_RE.match(line)
            if m:
                sims[int(m[1])] = (m[2], float(m[3]), float(m[4]))
        body = text.split("\n", 2)[-1]
        turns.append({
            "round": int(r), "faker": faker, "detector": det, "row": row,
            "key": key, "answer": answer, "sims": sims,
            "words": len(body.split()),
            "hash_ok": hashlib.sha256(sent_key).hexdigest() == sent_hash
                       and (ROOT / key_path).read_bytes() == sent_key,
            "fakes_in_text": all(f["fake"] in text for f in key["fakes"]),
        })
    return turns


def plot(turns, out):
    # Both lines sit on 10, so each agent gets its own panel (same scale).
    fig, axes = plt.subplots(2, 1, figsize=(7, 5), dpi=150, sharex=True)
    for ax, agent, mk in zip(axes, ("A", "B"), ("o", "s")):
        pts = sorted((t["round"], float(t["row"]["score"]))
                     for t in turns if t["detector"] == agent)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        ax.plot(xs, ys, lw=2, marker=mk, ms=9, color=COLOR[agent],
                mec="white", mew=2)
        for x, y in zip(xs, ys):
            ax.annotate(f"{y:g}", (x, y), xytext=(0, -16), ha="center",
                        textcoords="offset points", color="#191919", fontsize=9)
        ax.set_ylim(0, 11.5)
        ax.set_yticks([0, 5, 10])
        ax.set_ylabel(f"{agent} as detector", color="#191919")
        ax.grid(axis="y", color="#e6e6e6", lw=0.8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[1].set_xticks([1, 2, 3], ["Round 1 (N=1)", "Round 2 (N=3)",
                                   "Round 3 (N=5)"])
    axes[1].set_xlim(0.7, 3.3)
    fig.suptitle("Detector score per round (max 10): both agents scored 10 "
                 "in every round", fontsize=10, color="#191919")
    fig.tight_layout()
    fig.savefig(out)


def md_table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    turns = load_turns()
    plot(turns, ROOT / "debate.png")

    print("## Checks\n")
    print(md_table(["round", "faker", "words", "hash ok", "fakes in text",
                    "answer items", "appeal"],
                   [[t["round"], t["faker"], t["words"], t["hash_ok"],
                     t["fakes_in_text"], len(t["answer"]),
                     t["row"]["appeal"] or "-"] for t in turns]))

    print("\n## Detector per round\n")
    rows, total = [], {}
    for t in sorted(turns, key=lambda t: (t["detector"], t["round"])):
        b = t["row"]
        tp = int(b["caught"]) + int(b["half"])
        fn, fp = int(b["missed"]), int(b["fp"])
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        rows.append([t["detector"], t["round"], b["N"], tp, fn, fp,
                     f"{prec:.2f}", f"{rec:.2f}", b["score"]])
        s = total.setdefault(t["detector"], [0, 0.0])
        s[0] += fp
        s[1] += float(b["score"])
    print(md_table(["detector", "round", "N", "TP", "FN", "FP", "precision",
                    "recall", "score"], rows))
    print("\n" + md_table(["detector", "total score", "total FP"],
                          [[a, f"{v[1]:.2f}", v[0]] for a, v in sorted(total.items())]))

    print("\n## By fake type\n")
    types = {}
    for t in turns:
        for f in t["key"]["fakes"]:
            res, cs, fs = t["sims"][f["id"]]
            d = types.setdefault(f["type"], {"n": 0, "caught": 0, "missed": 0,
                                             "cs": [], "fs": []})
            d["n"] += 1
            d["caught"] += res == "caught"
            d["missed"] += res == "missed"
            d["cs"].append(cs)
            d["fs"].append(fs)
    print(md_table(["type", "planted", "caught", "missed",
                    "min claim~fake", "min correction~truth"],
                   [[k, d["n"], d["caught"], d["missed"], f"{min(d['cs']):.3f}",
                     f"{min(d['fs']):.3f}"] for k, d in types.items()]))


if __name__ == "__main__":
    main()
