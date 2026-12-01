"""Shared command-line options for download selection and previews."""

from argparse import ArgumentParser, ArgumentTypeError
from datetime import date, datetime


def minimum_date(value: str) -> date:
    """Parse a compact YYYYMMDD minimum publication date."""
    try:
        return datetime.strptime(value, "%Y%m%d").date()
    except ValueError as exc:
        raise ArgumentTypeError("expected a date in YYYYMMDD format") from exc


def add_mode_options(parser: ArgumentParser) -> None:
    """Register mutually exclusive update/force flags and an independent preview flag."""
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--update",
        dest="force",
        action="store_false",
        help="download missing or empty episodes only (default)",
    )
    modes.add_argument(
        "--force",
        action="store_true",
        help="download every available episode, including existing ones",
    )
    parser.set_defaults(force=False)
    parser.add_argument(
        "--try",
        "--dry-run",
        dest="dry_run",
        action="store_true",
        help="preview the selected mode without changing the library",
    )
    parser.add_argument(
        "--min-date",
        "--min-data",
        dest="min_date",
        type=minimum_date,
        help="only consider episodes published on or after YYYYMMDD",
    )
