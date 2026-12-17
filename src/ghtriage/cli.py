"""Command line entrypoint.

Installed as the `ghtriage` console script; also runnable as
`python -m ghtriage`. Every subcommand is a thin shell: parse arguments, build
a client, hand off to a module that knows nothing about argparse.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

from ghtriage import paths, settings
from ghtriage.adapters import github
from ghtriage.adapters.typesafe import MissingKey, build_client
from ghtriage.commands import backtest, classify, watch
from ghtriage.core import guardrails
from ghtriage.core.questions import issue_questions, issue_state
from ghtriage.core.triage import Policy, triage_issue
from ghtriage.evaluation import dataset, gates, results, suites
from ghtriage.reporting import report
from ghtriage.settings import Config

LABEL_COLOURS = {"type: ": "1d76db", "area: ": "5319e7", "severity": "b60205"}

# Defaults for the flags accepted on either side of the subcommand. They are
# applied AFTER parsing rather than via parser.set_defaults(), because parents=
# shares one Action object between the main parser and every subparser:
# set_defaults() would overwrite its SUPPRESS default in place, and the
# subparser would then stomp any value given before the subcommand.
DEFAULTS = {
    "repo": None,
    "model": "jev-latest",
    "gate": 0.55,
    "timeout": 10.0,
    "guard": "default",
}


# --- shared plumbing ------------------------------------------------------

def _client(args):
    try:
        return build_client(model=args.model, timeout=args.timeout)
    except MissingKey as exc:
        sys.exit(f"error: {exc}")


def _config() -> Config:
    try:
        return Config.load()
    except FileNotFoundError:
        sys.exit(f"error: no config at {paths.config_file()}. "
                 f"Set GHTRIAGE_CONFIG or run from the project root.")
    except ValueError as exc:
        sys.exit(f"error: {exc}")


def _policy(args) -> Policy:
    return Policy(label_confidence=args.gate)


def _guard_policy(args):
    return None if args.guard == "off" else args.guard


def _require_token(action: str, repo: str) -> None:
    if not settings.github_token():
        sys.exit(f"error: {action} writes to {repo} and needs GITHUB_TOKEN "
                 "(Actions provides it as secrets.GITHUB_TOKEN)")


# --- commands -------------------------------------------------------------

def cmd_watch(args) -> None:
    config = _config()
    repo = args.repo or config.repo
    client = _client(args)

    if args.apply:
        _require_token("--apply", repo)
        print(f"!! --apply is on: labels WILL be written to {repo}")
        print(f"!! write budget {args.write_budget} issues, "
              f"max {args.max_labels} labels each, "
              f"never automatic: {', '.join(sorted(guardrails.WriteGuard().never_auto))}\n")

    watch.run(
        client, repo, issue_questions(config.as_dict()), _policy(args),
        model_label=args.model, interval=args.interval, backfill=args.backfill,
        apply_labels=args.apply, max_issues=args.max,
        guard_policy=_guard_policy(args),
        write_guard=guardrails.WriteGuard(
            allowed_labels=guardrails.labels_from_config(config.as_dict()),
            repo_allowlist={repo} if args.apply else set(),
            max_labels_per_issue=args.max_labels,
            write_budget=args.write_budget,
        ),
    )


def cmd_once(args) -> None:
    config = _config()
    repo = args.repo or config.repo
    client = _client(args)
    issue = github.get_issue(repo, args.number)

    state = issue_state(issue)
    guard_policy = _guard_policy(args)
    if guard_policy:
        state, verdict = guardrails.screen(client, state, guard_policy)
        print(f"guardrails ({guard_policy}): {verdict.summary()}  "
              f"[{verdict.latency_ms:.0f} ms]")
        if verdict.blocked:
            print("\nnot classified - the input guard stopped it here.")
            return
        print()

    print(report.detail(triage_issue(client, issue, issue_questions(config.as_dict()),
                                     _policy(args), state=state)))


def cmd_classify(args) -> None:
    """One issue, one exit. This is what the GitHub Action runs."""
    config = _config()
    event_repo, event_number = classify.event_context()
    repo = args.repo or event_repo or config.repo
    number = args.issue or event_number

    if number is None:
        sys.exit("error: no issue number. Pass --issue N, or run inside an "
                 "issues-triggered workflow where the event payload supplies it.")
    if args.mode in ("apply", "comment"):
        _require_token(f"--mode {args.mode}", repo)

    sys.exit(classify.classify(
        _client(args), repo, number,
        config=config.as_dict(), policy=_policy(args),
        guard_policy=_guard_policy(args), mode=args.mode,
        create_missing=args.create_missing,
        write_guard=guardrails.WriteGuard(
            allowed_labels=guardrails.labels_from_config(config.as_dict()),
            repo_allowlist={repo},
            max_labels_per_issue=args.max_labels,
        ),
    ))


def cmd_bootstrap(args) -> None:
    """Create this project's label taxonomy in a repo. Run once, deliberately."""
    config = _config()
    repo = args.repo or config.repo
    if not args.dry_run:
        _require_token("bootstrap-labels", repo)

    wanted = guardrails.labels_from_config(config.as_dict())
    if config.areas_tuned_for not in (None, repo):
        wanted = {label for label in wanted if not label.startswith("area: ")}
        print(f"skipping area labels: config areas are tuned for "
              f"{config.areas_tuned_for}, not {repo}")

    missing = sorted(wanted - github.list_repo_labels(repo))
    if not missing:
        print(f"{repo} already has all {len(wanted)} labels")
        return

    print(f"{'would create' if args.dry_run else 'creating'} {len(missing)} "
          f"labels in {repo}:")
    for label in missing:
        colour = next((c for p, c in LABEL_COLOURS.items() if label.startswith(p)),
                      "ededed")
        if args.dry_run:
            print(f"  {label}  #{colour}")
        else:
            github.create_label(repo, label, colour, "jev-gh-triage")
            print(f"  created {label}")


