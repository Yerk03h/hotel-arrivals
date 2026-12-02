"""Run from any folder with: python /path/to/run.py"""
import json
from pathlib import Path

from src.forecast import load_bookings, backtest, score
from src.report import make_report

ROOT = Path(__file__).resolve().parent


def main():
    frame, audit = load_bookings(ROOT / "data" / "hotels.csv")
    train, test, daily = backtest(frame)
    scores = score(daily)
    audit.update(train_rows=len(train), test_rows=len(test),
                 gap_rows=len(frame) - len(train) - len(test),
                 training_on_books=int(train.on_books.sum()),
                 test_on_books=int(test.on_books.sum()), test_hotel_days=len(daily))
    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    (results / "audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    daily.to_csv(results / "daily_forecasts.csv", index=False, float_format="%.6f")
    scores.to_csv(results / "model_scores.csv", index=False, float_format="%.6f")
    make_report(ROOT, daily, scores, audit)
    print(scores.to_string(index=False, float_format=lambda x: f"{x:.2f}"))
    print(f"\nReport: {ROOT / 'Hotel_Arrivals_Report.pdf'}")


if __name__ == "__main__":
    main()
