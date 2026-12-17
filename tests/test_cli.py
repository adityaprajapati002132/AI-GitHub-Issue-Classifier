"""Argument parsing. Cheap to test, and the flags encode real safety defaults."""

from __future__ import annotations

import pytest

from ghtriage.cli import parse_args


@pytest.mark.parametrize("command", [
    "classify", "watch", "once", "bootstrap-labels", "eval", "capture", "backtest",
])
def test_every_command_parses(command):
    argv = {"once": ["once", "1"]}.get(command, [command])
    assert parse_args(argv).command == command


def test_writes_are_off_by_default():
    assert parse_args(["classify"]).mode == "dry-run"
    assert parse_args(["watch"]).apply is False


def test_guardrails_are_on_by_default():
    assert parse_args(["watch"]).guard == "default"
    assert parse_args(["classify", "--guard", "off"]).guard == "off"


def test_common_flags_work_on_either_side_of_the_subcommand():
    assert parse_args(["--gate", "0.9", "watch"]).gate == 0.9
    assert parse_args(["watch", "--gate", "0.9"]).gate == 0.9


def test_a_subcommand_does_not_stomp_a_flag_set_before_it():
    """argparse.SUPPRESS in the parent parser is what makes this hold."""
    assert parse_args(["--model", "jev-1.13.0", "eval"]).model == "jev-1.13.0"


def test_a_command_is_required():
    with pytest.raises(SystemExit):
        parse_args([])
