"""
generate_logs.py

Generates a synthetic (fake) dataset of IT/systems incident log entries for
the incident-triage-assistant portfolio demo.

IMPORTANT: All data produced here is 100% synthetic / made up for demo
purposes. It does not reflect any real company, system, or incident.

Each row = one simulated incident with:
  - incident_id
  - timestamp
  - log_message   (a short synthetic log/alert snippet)
  - true_failure_mode  (ground-truth label, used only for benchmarking)

7 failure modes:
  disk_full, memory_leak, network_timeout, auth_failure,
  service_crash, config_error, dependency_unavailable

Some log messages are deliberately noisy/ambiguous (borrow phrasing from a
neighboring category, or are terse/vague) so that the classifier does not
trivially hit 100% accuracy -- this mirrors real-world triage ambiguity.
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(42)

FAILURE_MODES = [
    "disk_full",
    "memory_leak",
    "network_timeout",
    "auth_failure",
    "service_crash",
    "config_error",
    "dependency_unavailable",
]

# Templates per failure mode. {host}, {svc}, {pct}, {ms}, {code}, {user},
# {path}, {dep} get substituted for variety.
TEMPLATES = {
    "disk_full": [
        "ERROR [{host}] write failed: No space left on device (/{path})",
        "WARN  [{host}] disk usage at {pct}% on /var/log, approaching limit",
        "CRIT  [{host}] filesystem / is full, cannot allocate new blocks",
        "ERROR [{svc}] failed to write checkpoint: ENOSPC on {path}",
        "ALERT [{host}] disk space critically low ({pct}% used), writes failing",
    ],
    "memory_leak": [
        "WARN  [{svc}] memory usage climbing steadily, now at {pct}% of heap",
        "ERROR [{host}] OutOfMemoryError in {svc}, heap exhausted after {ms}ms uptime",
        "CRIT  [{svc}] RSS grew from baseline to {pct}% over last 6h, no GC recovery",
        "ERROR [{host}] process {svc} killed by OOM killer, memory leak suspected",
        "WARN  [{svc}] steady memory growth detected, restart recommended soon",
    ],
    "network_timeout": [
        "ERROR [{svc}] request to {host} timed out after {ms}ms",
        "WARN  [{svc}] connection to upstream {host} timed out, retrying",
        "ERROR [{host}] TCP handshake timeout connecting to {svc} on port 443",
        "CRIT  [{svc}] repeated timeouts ({code}) contacting {host}, latency spike",
        "ERROR [{svc}] gateway timeout (504) after {ms}ms waiting on {host}",
    ],
    "auth_failure": [
        "ERROR [{svc}] authentication failed for user {user}: invalid credentials",
        "WARN  [{host}] repeated failed login attempts for {user}, possible lockout",
        "ERROR [{svc}] token validation failed: expired JWT for {user}",
        "CRIT  [{svc}] 401 Unauthorized from {host}, credentials rejected",
        "ERROR [{svc}] SSO handshake failed for {user}: certificate mismatch",
    ],
    "service_crash": [
        "CRIT  [{svc}] process exited unexpectedly with code {code}",
        "ERROR [{host}] {svc} crashed: segmentation fault, core dumped",
        "CRIT  [{svc}] service terminated (signal SIGSEGV), restarting via supervisor",
        "ERROR [{host}] {svc} unhandled exception, process died, exit code {code}",
        "CRIT  [{svc}] worker crashed mid-request, stack trace logged locally",
    ],
    "config_error": [
        "ERROR [{svc}] failed to start: invalid value for setting 'timeout_ms' in {path}",
        "CRIT  [{host}] {svc} config parse error in {path}: missing required field",
        "ERROR [{svc}] startup aborted: malformed YAML in {path}",
        "WARN  [{svc}] deprecated config key found in {path}, using fallback default",
        "ERROR [{host}] {svc} failed validation: conflicting settings in {path}",
    ],
    "dependency_unavailable": [
        "ERROR [{svc}] cannot reach dependency {dep}: connection refused",
        "CRIT  [{svc}] {dep} health check failing, marking dependency down",
        "ERROR [{host}] {svc} degraded: {dep} returned 503 Service Unavailable",
        "WARN  [{svc}] {dep} unreachable, falling back to cached data",
        "ERROR [{svc}] downstream {dep} is down, requests queuing up",
    ],
}

# A few deliberately ambiguous / cross-category messages to add realistic
# noise (they still get a "true" label, but wording borrows from another
# category so the classifier won't be perfect).
AMBIGUOUS_TEMPLATES = [
    ("memory_leak", "ERROR [{svc}] request to {host} slow, memory usage also creeping up, unclear root cause"),
    ("network_timeout", "WARN  [{svc}] intermittent errors talking to {dep}, could be timeout or {dep} outage"),
    ("dependency_unavailable", "ERROR [{svc}] {dep} connection refused after timeout waiting {ms}ms"),
    ("service_crash", "CRIT  [{svc}] process restarted itself after config reload, exit code {code}"),
    ("config_error", "ERROR [{svc}] {dep} rejected request, possibly due to bad config in {path}"),
    ("auth_failure", "ERROR [{svc}] 401 from {dep}, token may be misconfigured in {path}"),
    ("disk_full", "WARN  [{host}] {svc} write latency high, disk at {pct}% -- may just be slow, not full yet"),
    ("dependency_unavailable", "ERROR [{svc}] timed out waiting on {dep} after {ms}ms, connection refused on retry"),
    ("auth_failure", "ERROR [{svc}] config parse error while loading auth token for {user} from {path}"),
    ("config_error", "ERROR [{host}] {svc} crashed on startup: config parse error in {path}"),
    ("memory_leak", "CRIT  [{svc}] process killed, exit code {code}, memory usage was climbing beforehand"),
    ("network_timeout", "ERROR [{svc}] {dep} health check failing intermittently, mostly timeouts"),
    ("service_crash", "ERROR [{host}] {svc} unreachable after crash, connection refused on port 443"),
]

HOSTS = ["web-01", "web-02", "api-03", "db-01", "worker-05", "cache-02", "app-07", "gw-01"]
SERVICES = ["order-api", "auth-svc", "billing-worker", "search-api", "notify-svc", "reports-svc", "ingest-worker", "gateway"]
USERS = ["jsmith", "svc-account-report", "mchen", "dev-deploy-bot", "kpatel", "svc-account-billing"]
DEPS = ["payments-gateway", "inventory-service", "user-directory", "message-queue", "cdn-edge", "cache-cluster"]
PATHS = ["/etc/app/config.yml", "/var/log/app/current.log", "/data/db/main.db", "/opt/app/settings.json", "/srv/app/queue.dat"]

N_TOTAL = 55  # >50 as required
N_AMBIGUOUS = 24  # noisy/ambiguous subset drawn from AMBIGUOUS_TEMPLATES


def render(template: str) -> str:
    return template.format(
        host=random.choice(HOSTS),
        svc=random.choice(SERVICES),
        pct=random.randint(78, 99),
        ms=random.randint(800, 15000),
        code=random.choice([1, 2, 127, 134, 139, 255]),
        user=random.choice(USERS),
        path=random.choice(PATHS),
        dep=random.choice(DEPS),
    )


def main():
    rows = []
    start_time = datetime(2026, 8, 1, 9, 0, 0)

    n_clear = N_TOTAL - N_AMBIGUOUS
    # Evenly distribute clear examples across the 7 modes
    clear_modes = []
    i = 0
    while len(clear_modes) < n_clear:
        clear_modes.append(FAILURE_MODES[i % len(FAILURE_MODES)])
        i += 1
    random.shuffle(clear_modes)

    for mode in clear_modes:
        template = random.choice(TEMPLATES[mode])
        rows.append({"true_failure_mode": mode, "log_message": render(template)})

    ambiguous_pool = list(AMBIGUOUS_TEMPLATES)
    random.shuffle(ambiguous_pool)
    for j in range(N_AMBIGUOUS):
        mode, template = ambiguous_pool[j % len(ambiguous_pool)]
        rows.append({"true_failure_mode": mode, "log_message": render(template)})

    random.shuffle(rows)

    out_dir = Path(__file__).parent / "data"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / "incidents.csv"

    with out_path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["incident_id", "timestamp", "log_message", "true_failure_mode"])
        ts = start_time
        for idx, row in enumerate(rows, start=1):
            ts += timedelta(minutes=random.randint(5, 90))
            writer.writerow([
                f"INC-{idx:04d}",
                ts.strftime("%Y-%m-%d %H:%M:%S"),
                row["log_message"],
                row["true_failure_mode"],
            ])

    print(f"Generated {len(rows)} synthetic incident log entries -> {out_path}")


if __name__ == "__main__":
    main()
