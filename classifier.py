"""
classifier.py

A deterministic, explainable, rule-based / keyword classifier for the
incident-triage-assistant portfolio demo.

WHY RULE-BASED: for a triage/decision-support tool, explainability matters
more than squeezing out marginal accuracy from a black-box model. A
keyword/heuristic scorer lets every prediction be traced back to exactly
which words in the log line drove the call -- useful when a human has to
review and sign off on the suggestion.

*** THIS TOOL DOES NOT TAKE ANY AUTOMATED ACTION. ***
Every prediction includes requires_human_signoff = True and a
suggested_action string. Nothing in this module executes, remediates,
restarts, deletes, or otherwise touches any real system. It only reads a
log message (string in) and returns a classification (data out) for a
human responder to review.
"""

from dataclasses import dataclass, field

FAILURE_MODES = [
    "disk_full",
    "memory_leak",
    "network_timeout",
    "auth_failure",
    "service_crash",
    "config_error",
    "dependency_unavailable",
]

# Keyword -> weight per failure mode. Weights are hand-tuned heuristics,
# not learned from data. Longer/more-specific phrases get higher weight
# than generic single words to reduce cross-category confusion.
KEYWORD_WEIGHTS = {
    "disk_full": {
        "no space left on device": 5, "enospc": 5, "disk is full": 5,
        "filesystem is full": 4, "disk usage": 3, "disk space": 3,
        "cannot allocate new blocks": 4, "disk at": 2, "writes failing": 2,
        "critically low": 2,
    },
    "memory_leak": {
        "outofmemoryerror": 5, "oom killer": 5, "memory leak": 5,
        "heap exhausted": 4, "memory usage": 3, "rss grew": 4,
        "steady memory growth": 4, "heap": 2, "gc recovery": 3,
    },
    "network_timeout": {
        "timed out": 5, "timeout": 4, "tcp handshake": 4,
        "gateway timeout": 4, "504": 3, "latency spike": 3,
        "connection to upstream": 3, "retrying": 1,
    },
    "auth_failure": {
        "authentication failed": 5, "invalid credentials": 5,
        "401 unauthorized": 5, "failed login": 4, "token validation failed": 5,
        "expired jwt": 4, "certificate mismatch": 3, "credentials rejected": 4,
        "sso handshake failed": 4, "lockout": 2,
    },
    "service_crash": {
        "segmentation fault": 5, "core dumped": 5, "sigsegv": 5,
        "process exited unexpectedly": 5, "unhandled exception": 4,
        "process died": 4, "crashed": 3, "process restarted itself": 3,
        "worker crashed": 4,
    },
    "config_error": {
        "config parse error": 5, "invalid value for setting": 5,
        "malformed yaml": 5, "missing required field": 4,
        "deprecated config key": 3, "failed validation": 3,
        "conflicting settings": 4, "config": 1,
    },
    "dependency_unavailable": {
        "connection refused": 4, "health check failing": 4,
        "marking dependency down": 5, "503 service unavailable": 5,
        "unreachable": 3, "falling back to cached": 3, "downstream": 2,
        "requests queuing up": 3, "dependency": 1,
    },
}

DEFAULT_ACTIONS = {
    "disk_full": "Investigate disk usage on affected host (e.g. review largest files/log rotation); free up or expand storage.",
    "memory_leak": "Capture heap/memory profile, plan a controlled service restart, and investigate the suspected leak source.",
    "network_timeout": "Check network path/latency to the affected host or upstream service; review recent network or routing changes.",
    "auth_failure": "Verify credentials/token/cert validity for the affected user or service account; check recent auth config changes.",
    "service_crash": "Pull crash logs/core dump for the affected service; review recent deploys before considering a restart.",
    "config_error": "Review the referenced config file for syntax/required fields; validate against last known-good config.",
    "dependency_unavailable": "Check health/status of the downstream dependency; confirm whether it is a known outage before escalating.",
}


@dataclass
class Classification:
    predicted_failure_mode: str
    confidence: float
    reasoning: str
    suggested_action: str
    requires_human_signoff: bool = field(default=True, init=False)

    def __post_init__(self):
        # requires_human_signoff is ALWAYS true -- not configurable.
        # This tool only suggests; it never auto-executes remediation.
        object.__setattr__(self, "requires_human_signoff", True)


def classify(log_message: str) -> Classification:
    """
    Classify a single log message into one of the 7 FAILURE_MODES using
    keyword/phrase matching. Returns a Classification with a confidence
    score, a human-readable reasoning trace, and a suggested (NOT
    executed) next action.

    This is a heuristic, not a guarantee -- ambiguous or novel log
    messages may be misclassified or low-confidence, which is exactly
    why a human must review before any action is taken.
    """
    text = log_message.lower()

    scores = {mode: 0 for mode in FAILURE_MODES}
    hits = {mode: [] for mode in FAILURE_MODES}

    for mode, keywords in KEYWORD_WEIGHTS.items():
        for phrase, weight in keywords.items():
            if phrase in text:
                scores[mode] += weight
                hits[mode].append(phrase)

    best_mode = max(scores, key=lambda m: scores[m])
    best_score = scores[best_mode]

    if best_score == 0:
        # No keyword matched anything -- fall back to lowest-confidence
        # generic guess rather than silently failing.
        best_mode = "config_error"
        confidence = 0.15
        reasoning = "No strong keyword match found; defaulting to lowest-confidence fallback category."
    else:
        total = sum(scores.values()) or 1
        # confidence blends dominance of the top score with absolute
        # signal strength, capped to keep the tool from overclaiming
        # certainty (max 0.95).
        dominance = best_score / total
        confidence = round(min(0.95, 0.35 + 0.55 * dominance), 2)
        reasoning = (
            f"Matched keyword(s) {hits[best_mode]} associated with '{best_mode}' "
            f"(score {best_score} vs next-best "
            f"{sorted((s for m, s in scores.items() if m != best_mode), reverse=True)[0]})."
        )

    return Classification(
        predicted_failure_mode=best_mode,
        confidence=confidence,
        reasoning=reasoning,
        suggested_action=DEFAULT_ACTIONS[best_mode],
    )


if __name__ == "__main__":
    # Quick manual smoke test
    sample = "ERROR [order-api] request to api-03 timed out after 5000ms"
    result = classify(sample)
    print(f"Log: {sample}")
    print(f"Predicted: {result.predicted_failure_mode} (confidence {result.confidence})")
    print(f"Reasoning: {result.reasoning}")
    print(f"Suggested action (NOT auto-executed): {result.suggested_action}")
    print(f"requires_human_signoff: {result.requires_human_signoff}")
