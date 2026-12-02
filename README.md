# How many hotel bookings will arrive next week?

A seven-day forecast for two Portuguese hotels. This project turns reservation records into the number of bookings a front desk could expect to receive each day.

[Read the illustrated report](Hotel_Arrivals_Report.pdf) · [Browse the Python analysis](src/forecast.py) · [View the portfolio](PORTFOLIO.md)

## Question

Seven days before an arrival date, can a hotel improve on simply counting the reservations in its system? The forecast must allow for two things that can still happen. Some reservations will fall through, and other guests will book in the final week.

## Data

The combined TidyTuesday version of *Hotel Booking Demand Datasets* contains **119,390 records and 32 original CSV columns**. Each row describes one booking with a scheduled arrival from 1 July 2015 through 31 August 2017. The original paper reports 79,330 bookings at the Lisbon city hotel and 40,060 at the Algarve resort. TidyTuesday combined the 31 common variables with a hotel label. The public CSV is included in its original form.

An arrival means one booking that went ahead, identified by its final checkout status. A family or group with a single reservation counts once. The target is daily booking arrivals for each property. Room occupancy, staff hours and individual guest counts are separate quantities.

[Original publication and variable definitions](https://doi.org/10.1016/j.dib.2018.11.126) · [TidyTuesday release and dictionary](https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11) · [Download the exact CSV](https://raw.githubusercontent.com/rfordatascience/tidytuesday/d75aaa0d31596ad6487ae0db20138067d301e031/data/2020/2020-02-11/hotels.csv)

## Method

**Rebuild the list as it stood seven days earlier.** The booking entry date equals scheduled arrival minus lead time. A reservation is on hand at the end of day D−7 if it was entered by that date and had not already been canceled. Cancellations recorded on D−7 are treated as known by the end of that day. Later no-shows are counted as failed arrivals. The final status and its date are used to reconstruct historical events and score predictions. Neither is a feature in the show-rate model.

**Estimate arrivals from existing reservations.** Fit the fraction of active bookings that went ahead for each hotel, market segment and lead-time band (7–30, 31–90, 91–180 and 181+ days among active bookings). A segment with very little history could have an extreme rate by chance. The estimate therefore adds the equivalent of 30 bookings at the hotel's historical show rate. For a group with 10 successes in 12 reservations and a hotel rate of 90%, the estimate is (10 + 30 × 0.90) / (12 + 30) = 88.1%. An unseen group uses the hotel rate.

**Estimate arrivals from new reservations.** Count the bookings that were entered after D−7 and actually arrived. Average the count for the same hotel, calendar month and weekday. Add the equivalent of four days at the hotel's weekday average to stabilize thinly observed combinations. This component captures weekly and seasonal patterns. The two smoothing weights are fixed modeling choices.

**Combine the estimates.** Add expected arrivals from reservations on hand to expected arrivals from new bookings. This count model keeps each source of error visible, gives predictions in bookings per day and requires no threshold for classifying guests.

**Test chronologically.** Training covers 74,843 bookings due through 30 November 2016. All training statuses were known by the 31 December freeze. A gap of 4,680 bookings due from 1 December to 7 January separates the two sets. The test uses 39,867 bookings due from 8 January through 31 August 2017, with the earliest forecast issued at the close of 1 January. Every calendar day at both hotels is included. No rates were updated during testing.

## Main result

Across 472 held-out hotel-days, the adjusted forecast reduced mean absolute error from **8.36 to 4.48 bookings per hotel-day**, a **46.4% reduction** against counting reservations on hand. Last-minute bookings accounted for 4,713 of the 24,400 actual arrivals, while only 935 reservations already on hand failed to arrive.

![Bar chart showing four forecast methods. Mean absolute errors are 13.06 for calendar only, 8.36 for bookings on hand, 5.73 for adding late bookings only, and 4.48 for the adjusted forecast.](figures/forecast_errors.png)

| Forecast method | Lisbon | Algarve | Both hotels |
| --- | ---: | ---: | ---: |
| Historical calendar average | 16.13 | 9.99 | 13.06 |
| Bookings on hand seven days before arrival | 7.64 | 9.08 | 8.36 |
| On hand plus expected late arrivals | 6.68 | 4.78 | 5.73 |
| Expected shows from on hand plus expected late arrivals | **4.52** | **4.45** | **4.48** |

All entries are mean absolute errors in bookings per hotel-day. If 50 arrive and 47 were forecast, that observation contributes three bookings of error. Each hotel has 236 test dates. The calendar comparator uses the same smoothing as the late-arrival estimate, applied to all arrivals.

### What the headline misses

At the Lisbon hotel, the model expected 1,265 failed reservations and 2,903 successful late bookings. The recorded counts were 648 and 2,310. The forecast overstated both components, but subtracting one and adding the other left the total only 24 bookings below the observed total. A manager should track both components separately. A low total bias can coexist with large errors on individual days.

The two properties may have different customers and booking policies. These results cannot establish how other hotels would perform. The source contains final booking records. Earlier date or segment changes cannot be reconstructed reliably. A prospective test would log the actual list each evening and compare it with subsequent arrivals.

## What I learned

I learned to check what information would have existed on the day a forecast was issued. Looking separately at failed reservations and new bookings also showed me how a seemingly accurate total can hide problems in both estimates.

## Code architecture

| File or stage | Responsibility |
| --- | --- |
| [run.py](run.py) | Runs validation, estimation, scoring and reporting in order. |
| [src/forecast.py](src/forecast.py) | Verifies the CSV, constructs booking dates and seven-day snapshots, fits the group means, generates forecasts and calculates errors. |
| [src/charts.py](src/charts.py) | Draws the model comparison and monthly errors. The PDF and exported images use the same chart functions. |
| [src/report.py](src/report.py) | Builds the four-page PDF from the calculated forecasts, scores and audit counts. |
| [results/audit.json](results/audit.json) | Source dimensions, missing values, duplicate count, chronology checks and split sizes. |
| [results/daily_forecasts.csv](results/daily_forecasts.csv) | One row per hotel and arrival date with actual arrivals, known bookings, expected and observed components, and all four forecasts. |
| [results/model_scores.csv](results/model_scores.csv) | Mean absolute error, signed bias (forecast minus actual) and root mean squared error, overall and per hotel. |

### Reading the daily results

For Lisbon on 8 January 2017, 33 bookings were on hand. The model expected about 4.1 losses and 8.4 late arrivals, yielding 37.3 expected arrivals. In reality, four bookings failed and seven came in late, giving 36 arrivals. Estimates retain fractions when scored because they represent expected counts.

In the CSV, the observed values reconcile as `actual = on_books - loss_actual + late_actual`. The forecast reconciles as `adjusted = on_books - loss_expected + late_expected`. The published table is rounded to six decimals.

### Data quality

The analysis verifies the exact release using its SHA-256 checksum. Date order and the correspondence between the cancellation flag and the final status are checked before modeling. No rows failed chronology checks. Missing values occur in children, country, agent and company, none of which the forecasts use. There are 31,994 exact repeats beyond the first occurrence. Since the public file omits booking identifiers, identical rows cannot reliably be classified as duplicated imports. The analysis preserves their booking counts.

## Run the project

Use Python 3.12. From the unzipped project directory on macOS or Linux, run:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

The CSV is bundled, so the analysis itself runs offline once the packages are installed. The script regenerates the report, the two charts and the result tables. For a replacement data copy, download the pinned CSV above and save it as `data/hotels.csv`.

**Data credit.** Nuno Antonio, Ana de Almeida and Luís Nunes (2019), *Hotel booking demand datasets*, Data in Brief, volume 22, pages 41–49. Combined file distributed by TidyTuesday. The analysis code and report were prepared for this portfolio with AI assistance.
