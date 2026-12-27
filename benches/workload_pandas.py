"""Vectorized version of the same remote support calendar."""

from time import perf_counter_ns

import numpy as np
import pandas as pd

import workload as reference


def describe():
    return {
        **reference.describe(),
        "peer": "pandas DatetimeIndex + NumPy",
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "nonexistent": "NaT",
        "ambiguous": "both, in UTC order",
    }


setup = reference.setup


def calendar(sites, desk, slots):
    # Keep the two candidates adjacent so a row-major mask preserves slot order.
    shape = (len(sites) * len(slots), 2)
    candidates = np.empty(shape, dtype=np.int64)
    keep = np.empty(shape, dtype=bool)
    for i, site in enumerate(sites):
        rows = slice(i * len(slots), (i + 1) * len(slots))
        early = slots.tz_localize(site, ambiguous=True, nonexistent="NaT")
        late = slots.tz_localize(site, ambiguous=False, nonexistent="NaT")
        a, b = early.as_unit("s").asi8, late.as_unit("s").asi8
        candidates[rows, 0] = np.minimum(a, b)
        candidates[rows, 1] = np.maximum(a, b)
        keep[rows, 0] = ~early.isna()
        keep[rows, 1] = a != b

    ids, occurrence = np.nonzero(keep)
    utc = candidates[ids, occurrence]
    instants = pd.to_datetime(utc, unit="s", utc=True)
    london = instants.tz_convert(desk).tz_localize(None)
    return ids, utc, london


def inputs():
    sites = [reference.load(f"site{i}.tzif") for i in range(len(reference.SITES))]
    desk = reference.load("desk.tzif")
    slots = pd.date_range("2024-01-01 00:15", periods=reference.SLOT_COUNT, freq="30min")
    return sites, desk, slots


def peer():
    sites, desk, slots = inputs()
    calendar(sites, desk, slots)
    start = perf_counter_ns()
    result = calendar(sites, desk, slots)
    return perf_counter_ns() - start, result


def check(lines, expected):
    ids, utc, london = expected
    if not (len(lines) == len(ids) == len(utc) == len(london)):
        raise ValueError("Dispatch column lengths differ")
    # Compare the full vectorized result, then independently verify the same
    # lines with the scalar zoneinfo implementation outside both timers.
    rows = list(zip(ids, utc, london.to_pydatetime()))
    checked = reference.check(lines, rows)
    sites, desk, slots = inputs()
    reference.check(lines, reference.calendar(sites, desk, slots.to_pydatetime()))
    return checked
