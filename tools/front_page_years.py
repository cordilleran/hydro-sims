"""The front page's chart: the highest simulated level at Boothman's Oxbow each year. Writes it into index.html, between the two "years" marks.
Run: python tools/front_page_years.py"""
from pathlib import Path
import csv
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]
SILL, BASE, TOP = 503.1, 500.0, 504.8          # outlet sill; bottom and top of the chart (m)
W, H, LEFT, RIGHT, FOOT = 960, 250, 4, 96, 26

top = defaultdict(float)
with open(ROOT / "boothmans-oxbow/outputs/simulated_gauge_daily.csv") as f:
    for row in csv.DictReader(f):
        if row["level_m"]:
            year = int(row["date"][:4])
            top[year] = max(top[year], float(row["level_m"]))
years = range(min(top), max(top) + 1)
step = (W - LEFT - RIGHT) / len(years)
y = lambda level: (H - FOOT) * (TOP - level) / (TOP - BASE)

bars, labels = [], []
for i, year in enumerate(years):
    level = top.get(year)
    if level is None:
        continue
    x, joined = LEFT + i * step, level > SILL
    bars.append(f'<rect class="{"in" if joined else "out"}" x="{x:.1f}" y="{y(level):.1f}" width="{step * .68:.1f}" height="{H - FOOT - y(level):.1f}"><title>{year}: {level:.2f} m</title></rect>')
    if year % 10 == 0:
        labels.append(f'<text x="{x + step * .34:.1f}" y="{H - 8}" text-anchor="middle">{year}</text>')
joined = sum(v > SILL for v in top.values())
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Highest simulated river level each year, {min(top)} to {max(top)}. It passes the oxbow's outlet sill in {joined} years.">
{chr(10).join(bars)}
<line class="sill" x1="0" x2="{W - RIGHT + 4}" y1="{y(SILL):.1f}" y2="{y(SILL):.1f}"/>
<text x="{W - RIGHT + 10}" y="{y(SILL) - 2:.1f}">outlet sill</text><text x="{W - RIGHT + 10}" y="{y(SILL) + 13:.1f}">{SILL} m</text>
{chr(10).join(labels)}
</svg>'''
page = ROOT / "index.html"
html = page.read_text()
a, b = html.index("<!-- years -->"), html.index("<!-- /years -->")
page.write_text(html[:a] + "<!-- years -->\n" + svg + "\n" + html[b:])
print(f"{len(top)} years, {joined} above the sill")
