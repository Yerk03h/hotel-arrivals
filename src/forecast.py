"""Reconstruct seven-day snapshots and estimate eventual booking arrivals."""
from hashlib import sha256
from pathlib import Path
import calendar

import numpy as np
import pandas as pd

SOURCE_URL = ("https://raw.githubusercontent.com/rfordatascience/tidytuesday/"
              "d75aaa0d31596ad6487ae0db20138067d301e031/data/2020/2020-02-11/hotels.csv")
SHA256 = "7c2ae42a7353905ea136e5c2287f17c92c5435826598bfbb8491c6f0c7b1fc06"
TRAIN_END = pd.Timestamp("2016-11-30")
FREEZE = pd.Timestamp("2016-12-31")
TEST_START = pd.Timestamp("2017-01-08")
TEST_END = pd.Timestamp("2017-08-31")
DAY_KEYS = ["hotel", "arrival"]


def load_bookings(path: Path):
    """Validate the pinned public file and record the exclusions explicitly."""
    if sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("The CSV differs from the documented TidyTuesday release.")
    raw = pd.read_csv(path)
    month_number = dict(zip(calendar.month_name[1:], range(1, 13)))
    arrival = pd.to_datetime(dict(year=raw.arrival_date_year,
                                  month=raw.arrival_date_month.map(month_number),
                                  day=raw.arrival_date_day_of_month))
    frame = raw[["hotel", "market_segment", "lead_time"]].copy()
    frame["arrival"] = arrival
    frame["entered"] = arrival - pd.to_timedelta(raw.lead_time, unit="D")
    frame["closed"] = pd.to_datetime(raw.reservation_status_date)
    frame["showed"] = raw.is_canceled.eq(0)
    assert frame.showed.equals(raw.reservation_status.eq("Check-Out"))
    assert not frame.isna().any().any()
    # A final status before entry, or a checkout before arrival, breaks the chronology.
    impossible = (frame.closed < frame.entered) | (frame.showed & (frame.closed < arrival))
    frame = frame.loc[~impossible].copy()
    cutoff = frame.arrival - pd.Timedelta(days=7)
    frame["on_books"] = (frame.entered <= cutoff) & (frame.showed | (frame.closed > cutoff))
    frame["late_show"] = frame.showed & (frame.entered > cutoff)
    frame["lead_band"] = pd.cut(frame.lead_time, [-1, 30, 90, 180, np.inf],
                                labels=["0-30", "31-90", "91-180", "181+"]).astype(str)
    assert ((frame.on_books & frame.showed) | frame.late_show).equals(frame.showed)
    audit = {"raw_rows": len(raw), "raw_columns": raw.shape[1],
             "exact_repeat_rows_after_first": int(raw.duplicated().sum()),
             "impossible_rows": int(impossible.sum()), "usable_rows": len(frame),
             "raw_missing_by_column": {k: int(v) for k, v in raw.isna().sum().items() if v}}
    return frame, audit


def daily_grid(frame, start, end):
    """Include zero-arrival days, including days with no bookings at a hotel."""
    dates = pd.date_range(start, end)
    index = pd.MultiIndex.from_product([sorted(frame.hotel.unique()), dates], names=DAY_KEYS)
    totals = frame.groupby(DAY_KEYS).agg(actual=("showed", "sum"), on_books=("on_books", "sum"),
                                          late_actual=("late_show", "sum"))
    daily = totals.reindex(index, fill_value=0).reset_index()
    daily["month"] = daily.arrival.dt.month
    daily["weekday"] = daily.arrival.dt.dayofweek
    daily["loss_actual"] = daily.on_books + daily.late_actual - daily.actual
    return daily


def smooth_mean(train, future, target, detail_keys, parent_keys, prior_weight):
    """Add a fixed number of parent-average observations to each detailed mean."""
    parent = future[parent_keys].merge(train.groupby(parent_keys, as_index=False)[target].mean(),
                          on=parent_keys, how="left", validate="many_to_one")[target]
    groups = train.groupby(detail_keys)[target].agg(["sum", "count"]).reset_index()
    stats = future[detail_keys].merge(groups, on=detail_keys, how="left", validate="many_to_one")
    numerator = stats["sum"].fillna(0) + prior_weight * parent
    return (numerator / (stats["count"].fillna(0) + prior_weight)).to_numpy()


def backtest(frame):
    # Use complete arrival dates only. Do not selectively drop unresolved bookings.
    old = frame[frame.arrival <= TRAIN_END]
    if (old.closed > FREEZE).any():
        raise ValueError("A training outcome was unresolved at model freeze.")
    test = frame[frame.arrival.between(TEST_START, TEST_END)]
    train_days = daily_grid(old, frame.arrival.min(), TRAIN_END)
    future = daily_grid(test, TEST_START, TEST_END)

    # Calendar-only comparator and pickup model use the same calendar information.
    keys = ["hotel", "month", "weekday"]
    parent = ["hotel", "weekday"]
    future["calendar"] = smooth_mean(train_days, future, "actual", keys, parent, 4)
    future["late_expected"] = smooth_mean(train_days, future, "late_actual", keys, parent, 4)

    # A hotel's historical show rate supplies a fallback for small or unseen groups.
    active = test[test.on_books].copy()
    active["expected"] = smooth_mean(old[old.on_books], active, "showed",
                                     ["hotel", "market_segment", "lead_band"], ["hotel"], 30)
    expected = active.groupby(DAY_KEYS).expected.sum()
    future = future.join(expected.rename("early_expected"), on=DAY_KEYS)
    future["early_expected"] = future.early_expected.fillna(0)
    future["loss_expected"] = future.on_books - future.early_expected
    future["pickup_only"] = future.on_books + future.late_expected
    future["adjusted"] = future.early_expected + future.late_expected
    return old, test, future


MODELS = {
    "calendar": "Calendar only",
    "on_books": "Bookings on hand",
    "pickup_only": "Add late bookings only",
    "adjusted": "Adjusted forecast",
}


def score(days):
    records = []
    for hotel, rows in [("Both hotels", days), *days.groupby("hotel")]:
        for key, name in MODELS.items():
            errors = rows[key] - rows.actual
            records.append(dict(hotel=hotel, model=name, hotel_days=len(rows),
                                mae=errors.abs().mean(), bias=errors.mean(),
                                rmse=np.sqrt(np.mean(errors ** 2))))
    return pd.DataFrame(records)
