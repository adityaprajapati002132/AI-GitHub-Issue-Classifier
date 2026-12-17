"""Terminal output. No dependencies, no colour codes."""

from __future__ import annotations

PRICE_PER_INPUT_TOKEN = 0.042 / 1_000_000  # output tokens are free


def table(rows, headers) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))
    head = "  ".join(h.ljust(widths[i]) for i, h in enumerate(headers))
    rule = "  ".join("-" * w for w in widths)
    body = ["  ".join(str(c).ljust(widths[i]) for i, c in enumerate(r)) for r in rows]
    return "\n".join([head, rule, *body])


def bar(value: float, width: int = 16) -> str:
    return "#" * int(round(value * width)) + "." * (width - int(round(value * width)))


def line(d) -> str:
    """One issue, one line -- the live watch format."""
    labels = ", ".join(d.labels) or "(none)"
    return (
        f"#{d.number:<7} {d.type:<8} {d.type_confidence:.2f}  "
        f"{d.area:<11} {d.area_confidence:.2f}  sev {d.severity:.1f}  "
        f"{d.latency_ms:4.0f}ms  {d.title[:52]}\n"
        f"{'':9}-> {labels}"
        + ("".join(f"\n{'':9}   ~ {h}" for h in d.holds))
    )


def detail(d) -> str:
    out = [f"#{d.number}  {d.title}", d.url, ""]
    out.append("type")
    for name, p in sorted(d.type_probabilities.items(), key=lambda kv: -kv[1]):
        mark = " <-" if name == d.type else ""
        out.append(f"  {name:<10} {bar(p)} {p:.3f}{mark}")
    out += [
        f"  confidence {d.type_confidence:.3f}",
        "",
        f"area         {d.area} (confidence {d.area_confidence:.2f})",
        f"severity     {d.severity:.2f} / 3.00 (confidence {d.severity_confidence:.2f})",
        "",
        f"needs_repro       {bar(d.needs_repro)} {d.needs_repro:.3f}",
        f"actionable        {bar(d.actionable)} {d.actionable:.3f}",
        f"security          {bar(d.security_sensitive)} {d.security_sensitive:.3f}",
        f"good_first_issue  {bar(d.good_first_issue)} {d.good_first_issue:.3f}",
        f"duplicate_ish     {bar(d.duplicate_ish)} {d.duplicate_ish:.3f}",
        "",
        f"labels: {', '.join(d.labels) or '(none)'}",
    ]
    out += [f"held:   {h}" for h in d.holds]
    out += ["", f"{d.latency_ms:.0f} ms, {d.input_tokens} input tokens, "
                f"${d.input_tokens * PRICE_PER_INPUT_TOKEN:.8f}"]
    return "\n".join(out)


def stats(decisions, elapsed_s: float, label: str) -> str:
    if not decisions:
        return f"{label}: nothing classified yet"
    lat = sorted(d.latency_ms for d in decisions)
    tokens = sum(d.input_tokens for d in decisions)
    cost = tokens * PRICE_PER_INPUT_TOKEN
    labelled = sum(1 for d in decisions if d.labels)
    return "\n".join([
        f"model:    {label}",
        f"issues:   {len(decisions)} in {elapsed_s:.0f}s",
        f"labelled: {labelled}/{len(decisions)} ({labelled / len(decisions):.0%}) "
        f"- the rest fell under a confidence gate",
        f"latency:  p50 {lat[len(lat)//2]:.0f} ms, p95 {lat[min(len(lat)-1, int(len(lat)*0.95))]:.0f} ms, max {lat[-1]:.0f} ms",
        f"tokens:   {tokens} in, 0 out",
        f"cost:     ${cost:.6f} total, ${cost/len(decisions)*1000:.4f} per 1000 issues",
    ])
