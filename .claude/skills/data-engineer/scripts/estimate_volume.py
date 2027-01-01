#!/usr/bin/env python3
"""Estimate storage, load speed and partitioning from a few measured numbers.

estimate_volume.py --rows-per-day 2000000 --row-bytes 400 --history-days 1095 --growth 30 --peak 4
"""

import argparse

MB, GB = 1e6, 1e9


def size(value):
    for limit, unit in ((1e15, "PB"), (1e12, "TB"), (1e9, "GB"), (1e6, "MB")):
        if value >= limit:
            return f"{value / limit:,.1f} {unit}"
    return f"{value / 1e3:,.1f} KB"


def duration(seconds):
    if seconds < 120:
        return f"{seconds:,.0f} seconds"
    if seconds < 7200:
        return f"{seconds / 60:,.0f} minutes"
    return f"{seconds / 3600:,.1f} hours" if seconds < 172_800 else f"{seconds / 86_400:,.1f} days"


def stored_rows(a, years):
    """Rows kept after some years: flat history, then steady yearly growth, limited by retention."""
    now = round(years * 365)
    start = -a.history_days
    if a.retention_days:
        start = max(start, now - a.retention_days)
    past = max(0, min(0, now) - start)
    factor = 1 + a.growth / 100
    return a.rows_per_day * (past + sum(factor ** (day / 365) for day in range(max(0, start), now)))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rows-per-day", type=float, required=True)
    p.add_argument("--row-bytes", type=float, required=True, help="average uncompressed size")
    p.add_argument("--history-days", type=int, default=0, help="days of history to load at the start")
    p.add_argument("--growth", type=float, default=0, help="percent a year")
    p.add_argument("--peak", type=float, default=1, help="busiest day compared with a normal day")
    p.add_argument("--runs-per-day", type=float, default=1)
    p.add_argument("--window-minutes", type=float, default=60, help="time in which each run must finish")
    p.add_argument("--retention-days", type=int, help="leave out to keep everything")
    p.add_argument("--compression", type=float, default=4, help="uncompressed size divided by compressed size")
    p.add_argument("--rate-mb", type=float, help="measured load speed in uncompressed MB per second")
    p.add_argument("--storage-price", type=float, help="your price per compressed TB per month")
    a = p.parse_args()
    if (
        min(a.rows_per_day, a.row_bytes, a.runs_per_day, a.window_minutes, a.compression) <= 0
        or a.growth <= -100
        or a.peak < 1
        or a.history_days < 0
        or (a.rate_mb is not None and a.rate_mb <= 0)
        or (a.retention_days is not None and a.retention_days <= 0)
    ):
        p.error("values must be positive, and --peak at least 1")

    print("ESTIMATE from the inputs given. Confirm with a test load.\n")
    print(
        "| When | Rows a day | Uncompressed a day | Rows kept | Compressed storage |"
        + (" Storage a month |" if a.storage_price else "")
    )
    print("| --- | --- | --- | --- | --- |" + (" --- |" if a.storage_price else ""))
    for label, years in (("Start", 0), ("1 year", 1), ("3 years", 3)):
        daily = a.rows_per_day * (1 + a.growth / 100) ** years
        kept = stored_rows(a, years)
        held = kept * a.row_bytes / a.compression
        cost = f" {held / 1e12 * a.storage_price:,.2f} |" if a.storage_price else ""
        print(f"| {label} | {daily:,.0f} | {size(daily * a.row_bytes)} | {kept:,.0f} | {size(held)} |{cost}")

    final_day = a.rows_per_day * (1 + a.growth / 100) ** 3 * a.row_bytes
    worst_day = max(final_day, a.rows_per_day * a.row_bytes) * a.peak
    run = worst_day / a.runs_per_day
    needed = run / (a.window_minutes * 60) / MB
    print(
        f"\nLargest run within 3 years: {size(run)} uncompressed, so it needs {needed:,.2f} MB/s to finish in {a.window_minutes:g} minutes."
    )
    if a.window_minutes * a.runs_per_day > 1440:
        print("Warning: runs would overlap, because the window is longer than the time between runs.")
    if a.rate_mb:
        arriving = worst_day / 86_400 / MB
        print(
            f"At {a.rate_mb:g} MB/s that run takes {duration(run / MB / a.rate_mb)}: "
            f"{'fits' if a.rate_mb >= needed else 'DOES NOT FIT'}."
        )
        if a.history_days:
            print(
                f"Initial history: {duration(a.rows_per_day * a.row_bytes * a.history_days / MB / a.rate_mb)} of loading."
            )
        if a.rate_mb > arriving:
            print(f"Catching up after one lost peak day: {duration(worst_day / MB / (a.rate_mb - arriving))}.")
        else:
            print("After an outage at peak it would NEVER catch up: data arrives as fast as it loads.")

    total = stored_rows(a, 3) * a.row_bytes / a.compression
    day = final_day / a.compression
    if total < 10 * GB:
        advice = "none needed"
    elif day >= 1000 * GB:
        advice = "by hour"
    elif day >= 100 * MB:
        advice = "by day"
    else:
        advice = "by month"
    print(f"Partitioning to start from: {advice} (one day is about {size(day)} compressed after 3 years).")


if __name__ == "__main__":
    main()