def cmd_backtest(args) -> None:
    config = _config()
    repo = args.repo or config.eval_repo
    rows = backtest.run(
        _client(args), repo, issue_questions(config.as_dict()), _policy(args),
        config.truth_labels, per_label=args.per_label,
    )
    if args.json and rows:
        pathlib.Path(args.json).write_text(
            json.dumps([{"truth": t, "hit": h, **d.as_dict()} for d, t, h in rows],
                       indent=2),
            encoding="utf-8",
        )
        print(f"\nwrote {args.json}")


def cmd_capture(args) -> None:
    config = _config()
    repo = args.repo or config.eval_repo
    print(f"capturing a frozen eval set from {repo}")
    dataset.capture(repo, config.truth_labels, per_label=args.per_label)


def cmd_eval(args) -> None:
    if args.compare:
        left, right = (pathlib.Path(p) for p in args.compare)
        print(results.compare(left, right))
        return

    config = _config()
    thresholds = gates.load()
    measured: dict = {}

    # The regex layer needs no key and must never regress, so run it first.
    fixtures = dataset.load_redteam()
    scan = suites.run_secret_scan(fixtures)
    print(f"secret scan (layer 1, no model): recall {scan['recall']:.3f} on "
          f"{scan['n_with_secrets']} fixtures, "
          f"{len(scan['false_positives'])} false positives")

    client = _client(args)

    if args.suite in ("all", "triage"):
        rows = dataset.stratified(dataset.load(), args.limit)
        print(f"\nTRIAGE suite: {len(rows)} frozen issues")
        measured["triage"] = suites.run_triage(
            client, config.as_dict(), rows, gate=thresholds["triage"]["gate"]
        )

    if args.suite in ("all", "guardrails"):
        print(f"\nGUARDRAILS suite: {len(fixtures)} fixtures, "
              f"policy {args.guard_eval_policy}")
        measured["guardrails"] = suites.run_guardrails(
            client, fixtures, policy_name=args.guard_eval_policy
        )

    print(results.render(measured))

    checks = gates.check(measured, thresholds)
    print("\nGATES")
    print(results.render_checks(checks))

    if args.snapshot:
        print(f"\nsnapshot: {results.snapshot(measured, args.model)}")

    if args.set_baseline:
        thresholds["baseline"] = gates.baseline_from(measured)
        gates.save(thresholds)
        print(f"\nbaseline written to {paths.thresholds_file()}: "
              f"{thresholds['baseline']}")

    if gates.failed(checks):
        sys.exit(1)


