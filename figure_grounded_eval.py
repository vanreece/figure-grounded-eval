#!/usr/bin/env python3
"""figure-grounded-eval — a cheap, judge-free sanity check for LLM evals on fact-heavy tasks.

LLM-as-judge scores are convenient but they conflate two different things: did the model get the
*facts* right, and did it *phrase* things the way the judge likes. On fact-dense tasks (finance,
science, anything with required numbers), you can cheaply separate those by asking a dumber question:
do the required figures actually *appear* in the answer?

This computes "grounded recall" — the fraction of a task's required figures that literally show up in
the model's answer, matched on significant digits (separator/decimal-insensitive). Use it alongside a
judge score, not instead of one: a big gap between "judge score" and "grounded recall" is a flag that
the judge is rewarding (or penalizing) framing rather than facts.

Honest about what it is: a heuristic. See LIMITATIONS in the README. Feedback/PRs very welcome.
"""
from __future__ import annotations
import re, json, argparse, sys

_YEAR = re.compile(r"^(19|20)\d\d$")
_FIG = re.compile(r"\$?\s?\d[\d,]*\.?\d*\s?(?:%|x\b|bps|K\b|M\b|m\b|bn\b|billion|million|thousand)?")
_UNIT = re.compile(r"[%$x]|bps|K\b|M\b|m\b|bn|illion")


def extract_figures(text: str) -> set[str]:
    """Pull the salient numeric figures out of a requirement/claim string.

    Keeps numbers that are either >=3 significant digits OR carry a unit ($, %, x, K/M/bn...).
    Drops bare years (1900-2099 with no unit) since they match almost anything.
    Returns normalized digit strings (commas/decimals stripped of separators but order kept).
    """
    out: set[str] = set()
    for m in _FIG.finditer(text):
        raw = m.group(0)
        digits = re.sub(r"[^\d.]", "", raw)
        core = digits.replace(".", "").lstrip("0")
        if not core:
            continue
        if _YEAR.match(digits.split(".")[0]) and len(core) <= 4 and not _UNIT.search(raw):
            continue  # bare year
        if len(core) >= 3 or _UNIT.search(raw):
            out.add(digits.rstrip("."))
    return out


def is_present(figure: str, answer_text: str) -> bool | None:
    """Is `figure` present in `answer_text`? Matches the significant-digit string,
    ignoring commas/periods/spaces. Returns None if the figure is too weak to test (<3 sig digits)."""
    core = figure.replace(",", "").replace(".", "").lstrip("0")
    if len(core) < 3:
        return None  # too weak to test reliably (e.g. "20", "1.0") -> excluded from scoring
    return core in re.sub(r"[,.\s]", "", answer_text)


def grounded_recall(answer_text: str, required: list[str]) -> dict:
    """required = list of requirement/claim strings (each may contain >=1 figure).
    Returns {recall, n_testable, hits, missing:[...]}."""
    figs: set[str] = set()
    for req in required:
        figs |= extract_figures(req)
    testable = {f for f in figs if len(f.replace(",", "").replace(".", "").lstrip("0")) >= 3}
    hits = {f for f in testable if is_present(f, answer_text)}
    missing = sorted(testable - hits)
    n = len(testable)
    return {"recall": round(len(hits) / n, 3) if n else None,
            "n_testable": n, "hits": len(hits), "missing": missing}


def _demo():
    required = [
        "States pension benefit obligation as $268,025K at March 31, 2024",
        "Reports revenue growth of 12.5% year over year",
        "Net debt proceeds of $742.3m after issuance costs",
    ]
    good = "Pension obligation was $268,025K (Mar 31 2024); revenue rose 12.5%; net proceeds $742.3 million."
    bad = "The company performed well, with solid growth and a healthy balance sheet."
    print("GOOD answer:", grounded_recall(good, required))
    print("BAD answer :", grounded_recall(bad, required))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Figure-grounded recall for LLM eval answers.")
    ap.add_argument("--input", help='JSON: {"required":[...claim strings...], "answer":"..."}; omit for demo')
    a = ap.parse_args()
    if not a.input:
        _demo(); sys.exit(0)
    data = json.load(open(a.input))
    print(json.dumps(grounded_recall(data["answer"], data["required"]), indent=2))
