"""Draw scalable charts in PDF points and export the same figures as PNG."""
import calendar

import pypdfium2 as pdfium
from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas

from .forecast import MODELS

INK, TEAL, LIGHT, MID, RUST = "#183138", "#087C73", "#DAE5E3", "#526C73", "#AE532F"
WIDTH, HEIGHT = 496, 217


def label(c, x, y, text, size=10, color=INK, font="Helvetica", align="left"):
    c.setFillColor(HexColor(color))
    c.setFont(font, size)
    getattr(c, {"left": "drawString", "right": "drawRightString", "center": "drawCentredString"}[align])(
        x, y, str(text))


def line(c, x1, y1, x2, y2, color=LIGHT, width=0.7):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(width)
    c.line(x1, y1, x2, y2)


def error_chart(c, scores):
    label(c, 0, 199, "Which forecast came closest?", 15, font="Helvetica-Bold")
    data = scores[scores.hotel == "Both hotels"].set_index("model").mae
    x0, unit = 144, 21
    for tick in range(0, 17, 4):
        x = x0 + tick * unit
        line(c, x, 46, x, 175)
        label(c, x, 31, tick, 9, MID, align="center")
    label(c, 0, 167, "Forecast method", 9, MID)
    for i, name in enumerate(MODELS.values()):
        y = 146 - 29 * i
        value = data[name]
        color = TEAL if name == "Adjusted forecast" else "#729096"
        label(c, 0, y - 2, name, 10)
        c.setFillColor(HexColor(color))
        c.rect(x0, y - 6, unit * value, 12, fill=1, stroke=0)
        label(c, x0 + unit * value + 7, y - 3, f"{value:.2f}", 10, font="Helvetica-Bold")
    label(c, x0, 10, "Mean absolute error (bookings per hotel-day)", 10, MID)


def monthly_chart(c, days):
    label(c, 0, 199, "How did errors change through the test period?", 15, font="Helvetica-Bold")
    x0, x1, y0, y1 = 44, 477, 39, 151
    label(c, 0, 166, "Mean absolute error (bookings per hotel-day)", 10, MID)
    for tick in range(0, 21, 5):
        y = y0 + tick / 20 * (y1 - y0)
        line(c, x0, y, x1, y)
        label(c, x0 - 8, y - 3, tick, 9, MID, align="right")
    for key, color, dash in [("on_books", RUST, [4, 2]), ("adjusted", TEAL, [])]:
        monthly = (days[key] - days.actual).abs().groupby(days.month).mean()
        points = [(x0 + i * (x1-x0) / (len(monthly)-1), y0 + v / 20 * (y1-y0))
                  for i, v in enumerate(monthly)]
        c.setDash(dash)
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            line(c, xa, ya, xb, yb, color, 2)
        c.setDash([])
        c.setFillColor(HexColor(color))
        for (x, y), month in zip(points, monthly.index):
            c.circle(x, y, 2.8, stroke=0, fill=1)
            if key == "adjusted":
                label(c, x, 24, calendar.month_abbr[month], 9, MID, align="center")
    label(c, x0, 4, "Arrival month in 2017", 9, MID)
    label(c, 274, 4, "Bookings on hand", 9, RUST)
    label(c, 391, 4, "Adjusted forecast", 9, TEAL)


def export_png(directory, stem, draw):
    """Save a portable image for the GitHub README and for sharing."""
    from io import BytesIO
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=(WIDTH + 20, HEIGHT + 10))
    c.translate(10, 5)
    draw(c)
    c.save()
    with pdfium.PdfDocument(buffer.getvalue()) as pdf:
        pdf[0].render(scale=2.5).to_pil().save(directory / f"{stem}.png")