# --- parser ---------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repo", default=argparse.SUPPRESS,
                        help="owner/name (default: from config)")
    common.add_argument("--model", default=argparse.SUPPRESS,
                        help="model id (default: jev-latest)")
    common.add_argument("--gate", type=float, default=argparse.SUPPRESS,
                        help="confidence needed to claim a type/area label (default: 0.55)")
    common.add_argument("--timeout", type=float, default=argparse.SUPPRESS,
                        help="per-request timeout in seconds (default: 10)")
    common.add_argument("--guard", choices=("off", "strict", "default", "permissive"),
                        default=argparse.SUPPRESS,
                        help="input guardrail policy; costs one extra call per issue "
                             "(default: default)")

    parser = argparse.ArgumentParser(
        prog="ghtriage",
        parents=[common],
        description="GitHub issue triage with Jev: typed decisions with confidence, "
                    "guardrails on both ends, and an eval suite that gates the lot.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("classify", parents=[common],
                       help="classify exactly one issue - the GitHub Action entrypoint")
    p.add_argument("--issue", type=int,
                   help="issue number (default: from the event payload)")
    p.add_argument("--mode", choices=("dry-run", "comment", "apply"), default="dry-run",
                   help="dry-run prints, comment posts the proposal, apply writes labels")
    p.add_argument("--max-labels", type=int, default=4)
    p.add_argument("--create-missing", action="store_true",
                   help="create labels that do not exist in the repo yet")
    p.set_defaults(func=cmd_classify)

    p = sub.add_parser("watch", parents=[common],
                       help="poll a repo and classify new issues live")
    p.add_argument("--interval", type=int, default=30, help="seconds between polls")
    p.add_argument("--backfill", type=int, default=0,
                   help="classify the N newest issues first")
    p.add_argument("--max", type=int, help="stop after N issues")
    p.add_argument("--apply", action="store_true",
                   help="actually write the labels (needs GITHUB_TOKEN). Off by default.")
    p.add_argument("--max-labels", type=int, default=4,
                   help="cap on labels written per issue")
    p.add_argument("--write-budget", type=int, default=25,
                   help="stop writing after this many issues in one run")
    p.set_defaults(func=cmd_watch)

    p = sub.add_parser("once", parents=[common],
                       help="classify one issue and show every distribution")
    p.add_argument("number", type=int)
    p.set_defaults(func=cmd_once)

    p = sub.add_parser("bootstrap-labels", parents=[common],
                       help="create this project's label taxonomy in a repo (run once)")
    p.add_argument("--dry-run", action="store_true", help="list what would be created")
    p.set_defaults(func=cmd_bootstrap)

    p = sub.add_parser("eval", parents=[common],
                       help="run the eval suites against the frozen sets and check the gates")
    p.add_argument("--suite", choices=("all", "triage", "guardrails"), default="all")
    p.add_argument("--limit", type=int,
                   help="N triage rows, sampled across every class (for a quick pass)")
    p.add_argument("--guard-eval-policy", choices=("strict", "default", "permissive"),
                   default="default", help="policy the guardrail suite is scored under")
    p.add_argument("--snapshot", action="store_true", help="write results to evals/results/")
    p.add_argument("--set-baseline", action="store_true",
                   help="record this run's metrics as the regression baseline")
    p.add_argument("--compare", nargs=2, metavar=("BEFORE", "AFTER"),
                   help="diff two snapshot files instead of running anything")
    p.set_defaults(func=cmd_eval)

    p = sub.add_parser("capture", parents=[common],
                       help="freeze a fresh eval set from the eval repo")
    p.add_argument("--per-label", type=int, default=14,
                   help="issues to pull per truth label")
    p.set_defaults(func=cmd_capture)

    p = sub.add_parser("backtest", parents=[common],
                       help="score against maintainer labels, fetched live (drifts)")
    p.add_argument("--per-label", type=int, default=10)
    p.add_argument("--json", help="write raw results here")
    p.set_defaults(func=cmd_backtest)

    return parser


def parse_args(argv=None) -> argparse.Namespace:
    """Parse, then fill in any flag the user did not supply anywhere."""
    args = build_parser().parse_args(argv)
    for key, value in DEFAULTS.items():
        if not hasattr(args, key):
            setattr(args, key, value)
    return args


def main(argv=None) -> None:
    settings.load_env()
    args = parse_args(argv)
    try:
        args.func(args)
    except github.GitHubError as exc:
        sys.exit(f"github error: {exc}")
    except FileNotFoundError as exc:
        sys.exit(f"error: {exc}")


if __name__ == "__main__":
    main()
