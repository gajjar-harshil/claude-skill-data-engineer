#!/usr/bin/env python3
"""Plan and read a two-group experiment (A/B test).

Cases needed in each group, for a share or for an average:
    experiment.py size --baseline 0.10 --change 0.01
    experiment.py size --spread 40 --change 5

Result, given as successes/cases, or as average,standard deviation,cases:
    experiment.py compare --a 1000/10000 --b 1100/10000
    experiment.py compare --a 52.1,40,900 --b 55.0,41,905

Two-sided, for independent cases and one look at the end. It uses the normal
approximation, so it refuses very small groups. It doesn't suit cases that
influence or repeat each other.
"""

import argparse
import math
import sys
from statistics import NormalDist

NORMAL = NormalDist()


def two_sided(z):
    return 2 * (1 - NORMAL.cdf(abs(z)))


def size(args):
    if (args.baseline is None) == (args.spread is None):
        sys.exit("Give --baseline for a share, or --spread (standard deviation) for an average.")
    if args.change == 0:
        sys.exit("--change must not be zero.")
    reach = (NORMAL.inv_cdf(1 - args.alpha / 2) + NORMAL.inv_cdf(args.power)) ** 2
    if args.baseline is not None:
        a, b = args.baseline, args.baseline + args.change
        if not (0 < a < 1 and 0 < b < 1):
            sys.exit("Shares must lie between 0 and 1. --change is in the same unit: 0.01 means one percentage point.")
        variance = a * (1 - a) + b * (1 - b)
    else:
        if args.spread <= 0:
            sys.exit("--spread must be above zero.")
        variance = 2 * args.spread**2
    each = math.ceil(reach * variance / args.change**2)
    print(
        f"{each:,} cases in each group, {2 * each:,} in total, to find a change of {args.change:+g} "
        f"with {args.power:.0%} power at a {args.alpha:.0%} significance level."
    )
    if args.per_day:
        days = math.ceil(2 * each / args.per_day)
        print(f"About {days} days at {args.per_day:,.0f} cases a day. Round up to whole weeks: {math.ceil(days / 7)}.")


def group(text):
    try:
        if "/" in text:
            good, total = (int(part) for part in text.split("/"))
            if not 0 <= good <= total or total == 0:
                raise ValueError
            return "share", good / total, None, total, good
        mean, spread, total = text.split(",")
        if float(spread) < 0 or int(total) < 2:
            raise ValueError
        return "average", float(mean), float(spread), int(total), None
    except ValueError:
        raise argparse.ArgumentTypeError(f"use successes/cases or average,deviation,cases: {text}") from None


def compare(args):
    (kind, a, spread_a, n_a, good_a), (kind_b, b, spread_b, n_b, good_b) = args.a, args.b
    if kind != kind_b:
        sys.exit("Give both groups in the same form.")
    if kind == "share":
        if min(good_a, n_a - good_a, good_b, n_b - good_b) < 10:
            sys.exit(
                "Too few cases: each group needs at least 10 successes and 10 failures. Collect more, or use an exact test."
            )
        pooled = (good_a + good_b) / (n_a + n_b)
        test_error = math.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
        error = math.sqrt(a * (1 - a) / n_a + b * (1 - b) / n_b)
    else:
        if min(n_a, n_b) < 30:
            sys.exit("Too few cases: each group needs at least 30. Collect more, or use a t-test.")
        error = test_error = math.sqrt(spread_a**2 / n_a + spread_b**2 / n_b)
        if not error:
            sys.exit("Neither group varies, so there is nothing to test.")
    share = args.split / 100
    drift = two_sided((n_a - (n_a + n_b) * share) / math.sqrt((n_a + n_b) * share * (1 - share)))
    if drift < 0.001:
        sys.exit(
            f"Groups are {n_a:,} and {n_b:,}, which doesn't fit a planned {args.split:g}% in A. "
            "Something is wrong with the assignment or tracking. Find it before reading the result."
        )
    change, margin = b - a, NORMAL.inv_cdf(1 - args.alpha / 2) * error
    p = two_sided(change / test_error)
    unit = (lambda x: f"{x * 100:+.2f} points") if kind == "share" else (lambda x: f"{x:+.4g}")
    print(f"A {a:.4g}, B {b:.4g}. Change {unit(change)}" + (f" ({change / a:+.1%})" if a else ""))
    print(f"{1 - args.alpha:.0%} range for the change: {unit(change - margin)} to {unit(change + margin)}. p = {p:.3g}")
    if p < args.alpha:
        print(
            "Reading: a difference this large would be unusual by chance alone. Judge from the range whether it is worth acting on."
        )
    else:
        print(
            "Reading: no clear difference. This doesn't prove the groups are equal; the range shows what is still possible."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_subparsers(dest="mode", required=True)
    one = modes.add_parser("size")
    one.add_argument("--baseline", type=float, help="share today, such as 0.10")
    one.add_argument("--spread", type=float, help="standard deviation of the measure")
    one.add_argument("--change", type=float, required=True, help="smallest change worth acting on, in the same unit")
    one.add_argument("--power", type=float, default=0.8)
    one.add_argument("--per-day", type=float, help="cases entering the experiment each day, both groups together")
    two = modes.add_parser("compare")
    two.add_argument("--a", type=group, required=True)
    two.add_argument("--b", type=group, required=True)
    two.add_argument("--split", type=float, default=50, help="planned percentage in A")
    for p in (one, two):
        p.add_argument("--alpha", type=float, default=0.05)
    args = parser.parse_args()
    if not 0 < args.alpha < 1 or not 0 < getattr(args, "power", 0.5) < 1 or not 0 < getattr(args, "split", 50) < 100:
        parser.error("alpha and power must lie between 0 and 1, split between 0 and 100")
    (size if args.mode == "size" else compare)(args)


if __name__ == "__main__":
    main()
