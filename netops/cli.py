from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .backup import run_backup, write_backup_report
from .clients import ClientError, LinuxSshClient, NetmikoClient
from .config import ConfigError, load_config
from .demo import (
    ROOT,
    run_backup_demo,
    run_demo,
    run_inspection_demo,
    run_roce_demo,
)
from .inspect import collect_inspection, write_inspection_report
from .roce import run_roce_alert_real, write_roce_report


def _add_report_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--report-dir",
        default=None,
        help="Directory for Markdown reports (default: reports/demo in demo mode)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="netops",
        description="Zero-cost NetOps toolkit: config backup/diff, port inspection, RoCE counters.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    demo_parser = sub.add_parser("demo", help="Run all three tools against synthetic fixtures")
    _add_report_options(demo_parser)

    backup_parser = sub.add_parser("backup", help="Back up configs and generate a diff report")
    backup_parser.add_argument("--demo", action="store_true", help="Use synthetic fixtures")
    backup_parser.add_argument("--config", help="JSON config for real devices")
    backup_parser.add_argument("--store-dir", default=None, help="Config snapshot store")
    _add_report_options(backup_parser)

    inspect_parser = sub.add_parser("inspect", help="Inspect ports and optical transceivers")
    inspect_parser.add_argument("--demo", action="store_true", help="Use synthetic fixtures")
    inspect_parser.add_argument("--config", help="JSON config for real devices")
    _add_report_options(inspect_parser)

    roce_parser = sub.add_parser("roce-alert", help="Compare two RoCE counter samples")
    roce_parser.add_argument("--demo", action="store_true", help="Use synthetic fixtures")
    roce_parser.add_argument("--config", help="JSON config for real hosts")
    roce_parser.add_argument(
        "--interval",
        type=float,
        default=30.0,
        help="Seconds between the two real host samples (default: 30)",
    )
    roce_parser.add_argument(
        "--fail-on-alert",
        action="store_true",
        help="Return exit code 1 when at least one threshold is exceeded",
    )
    _add_report_options(roce_parser)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            paths = run_demo(args.report_dir)
            print("Demo reports generated from synthetic fixtures:")
            for label, path in paths.items():
                print(f"  {label:10s} {path}")
            print("These are NOT hardware measurements.")
            return 0

        if args.command == "backup":
            if args.demo:
                path = run_backup_demo(args.report_dir)
            else:
                if not args.config:
                    parser.error("backup needs --config or --demo")
                config = load_config(args.config)
                if not config.devices:
                    raise ConfigError("config contains no devices")
                store = Path(args.store_dir) if args.store_dir else ROOT / "backups"
                report_dir = Path(args.report_dir) if args.report_dir else ROOT / "reports"
                results = run_backup(config.devices, NetmikoClient(), store)
                path = write_backup_report(results, report_dir / "backup-diff.md")
            print(f"Report written: {path}")
            return 0

        if args.command == "inspect":
            if args.demo:
                path = run_inspection_demo(args.report_dir)
            else:
                if not args.config:
                    parser.error("inspect needs --config or --demo")
                config = load_config(args.config)
                if not config.devices:
                    raise ConfigError("config contains no devices")
                checks = collect_inspection(
                    config.devices,
                    NetmikoClient(),
                    max_temp_c=config.inspection_max_temp_c,
                    min_rx_power_dbm=config.inspection_min_rx_dbm,
                )
                report_dir = Path(args.report_dir) if args.report_dir else ROOT / "reports"
                path = write_inspection_report(
                    checks,
                    report_dir / "port-inspection.md",
                )
            print(f"Report written: {path}")
            return 0

        if args.command == "roce-alert":
            if args.demo:
                path, checks = run_roce_demo(args.report_dir)
            else:
                if not args.config:
                    parser.error("roce-alert needs --config or --demo")
                config = load_config(args.config)
                if not config.roce_hosts:
                    raise ConfigError("config contains no roce_hosts")
                checks = run_roce_alert_real(
                    config.roce_hosts,
                    config.thresholds,
                    LinuxSshClient(),
                    interval_seconds=args.interval,
                )
                report_dir = Path(args.report_dir) if args.report_dir else ROOT / "reports"
                path = write_roce_report(checks, report_dir / "roce-alert.md")
            print(f"Report written: {path}")
            alerts = [check for check in checks if check.alert]
            print(f"Counter checks: {len(checks)}, alerts: {len(alerts)}")
            if args.fail_on_alert and alerts:
                return 1
            return 0

        parser.error("unknown command")
    except (ConfigError, ClientError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
