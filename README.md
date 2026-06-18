# figure-grounded-eval

A tiny, judge-free sanity check for LLM evals on **fact-heavy tasks**.

## Why

LLM-as-judge scoring is convenient, but a single scalar score quietly mixes two different things:
**did the model get the facts right**, and **did it phrase things the way the judge likes**. On
fact-dense tasks — finance, science, anything where the answer hinges on specific numbers — you can
cheaply separate those by asking a much dumber question:

> Do the required figures actually *appear* in the answer?

This computes **grounded recall**: the fraction of a task's required figures that literally show up in
the model's answer (matched on significant digits, separator/decimal-insensitive). Use it *alongside* a
judge score, not instead of one. A large gap between the judge's score and the grounded recall is a flag
that the judge is rewarding or penalizing **framing** rather than **facts**.

This came out of a small benchmark reproduction where a chunk of a measured "improvement" turned out to be
figure-presence the judge was crediting (or missing) rather than a real difference in the answers. Grounding
the score on whether the numbers were actually there separated the real recall from the judge artifact. This
little script is that check, pulled out so it's reusable.

## Use

```bash
# demo
python figure_grounded_eval.py

# your data
python figure_grounded_eval.py --input task.json
# task.json: {"required": ["...claim strings with figures..."], "answer": "model answer text"}
```

Or import it:

```python
from figure_grounded_eval import grounded_recall
grounded_recall(answer_text, ["States revenue as $268,025K ...", "12.5% YoY growth", ...])
# -> {"recall": 0.67, "n_testable": 3, "hits": 2, "missing": ["12500"]}
```

## Limitations (it's a heuristic — please read)

- **Numeric, English-ish.** It matches digit strings. Figures written as words ("two hundred sixty-eight
  million") won't match; neither will a value rounded differently than the reference.
- **False positives, concretely.** Matching is on significant digits with separators stripped, so it's
  **magnitude- and unit-blind**: `$268,025K` and `$268,025` both reduce to `268025`, and `12.5`, `125`, and
  `1.25` all collapse to `125`. It also matches substrings, so `268025` can hit inside a longer number. It
  checks that the *digits appear*, not that the *value is right or used in the right place*.
- **Presence ≠ correctness.** "The number appears" is weaker than "the claim is right." This is a cheap
  *complement* to judging, not a replacement.
- **Sub-3-significant-digit figures are skipped** (e.g. "20", "1.0") — too weak to match reliably, so they're
  excluded from the denominator rather than counted as misses.

So: a fast, transparent gut-check that's hard to game on framing — not a scorer. If it's wrong for your case,
it'll be obviously wrong, which is kind of the point.

**Feedback and PRs welcome** — especially on the figure-extraction heuristics and on cases where presence and
correctness come apart. I'd genuinely like to know where it breaks.
