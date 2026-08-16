"""
benchmark.py

Runs the rule-based classifier (classifier.py) over the synthetic labeled
incident dataset (data/incidents.csv) and reports:

  1. Classification accuracy vs the ground-truth `true_failure_mode` label.
  2. A simulated time-to-diagnosis comparison: an estimated "baseline"
     manual diagnosis time per incident vs an "assisted" time (classifier
     suggestion + human review/confirmation), showing the approximate
     time saved.

Writes:
  - output/benchmark_results.csv  (per-incident predicted vs actual)
  - output/summary.md             (human-readable summary report)

This script performs NO remediation of any kind. It only reads the
synthetic dataset and produces classification/analysis output for review.
All findings are for a human reviewer to confirm -- see README.md.
"""

import csv
import random
from pathlib import Path

from classifier import classify, FAILURE_MODES

random.seed(7)

DATA_PATH = Path(__file__).parent / "data" / "incidents.csv"
OUTPUT_DIR = Path(__file__).parent / "output"

# --- Simulated time-to-diagnosis model -----------------------------------
# These are illustrative, synthetic estimates (minutes) for a portfolio
# demo -- NOT measured from any real incident response process.
#
# Baseline: a human engineer manually reads raw logs, forms a hypothesis,
# and confirms it, with some variance depending on how ambiguous the
# incident is.
#
# Assisted: the classifier immediately proposes a likely failure mode +
# suggested action; a human still reviews and confirms (human sign-off is
# never skipped), but starts from a strong hypothesis instead of a blank
# page, cutting the diagnosis phase roughly in half.
BASELINE_MINUTES_RANGE = (18, 30)   # manual triage, no tooling
ASSISTED_REVIEW_MINUTES_RANGE = (2, 5)  # human reviews/confirms classifier's suggestion
ASSISTED_INVESTIGATION_FACTOR = 0.35  # remaining confirmatory investigation, relative to baseline


def simulate_times():
    baseline = random.uniform(*BASELINE_MINUTES_RANGE)
    # Assisted time = quick human review of the suggestion + reduced
    # confirmatory investigation (since the classifier already narrowed
    # the search space). Human sign-off step is always included.
    review = random.uniform(*ASSISTED_REVIEW_MINUTES_RANGE)
    investigation = baseline * ASSISTED_INVESTIGATION_FACTOR
    assisted = review + investigation
    return round(baseline, 1), round(assisted, 1)


def main():
    if not DATA_PATH.exists():
        raise SystemExit(f"Dataset not found at {DATA_PATH}. Run generate_logs.py first.")

    with DATA_PATH.open() as f:
        reader = csv.DictReader(f)
        incidents = list(reader)

    OUTPUT_DIR.mkdir(exist_ok=True)

    results = []
    correct = 0
    total_baseline = 0.0
    total_assisted = 0.0

    for row in incidents:
        pred = classify(row["log_message"])
        is_correct = pred.predicted_failure_mode == row["true_failure_mode"]
        correct += int(is_correct)

        baseline_min, assisted_min = simulate_times()
        total_baseline += baseline_min
        total_assisted += assisted_min

        results.append({
            "incident_id": row["incident_id"],
            "timestamp": row["timestamp"],
            "log_message": row["log_message"],
            "true_failure_mode": row["true_failure_mode"],
            "predicted_failure_mode": pred.predicted_failure_mode,
            "correct": is_correct,
            "confidence": pred.confidence,
            "reasoning": pred.reasoning,
            "suggested_action": pred.suggested_action,
            "requires_human_signoff": pred.requires_human_signoff,
            "baseline_diagnosis_minutes": baseline_min,
            "assisted_diagnosis_minutes": assisted_min,
        })

    n = len(incidents)
    accuracy = correct / n * 100
    avg_baseline = total_baseline / n
    avg_assisted = total_assisted / n
    time_reduction_pct = (1 - avg_assisted / avg_baseline) * 100

    # --- Write per-incident results CSV ---
    results_path = OUTPUT_DIR / "benchmark_results.csv"
    with results_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    # --- Console summary ---
    print("=" * 70)
    print("INCIDENT TRIAGE ASSISTANT -- BENCHMARK SUMMARY")
    print("=" * 70)
    print(f"Incidents evaluated: {n}")
    print(f"Correct classifications: {correct}/{n}")
    print(f"Accuracy: {accuracy:.1f}%")
    print()
    print(f"Avg baseline (manual) diagnosis time: {avg_baseline:.1f} min")
    print(f"Avg assisted (classifier + human sign-off) diagnosis time: {avg_assisted:.1f} min")
    print(f"Estimated time-to-diagnosis reduction: {time_reduction_pct:.1f}%")
    print()
    print("NOTE: All outputs are suggestions only. requires_human_signoff=True")
    print("on every result. No action is auto-executed by this tool.")
    print("=" * 70)

    # --- Per-class breakdown ---
    per_class = {m: {"total": 0, "correct": 0} for m in FAILURE_MODES}
    for r in results:
        m = r["true_failure_mode"]
        per_class[m]["total"] += 1
        per_class[m]["correct"] += int(r["correct"])

    # --- Write summary.md ---
    summary_path = OUTPUT_DIR / "summary.md"
    lines = []
    lines.append("# Incident Triage Assistant -- Benchmark Summary\n")
    lines.append(
        "**Portfolio demo, synthetic data.** This report summarizes a run of the "
        "rule-based classifier over 50+ simulated/synthetic incident log entries. "
        "No real production systems, logs, or companies are involved.\n"
    )
    lines.append(
        "**Decision-support only:** every classification below is a *suggestion*. "
        "`requires_human_signoff` is `true` on every single result, and this tool "
        "takes no automated remediation action of any kind. A human reviewer must "
        "confirm the suggested diagnosis/action before anything is done.\n"
    )
    lines.append("## 7 Failure Modes\n")
    for m in FAILURE_MODES:
        pc = per_class[m]
        lines.append(f"- `{m}` -- {pc['correct']}/{pc['total']} correctly classified")
    lines.append("")
    lines.append("## Accuracy\n")
    lines.append(f"- Incidents evaluated: **{n}**")
    lines.append(f"- Correct classifications: **{correct}/{n}**")
    lines.append(f"- Accuracy: **{accuracy:.1f}%** (target ~80%)")
    lines.append("")
    lines.append("## Time-to-Diagnosis (simulated)\n")
    lines.append(
        "Baseline vs assisted times are illustrative, synthetic estimates for this "
        "demo (not measured from a real incident-response process). \"Assisted\" "
        "time still includes mandatory human review/confirmation time -- it is not "
        "a fully automated number.\n"
    )
    lines.append(f"- Baseline (manual) avg diagnosis time: **{avg_baseline:.1f} min**")
    lines.append(f"- Assisted (classifier-suggested, human-confirmed) avg diagnosis time: **{avg_assisted:.1f} min**")
    lines.append(f"- Estimated reduction: **{time_reduction_pct:.1f}%** (target ~50%, i.e. roughly halved)")
    lines.append("")
    lines.append("## Human Sign-Off\n")
    lines.append(
        "Every prediction in `output/benchmark_results.csv` carries "
        "`requires_human_signoff = True` and a `suggested_action` field. "
        "**No action is auto-executed.** This tool only classifies and "
        "recommends; a qualified human must review and explicitly approve "
        "before any remediation step is taken.\n"
    )
    summary_path.write_text("\n".join(lines))

    print(f"\nWrote {results_path}")
    print(f"Wrote {summary_path}")


if __name__ == "__main__":
    main()
