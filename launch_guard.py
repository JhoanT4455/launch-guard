"""Checks around the start of an A/B test: collisions before, health after.

Standard library only. Every check returns a Finding. STOP means a person must look now.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from datetime import date
from itertools import combinations
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    level: str  # OK, WAIT, WARN or STOP
    check: str
    detail: str


@dataclass(frozen=True)
class Limits:
    """Defaults. Change them for each store and write down why."""

    split_p: float = 0.01
    harm_p: float = 0.01
    min_visitors: int = 500
    error_rise: float = 0.005
    slower_ms: int = 200


def collisions(tests: list[dict]) -> list[Finding]:
    """Two tests collide when they share dates, page, audience and visitors."""
    found = []
    for a, b in combinations(tests, 2):
        same_days = date.fromisoformat(a["start"]) <= date.fromisoformat(b["end"]) and date.fromisoformat(
            b["start"]
        ) <= date.fromisoformat(a["end"])
        same_group = a.get("exclusion_group") is not None and a.get("exclusion_group") == b.get("exclusion_group")
        shared = "all" in (a["audience"], b["audience"]) or a["audience"] == b["audience"]
        if not same_days or same_group or not shared or a["page"] != b["page"]:
            continue
        pair = f"{a['name']} and {b['name']}"
        if a["element"] == b["element"]:
            found.append(Finding("STOP", "collision", f"{pair} change the same element. Run one after the other."))
        else:
            found.append(Finding("WARN", "collision", f"{pair} share the page. Put them in one exclusion group."))
    return found or [Finding("OK", "collision", "No tests share a page, an audience and dates")]


def split(a: int, b: int, limits: Limits = Limits()) -> Finding:
    """Chi-square test for a 50/50 split."""
    if min(a, b) == 0:
        return Finding("STOP", "split", f"One version has no visitors ({a} and {b})")
    chi2 = (a - b) ** 2 / (a + b)
    p = math.erfc(math.sqrt(chi2 / 2))
    if p < limits.split_p:
        return Finding("STOP", "split", f"{a} and {b} visitors is not a 50/50 split (p={p:.4f})")
    return Finding("OK", "split", f"{a} and {b} visitors")


def harm(name: str, a: tuple[int, int], b: tuple[int, int], limits: Limits = Limits()) -> Finding:
    """Is B clearly worse than A? One-sided test for two rates. It never says that B is better."""
    (hits_a, n_a), (hits_b, n_b) = a, b
    if min(n_a, n_b) < limits.min_visitors:
        return Finding("WAIT", name, f"Fewer than {limits.min_visitors} visitors in one version")
    pooled = (hits_a + hits_b) / (n_a + n_b)
    error = math.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    if error == 0:
        return Finding("WARN", name, "The number is the same for every visitor. Check the tracking.")
    p = 0.5 * math.erfc((hits_a / n_a - hits_b / n_b) / error / math.sqrt(2))
    rates = f"A {hits_a / n_a:.2%}, B {hits_b / n_b:.2%}"
    return Finding("STOP", name, f"B is clearly worse. {rates}") if p < limits.harm_p else Finding("OK", name, rates)


def health(a: dict, b: dict, limits: Limits = Limits()) -> list[Finding]:
    """First look after the start. It looks for damage, never for a winner."""
    findings = [split(a["visitors"], b["visitors"], limits)]
    if min(a["visitors"], b["visitors"]) == 0:
        return findings
    for key, name in (("add_to_cart", "add to cart"), ("checkouts", "checkout")):
        findings.append(harm(name, (a[key], a["visitors"]), (b[key], b["visitors"]), limits))

    rise = b["js_errors"] / b["visitors"] - a["js_errors"] / a["visitors"]
    errors = f"{a['js_errors']} in A, {b['js_errors']} in B"
    findings.append(Finding("STOP" if rise > limits.error_rise else "OK", "script errors", errors))

    slower = b["lcp_ms"] - a["lcp_ms"]
    speed = f"Main image after {a['lcp_ms']} ms in A, {b['lcp_ms']} ms in B"
    findings.append(Finding("WARN" if slower > limits.slower_ms else "OK", "speed", speed))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Checks around the start of an A/B test")
    parser.add_argument("command", choices=("before", "after"))
    parser.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    data = json.loads(args.file.read_text(encoding="utf-8"))
    findings = collisions(data["tests"]) if args.command == "before" else health(data["a"], data["b"])
    for finding in findings:
        print(f"{finding.level:<5} {finding.check:<14} {finding.detail}")
    return 1 if any(f.level == "STOP" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
