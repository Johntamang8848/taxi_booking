#!/usr/bin/env python3
"""CityCab entry point.

Examples:
    python main.py
    python main.py --gui
    python main.py --demo
    python main.py --data-dir ./my_data
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from taxi.app import create_app
from taxi.config import (
    APP_NAME,
    APP_VERSION,
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_ADMIN_USERNAME,
    DEFAULT_DRIVER_PASSWORD,
)
from taxi.console_ui import ConsoleUI
from taxi.demo import seed_demo_data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="citycab",
        description="CityCab taxi booking system (CIS093-1).",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="launch the optional Tkinter graphical interface",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="folder used for the CSV data files (default: ./data)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="create a demo customer and bookings for a quick tour",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{APP_NAME} {APP_VERSION}",
    )
    return parser


def run_gui(app) -> int:
    try:
        import tkinter as tk
    except ImportError:
        print(
            "Tkinter is not available in this Python installation. "
            "Run the text-based interface instead: python main.py"
        )
        return 1

    try:
        from taxi.gui import launch_gui
    except ImportError as exc:
        print(f"Could not load the graphical interface: {exc}")
        return 1

    try:
        launch_gui(app)
    except tk.TclError as exc:
        print(
            "The graphical interface could not start "
            f"(no usable display: {exc}).\n"
            "Run the text-based interface instead: python main.py"
        )
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    app = create_app(data_dir=args.data_dir)

    if app.default_accounts_seeded:
        print(f"{APP_NAME} created default accounts in {app.data_dir}")
        print(
            f"  Administrator: {DEFAULT_ADMIN_USERNAME} / "
            f"{DEFAULT_ADMIN_PASSWORD}"
        )
        print(
            "  Drivers:       driver1, driver2, driver3 / "
            f"{DEFAULT_DRIVER_PASSWORD}"
        )

    if args.demo:
        customer, created = seed_demo_data(app)
        print(f"Demo customer: {customer.email}")
        if created:
            print("Demo bookings created (one assigned, one pending).")
        else:
            print("Demo customer already has bookings; no duplicates were added.")

    if args.gui:
        return run_gui(app)
    ConsoleUI(app).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
