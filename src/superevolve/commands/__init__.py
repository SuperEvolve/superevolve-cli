"""The subcommands, one module per area; each `register`s its parsers with a `handler`."""

import argparse

from ..i18n import _


def positive(value: str) -> int:
    """A count the contract takes from 1 up (concurrency, attempts, limit, generations)."""
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(_("{value} is not a whole number").format(value=value)) from None
    if number < 1:
        raise argparse.ArgumentTypeError(_("{value} must be 1 or more").format(value=value))
    return number
