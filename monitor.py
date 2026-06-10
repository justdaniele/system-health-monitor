"""
System Health Monitor
---------------------
Monitors CPU, RAM, disk, and uptime. Prints a live dashboard to the terminal
and triggers configurable threshold alerts. Optionally writes alert history
to a log file for auditing purposes.

Usage:
    python monitor.py                  # single snapshot
    python monitor.py --watch          # refresh every 5 seconds
    python monitor.py --watch --interval 10
    python monitor.py --log alerts.log
"""

import argparse
import datetime
import os
import sys
import time

try:
    import psutil
except ImportError:
    sys.exit("psutil is required. Install it with: pip install psutil")


# ---------------------------------------------------------------------------
# Thresholds — edit these to match your environment
# ---------------------------------------------------------------------------
THRESHOLDS = {
    "cpu_percent": 85.0,       # alert if CPU usage exceeds this %
    "ram_percent": 80.0,       # alert if RAM usage exceeds this %
    "disk_percent": 90.0,      # alert if any disk partition exceeds this %
}

# ANSI colour codes for terminal output
RED    = "\033[91m"
YELLOW = "\033[93m"
GREEN  = "\033[92m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
RESET  = "\033[0m"


def colour_value(value: float, threshold: float) -> str:
    """Return a coloured string based on proximity to the threshold."""
    if value >= threshold:
        return f"{RED}{BOLD}{value:.1f}%{RESET}"
    if value >= threshold * 0.85:
        return f"{YELLOW}{value:.1f}%{RESET}"
    return f"{GREEN}{value:.1f}%{RESET}"


def get_uptime() -> str:
    """Return system uptime as a human-readable string."""
    boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
    uptime_delta = datetime.datetime.now() - boot_time
    total_seconds = int(uptime_delta.total_seconds())
    days, remainder = divmod(total_seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, _ = divmod(remainder, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)


def collect_metrics() -> dict:
    """Collect all system metrics and return them as a dictionary."""
    cpu = psutil.cpu_percent(interval=1)
    ram = psutil.virtual_memory()
    disk_partitions = []
    for partition in psutil.disk_partitions(all=False):
        try:
            usage = psutil.disk_usage(partition.mountpoint)
            disk_partitions.append({
                "mountpoint": partition.mountpoint,
                "total_gb": usage.total / (1024 ** 3),
                "used_gb": usage.used / (1024 ** 3),
                "percent": usage.percent,
            })
        except PermissionError:
            # Some system partitions are not readable by non-root users
            continue

    return {
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
        "cpu_percent": cpu,
        "ram_percent": ram.percent,
        "ram_used_gb": ram.used / (1024 ** 3),
        "ram_total_gb": ram.total / (1024 ** 3),
        "uptime": get_uptime(),
        "disk_partitions": disk_partitions,
    }


def check_alerts(metrics: dict) -> list[str]:
    """Compare metrics against thresholds and return a list of alert messages."""
    alerts = []
    if metrics["cpu_percent"] >= THRESHOLDS["cpu_percent"]:
        alerts.append(
            f"[ALERT] CPU usage critical: {metrics['cpu_percent']:.1f}% "
            f"(threshold: {THRESHOLDS['cpu_percent']}%)"
        )
    if metrics["ram_percent"] >= THRESHOLDS["ram_percent"]:
        alerts.append(
            f"[ALERT] RAM usage high: {metrics['ram_percent']:.1f}% "
            f"({metrics['ram_used_gb']:.1f} GB / {metrics['ram_total_gb']:.1f} GB)"
        )
    for disk in metrics["disk_partitions"]:
        if disk["percent"] >= THRESHOLDS["disk_percent"]:
            alerts.append(
                f"[ALERT] Disk space low on {disk['mountpoint']}: "
                f"{disk['percent']:.1f}% used "
                f"({disk['used_gb']:.1f} GB / {disk['total_gb']:.1f} GB)"
            )
    return alerts


def write_alerts_to_log(alerts: list[str], log_path: str, timestamp: str) -> None:
    """Append triggered alerts to a log file."""
    with open(log_path, "a") as log_file:
        for alert in alerts:
            log_file.write(f"{timestamp}  {alert}\n")


def render_bar(percent: float, width: int = 30) -> str:
    """Render a simple ASCII progress bar."""
    filled = int(width * percent / 100)
    bar = "█" * filled + "░" * (width - filled)
    return f"[{bar}]"


def print_dashboard(metrics: dict, alerts: list[str]) -> None:
    """Print a formatted terminal dashboard for the collected metrics."""
    separator = f"{CYAN}{'─' * 52}{RESET}"
    print(separator)
    print(f"{BOLD}{CYAN}  System Health Monitor{RESET}   {metrics['timestamp']}")
    print(separator)

    # CPU
    cpu = metrics["cpu_percent"]
    print(
        f"  CPU      {render_bar(cpu)}  "
        f"{colour_value(cpu, THRESHOLDS['cpu_percent'])}"
    )

    # RAM
    ram = metrics["ram_percent"]
    print(
        f"  RAM      {render_bar(ram)}  "
        f"{colour_value(ram, THRESHOLDS['ram_percent'])}  "
        f"({metrics['ram_used_gb']:.1f} / {metrics['ram_total_gb']:.1f} GB)"
    )

    # Disk partitions
    for disk in metrics["disk_partitions"]:
        label = f"  Disk {disk['mountpoint'][:6]:<6}"
        print(
            f"{label} {render_bar(disk['percent'])}  "
            f"{colour_value(disk['percent'], THRESHOLDS['disk_percent'])}  "
            f"({disk['used_gb']:.1f} / {disk['total_gb']:.1f} GB)"
        )

    # Uptime
    print(f"\n  Uptime   {metrics['uptime']}")

    # Alerts
    if alerts:
        print()
        for alert in alerts:
            print(f"  {RED}{BOLD}{alert}{RESET}")
    else:
        print(f"\n  {GREEN}All systems nominal.{RESET}")

    print(separator)


def run(args: argparse.Namespace) -> None:
    """Main execution loop."""
    try:
        while True:
            # Clear terminal on each refresh for a live-dashboard feel
            if args.watch:
                os.system("clear" if os.name == "posix" else "cls")

            metrics = collect_metrics()
            alerts = check_alerts(metrics)
            print_dashboard(metrics, alerts)

            if alerts and args.log:
                write_alerts_to_log(alerts, args.log, metrics["timestamp"])
                print(f"  Alerts written to: {args.log}")

            if not args.watch:
                break

            time.sleep(args.interval)

    except KeyboardInterrupt:
        print(f"\n{CYAN}Monitor stopped.{RESET}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Terminal-based system health monitor with threshold alerts."
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Continuously refresh the dashboard (use Ctrl+C to stop).",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=5,
        metavar="SECONDS",
        help="Refresh interval in seconds when using --watch (default: 5).",
    )
    parser.add_argument(
        "--log",
        type=str,
        default=None,
        metavar="FILE",
        help="Path to a log file where alerts will be appended.",
    )
    args = parser.parse_args()
    run(args)


if __name__ == "__main__":
    main()
