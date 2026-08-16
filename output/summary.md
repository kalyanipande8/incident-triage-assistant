# Incident Triage Assistant -- Benchmark Summary

**Portfolio demo, synthetic data.** This report summarizes a run of the rule-based classifier over 50+ simulated/synthetic incident log entries. No real production systems, logs, or companies are involved.

**Decision-support only:** every classification below is a *suggestion*. `requires_human_signoff` is `true` on every single result, and this tool takes no automated remediation action of any kind. A human reviewer must confirm the suggested diagnosis/action before anything is done.

## 7 Failure Modes

- `disk_full` -- 7/7 correctly classified
- `memory_leak` -- 9/9 correctly classified
- `network_timeout` -- 8/8 correctly classified
- `auth_failure` -- 4/7 correctly classified
- `service_crash` -- 6/8 correctly classified
- `config_error` -- 8/8 correctly classified
- `dependency_unavailable` -- 4/8 correctly classified

## Accuracy

- Incidents evaluated: **55**
- Correct classifications: **46/55**
- Accuracy: **83.6%** (target ~80%)

## Time-to-Diagnosis (simulated)

Baseline vs assisted times are illustrative, synthetic estimates for this demo (not measured from a real incident-response process). "Assisted" time still includes mandatory human review/confirmation time -- it is not a fully automated number.

- Baseline (manual) avg diagnosis time: **23.2 min**
- Assisted (classifier-suggested, human-confirmed) avg diagnosis time: **11.6 min**
- Estimated reduction: **50.1%** (target ~50%, i.e. roughly halved)

## Human Sign-Off

Every prediction in `output/benchmark_results.csv` carries `requires_human_signoff = True` and a `suggested_action` field. **No action is auto-executed.** This tool only classifies and recommends; a qualified human must review and explicitly approve before any remediation step is taken.
