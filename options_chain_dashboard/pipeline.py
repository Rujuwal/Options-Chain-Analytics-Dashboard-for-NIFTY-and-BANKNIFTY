"""Command-line loader for sample or CSV option-chain data."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from .database import initialize_database, load_option_chain
from .synthetic_data import generate_sample_option_chain


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Load option-chain data into SQLite.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--sample", action="store_true", help="Generate realistic sample NIFTY and BANKNIFTY data.")
    source.add_argument("--csv", type=Path, help="Load option-chain records from CSV.")
    parser.add_argument("--db", type=Path, default=Path("data/options_chain.db"), help="SQLite database path.")
    parser.add_argument("--sessions", type=int, default=8, help="Number of sample trading sessions to generate.")
    parser.add_argument("--start", default="2026-01-05", help="Sample-data start date.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    initialize_database(args.db)

    if args.sample:
        frame = generate_sample_option_chain(start=args.start, sessions=args.sessions)
    else:
        frame = pd.read_csv(args.csv)

    count = load_option_chain(args.db, frame)
    print(f"Loaded {count:,} option-chain rows into {args.db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
