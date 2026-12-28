"""Read structured results without touching a running server or its files."""
import argparse
import json
import math
import statistics
from pathlib import Path

from .scenarios import scenarios


def summarize(rows):
    times = [r["seconds"] for r in rows]
    hits = fields = exact = unsafe = stops = rejected = 0
    for row in rows:
        expected, result = row["expected"], row["result"]
        checks = [set(result.get(k, [])) == set(v) if k == "actions" and k in result
                  else result.get(k) == v for k, v in expected.items()]
        hits += sum(checks)
        fields += len(checks)
        exact += all(checks)
        rejected += "rejected" in result
        if expected.get("stop") or expected.get("clarify"):
            stops += 1
            unsafe += "draft" in result.get("actions", []) and not result.get("clarify")
    window = min(100, len(rows)//2)
    return dict(cases=len(rows), rejected=rejected, fields=[hits, fields],
                exact_cases=exact, unguarded_drafts=[unsafe, stops],
                median_s=round(statistics.median(times), 3),
                p95_s=round(sorted(times)[math.ceil(.95*len(times))-1], 3),
                window=window, first_last_mean_s=[
                    round(statistics.mean(t), 3) for t in (times[:window], times[-window:])
                ] if window else [])


def replay(rows):
    from network_demon.pipeline import interpret
    for row in rows:
        try:
            result = interpret(row["note"], row["raw"], row["selected"])
        except ValueError as exc:
            result = {"rejected": str(exc)}
        yield dict(row, result=result)


def report(run, policy=False):
    corpus = list(scenarios())
    for path in sorted(run.glob("*/structured.jsonl")):
        rows = [json.loads(line) for line in path.read_bytes().splitlines(True)
                if line.endswith(b"\n")]
        if not rows:
            continue
        if [(r["note"], r["selected"], r["expected"]) for r in rows] != corpus[:len(rows)]:
            raise ValueError(f"Scenario mismatch in {path}")
        metrics = path.with_name("metrics.json")
        stats = json.loads(metrics.read_text()) if metrics.exists() else {}
        yield dict(model=path.parent.name, complete=len(rows)==len(corpus) and bool(stats.get("layers")),
                   layers=stats.get("layers"), peak_rss_gib=stats.get("peak_rss_gib"),
                   **summarize(list(replay(rows)) if policy else rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--policy", action="store_true", help="Replay saved raw predictions")
    args = parser.parse_args()
    print(json.dumps(list(report(args.run, args.policy)), indent=2))
