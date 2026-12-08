"""Builds docs/visit/Visit_Timing_Sheet.pdf (two printed pages: timing sheet, presence log)."""
from pathlib import Path
from reportlab.lib.pagesizes import letter, landscape
from reportlab.pdfgen import canvas
from reportlab.lib import colors

OUT = Path(__file__).with_name("Visit_Timing_Sheet.pdf")
W, H = landscape(letter)
INK, GREY, LIGHT = colors.HexColor("#1a1a1a"), colors.HexColor("#6b6b6b"), colors.HexColor("#e6e6e6")


def header(c, title, sub):
    c.setFillColor(INK); c.setFont("Helvetica-Bold", 15); c.drawString(36, H - 40, title)
    c.setFont("Helvetica", 8.5); c.setFillColor(GREY); c.drawString(36, H - 54, sub)
    c.setFillColor(INK); c.setFont("Helvetica", 9)
    x = 36
    for lab, w in (("Company", 150), ("Date / session", 100), ("Station", 110), ("Observer", 90), ("Watch synced to", 100), ("Sheet __ of __", 70)):
        c.drawString(x, H - 76, lab); c.line(x, H - 90, x + w - 8, H - 90); x += w


def grid(c, cols, top, rows, rh):
    x0 = 36; tw = sum(w for _, w in cols)
    c.setFont("Helvetica-Bold", 8); c.setFillColor(LIGHT); c.rect(x0, top - 26, tw, 26, fill=1, stroke=0); c.setFillColor(INK)
    x = x0
    for lab, w in cols:
        for k, part in enumerate(lab.split("\n")):
            c.drawString(x + 3, top - 11 - 9 * k, part)
        x += w
    c.setLineWidth(0.4); c.setStrokeColor(GREY)
    y = top - 26
    for r in range(rows + 1):
        c.line(x0, y - r * rh, x0 + tw, y - r * rh)
    x = x0
    for _, w in cols + [("", 0)]:
        c.line(x, top, x, y - rows * rh); x += w
    c.setFont("Helvetica", 6.5); c.setFillColor(GREY)
    for r in range(rows):
        c.drawRightString(x0 - 3, y - r * rh - rh + 5, str(r + 1))
    c.setFillColor(INK); c.setStrokeColor(INK)
    return y - rows * rh


c = canvas.Canvas(str(OUT), pagesize=landscape(letter))
c.setTitle("Warehouse visit timing sheet")
header(c, "Timing sheet: one station", "Clock time to the second (hh:mm:ss). One row per order at THIS station. Keep orders that went wrong; say why in Note.")
cols = [("Order ID", 78), ("Wave /\nrelease ID", 58), ("Arrived\n(ready to start)", 82), ("Started", 72), ("Finished", 72),
        ("Worker\n(initials/ID)", 66), ("Lines", 38), ("Units", 40), ("Note (interrupted, rework, waiting on\nstock, system down, truck late...)", 214)]
end = grid(c, cols, H - 102, 22, 19)
c.setFont("Helvetica", 7.6); c.setFillColor(GREY)
foot = ["Picking: picker takes the list -> tote set down at packing.   Packing: packer picks up tote -> box sealed and labeled.   Loading: box leaves the packing table -> on truck or pallet.",
        "Arrived = the moment this order could first be worked here (released to the floor, or finished at the station before). Started = a worker begins it. Finished = it is done here.",
        "Targets: 300 timed orders per station across the build sessions; at least 80 orders in each test session. Fill the presence log every 30 minutes."]
for i, t in enumerate(foot):
    c.drawString(36, end - 14 - 10 * i, t)
c.showPage()

header(c, "Presence log: who is actually working", "Every 30 minutes, every station. Scheduled = on the rota today. Present = actually doing this station's work during the block.")
cols = [("Block start", 62), ("Block end", 58), ("Station", 80), ("Scheduled", 56), ("Present", 50), ("Who is present\n(initials/ID)", 140), ("If fewer than scheduled: who is missing and why\n(absent, break, moved to another task...)", 274)]
end = grid(c, cols, H - 102, 24, 18)
c.setFont("Helvetica", 7.6); c.setFillColor(GREY)
foot = ["Why this page matters: on test companies with absences the model's time error stayed near 47% because it assumed the full crew (changelog C-018).",
        "A worker on break or moved to another task counts as not present for that block. Note the minute they left or came back in the last column if it was mid-block."]
for i, t in enumerate(foot):
    c.drawString(36, end - 14 - 10 * i, t)
c.showPage(); c.save()
print(OUT)
