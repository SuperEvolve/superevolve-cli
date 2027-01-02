"""se benchmark: every command about benchmarks under one group. Local task directories (init, check),
published versions (push, pull, default, import, sync, rm, versions, diff, checks), what you can run (list, show,
tasks), going over a task's table (review, criteria), and authoring in the cloud (se benchmark author ...)."""

from __future__ import annotations

import argparse

from ..i18n import _
from . import author, benchmark_versions, catalog, check, datasets, questions, table


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    actions = subcommands.add_parser("benchmark", parents=[common], help=_(
        "benchmarks: write and check tasks, push and pull versions, see what you can run, and author benchmarks in the cloud")).add_subparsers(
        dest="action", metavar=_("<action>"), required=True)
    check.register(actions, common)
    datasets.register(actions, common)
    questions.register(actions, common)
    benchmark_versions.register(actions, common)
    catalog.register_benchmarks(actions, common)
    table.register_review(actions, common)
    author.register(actions, common)
