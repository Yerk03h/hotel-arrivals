"""Lay out the report using the computed tables and the same chart functions as the README."""
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from .charts import INK, TEAL, MID, LIGHT, HEIGHT, error_chart, monthly_chart, export_png

W, H = A4
L, BODY = 48, W - 96
PAPER = "https://doi.org/10.1016/j.dib.2018.11.126"
DATA = "https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11"


class Page:
    def __init__(self, c, number, section):
        self.c = c
        self.text(36, "SDS 307  /  MODERN REGRESSION ANALYSIS", 9, "Helvetica-Bold", TEAL)
        self.text(36, section.upper(), 9, "Helvetica", MID, right=W-L)
        self.rule(48)
        self.rule(H-45)
        self.text(H-28, "Bekbatyr Yerkebulan   /   Hotel arrivals", 9, color=MID)
        self.text(H-28, f"{number} / 4", 9, color=MID, right=W-L)
        self.y = 76

    def text(self, top, text, size=11, font="Helvetica", color=INK, x=L, right=None):
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, size)
        if right is None:
            self.c.drawString(x, H-top, text)
        else:
            self.c.drawRightString(right, H-top, text)

    def rule(self, y):
        self.c.setStrokeColor(HexColor(LIGHT))
        self.c.setLineWidth(0.8)
        self.c.line(L, H-y, W-L, H-y)

    def para(self, text, size=11.5, leading=16.6, font="Helvetica", color=INK, gap=12):
        style = ParagraphStyle("body", fontName=font, fontSize=size, leading=leading,
                               textColor=HexColor(color), alignment=TA_LEFT)
        p = Paragraph(text, style)
        _, height = p.wrap(BODY, 1000)
        p.drawOn(self.c, L, H-self.y-height)
        self.y += height + gap

    def title(self, text):
        self.para(text, 31, 34, "Times-Bold", gap=16)

    def heading(self, text):
        self.para(text, 14, 18, "Helvetica-Bold", gap=5)

    def figure(self, draw):
        self.c.saveState()
        self.c.translate(L, H-self.y-HEIGHT)
        draw(self.c)
        self.c.restoreState()
        self.y += HEIGHT + 6

    def table(self, headers, rows, widths):
        for index, row in enumerate([headers, *rows]):
            height = 24
            if index == 0:
                self.c.setFillColor(HexColor("#E7F1EF"))
                self.c.rect(L, H-self.y-height, BODY, height, fill=1, stroke=0)
            x = L
            for col, (item, width) in enumerate(zip(row, widths)):
                self.text(self.y+16, str(item), 9.5 if index == 0 else 10.5,
                          "Helvetica-Bold" if index == 0 else "Helvetica",
                          right=x+width-6 if col else None, x=x+6)
                x += width
            self.y += height
            self.rule(self.y)
        self.y += 14

    def finish(self):
        if self.y > H - 48:
            raise ValueError(f"Page content reaches footer at {self.y:.1f} points")
        self.c.showPage()


def make_report(root, days, scores, audit):
    c = canvas.Canvas(str(root / "Hotel_Arrivals_Report.pdf"), pagesize=A4, invariant=1)
    c.setTitle("How many hotel bookings will arrive next week?")
    c.setAuthor("Bekbatyr Yerkebulan")
    figs = root / "figures"
    figs.mkdir(exist_ok=True)
    export_png(figs, "forecast_errors", lambda fig: error_chart(fig, scores))
    export_png(figs, "monthly_errors", lambda fig: monthly_chart(fig, days))
    maes = scores[scores.hotel == "Both hotels"].set_index("model").mae
    raw, adj = maes["Bookings on hand"], maes["Adjusted forecast"]
    grouped = days.groupby("hotel").sum(numeric_only=True)
    p = Page(c, 1, "Research question & main result")
    p.title("How many hotel bookings will<br/>arrive next week?")
    p.para("A seven-day forecast for a city hotel in Lisbon and a resort hotel in the Algarve, Portugal.",
           14, 19, color=MID, gap=18)
    p.heading("The planning question")
    p.para("A front-desk manager preparing next week’s arrivals list can already count reservations. "
           "How much would the forecast improve by allowing for cancellations, no-shows and new bookings "
           "made in the final week? One arrival here means one booking that went ahead. "
           "A family reservation counts once.")
    p.heading("Main result")
    p.para(f"Across <b>{len(days):,} hotel-days</b>, the adjusted forecast missed by <b>{adj:.2f} bookings</b> "
           f"per hotel-day on average, compared with <b>{raw:.2f}</b> when using the reservations on hand. "
           f"That is a <b>{1-adj/raw:.1%} reduction</b> in average error over the held-out period.")
    p.figure(lambda fig: error_chart(fig, scores))
    p.para("Figure 1. Each hotel and date receives equal weight. Smaller values mean forecasts were closer "
           "to the recorded number of arrivals.", 10, 14, color=MID)
    p.heading("Why the count changes")
    p.para(f"During the test, {days.late_actual.sum():,} bookings were made after the seven-day cutoff and "
           f"arrived. Only {days.loss_actual.sum():,} bookings that were already on hand failed to arrive. "
           "Counting reservations alone therefore tended to understate the coming workload.")
    p.finish()

    p = Page(c, 2, "Data & forecast design")
    p.title("Reconstructing the booking list")
    p.para(f"The public Hotel Booking Demand data contain <b>{audit['raw_rows']:,} rows and "
           f"{audit['raw_columns']} columns</b>. Each row is one booking with a scheduled arrival from "
           "July 2015 through August 2017. The combined file adds a hotel label to the 31 variables "
           "in each original hotel file.")
    p.heading("1. Set the clock seven days back")
    p.para("Subtract lead time from the scheduled arrival date to infer when a booking was entered. At the end of "
           "day D−7, count bookings already entered and still active. Remove cancellations already recorded by "
           "that day. The last status and its date reconstruct the historical list and verify outcomes. They "
           "never enter the show-rate model as predictors.")
    p.heading("2. Estimate which bookings on the list will arrive")
    p.para("Learn a show-up rate from earlier active reservations at the same hotel, in the same market segment "
           "(such as direct or group bookings), and with similar original lead times. Small groups borrow the "
           "hotel-wide rate. Add the probabilities for all active bookings to get expected arrivals from the list.")
    p.heading("3. Add guests who will book in the final week")
    p.para("Count historical bookings that were entered after D−7 and actually showed up. Average this count "
           "by hotel, arrival month and weekday. Sparse calendar groups borrow the hotel’s weekday average. "
           "This gives a separate estimate of arrivals missing from the current list.")
    ex = days.iloc[0]
    p.heading("A worked example from the first test day")
    p.para(f"Lisbon, 8 January 2017. The hotel had <b>{ex.on_books:.0f}</b> reservations on hand on 1 January. "
           f"The model expected {ex.loss_expected:.1f} of these to fall through and {ex.late_expected:.1f} "
           f"new bookings to arrive. Forecast = {ex.on_books:.0f} − {ex.loss_expected:.1f} + {ex.late_expected:.1f} "
           f"= <b>{ex.adjusted:.1f}</b>. The hotel recorded <b>{ex.actual:.0f}</b> arrivals.")
    p.heading("Data checks")
    p.para(f"All {audit['raw_rows']:,} rows passed the date-order checks. The inputs used here were complete. "
           f"The file contains {audit['exact_repeat_rows_after_first']:,} exact repeats beyond the first copy. "
           "The authors removed booking identifiers, so identical records may describe separate bookings. "
           "All rows were retained. Changes to bookings are a limitation of the reconstructed snapshots.",
           10.5, 14.8)
    p.finish()

    p = Page(c, 3, "Evaluation")
    p.title("A test on later arrivals")
    p.para(f"The model learned from {audit['train_rows']:,} bookings due from July 2015 through November 2016. "
           "All their final statuses were known by the 31 December model freeze. The first test forecast used "
           "1 January’s booking list for 8 January. Testing continued through 31 August 2017. "
           f"The gap contained {audit['gap_rows']:,} bookings, and the test contained {audit['test_rows']:,}.")
    p.para("The model stayed fixed throughout the test. The bookings-on-hand forecast uses the seven-day count "
           "directly. The calendar forecast uses only the historical hotel, weekday and month. The late-bookings-only "
           "version adds expected final-week arrivals to the count and assumes every reservation on hand will arrive.")
    p.figure(lambda fig: monthly_chart(fig, days))
    p.para("Figure 2. Errors were averaged across both hotels by arrival month. January covers 8–31 January. "
           "The adjustment improved on the booking count in every month shown.", 10, 14, color=MID)
    p.heading("How large was the error at each hotel?")
    pivot = scores.pivot(index="model", columns="hotel", values="mae")
    p.table(["Mean absolute error", "Lisbon", "Algarve", "Both hotels"],
            [(name, *[f"{pivot.loc[name, h]:.2f}" for h in ["City Hotel", "Resort Hotel", "Both hotels"]])
             for name in maes.index], [204, 88, 91, BODY-383])
    p.para("Mean absolute error counts the size of a miss in either direction. A forecast of 47 bookings "
           "when 50 arrive contributes an error of three. The averages above use 236 dates for each hotel.", 10.5, 15)
    p.finish()

    p = Page(c, 4, "Interpretation & reflection")
    p.title("When two errors cancel out")
    p.para("The total forecast was close to the total number of arrivals, but that agreement hides a problem "
           "at the city hotel. Compare what the model expected to happen during the last week with what the "
           "booking records show.")
    rows = []
    for hotel, name in [("City Hotel", "Lisbon"), ("Resort Hotel", "Algarve")]:
        g = grouped.loc[hotel]
        for title, obs, est in [("Failed to arrive", "loss_actual", "loss_expected"),
                                ("Booked late and arrived", "late_actual", "late_expected")]:
            rows.append((name, title, f"{g[obs]:,.0f}", f"{g[est]:,.0f}"))
    p.table(["Hotel", "Final-week change", "Observed", "Forecast"], rows,
            [77, 185, 113, BODY-375])
    city = grouped.loc["City Hotel"]
    p.para(f"In Lisbon the model overestimated failed arrivals by <b>{city.loss_expected-city.loss_actual:,.0f}</b> "
           f"and overestimated late arrivals by <b>{city.late_expected-city.late_actual:,.0f}</b>. "
           f"Because one quantity is subtracted and the other added, the total missed by just "
           f"<b>{abs(city.adjusted-city.actual):,.0f} bookings</b> across 236 days. That small total miss "
           "conceals day-to-day errors.")
    p.heading("What a hotel could do with the forecast")
    p.para("Use the adjusted count as a starting point for the front-desk arrivals list. Monitor actual late "
           "arrivals and failed reservations separately each week. If both estimates drift, update the rates "
           "before using the forecast to change staffing. Staff hours would also require party size, arrival "
           "times and service time.")
    p.heading("What I learned")
    p.para("I learned that a forecast can get close to the final total while getting two parts of the calculation "
           "wrong. Checking cancellations and last-minute bookings separately showed me a weakness that the "
           "overall error concealed.")
    p.heading("Scope and sources")
    p.para("These results cover two properties and one eight-month test period. The source contains final records "
           "and dates, so earlier edits to arrival dates or market segments cannot be recovered. A live trial "
           "would need timestamped snapshots. Booking arrivals measure front-desk volume only indirectly.", 10.5, 14.8)
    p.para(f'Antonio, de Almeida &amp; Nunes (2019). <link href="{PAPER}" color="{TEAL}">Hotel booking demand datasets</link>, '
           f'Data in Brief 22, 41–49. <link href="{DATA}" color="{TEAL}">TidyTuesday combined CSV and data dictionary</link> '
           '(11 February 2020).', 9.7, 13.5, color=MID)
    p.finish()
    c.save()
