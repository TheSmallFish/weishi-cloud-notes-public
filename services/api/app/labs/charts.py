from math import isfinite
from xml.sax.saxutils import escape

from .access import fail
from .results import download, reading_source


WIDTH = 620
HEIGHT = 320
MARGIN = 56


def save_chart(db, actor, horizontal, vertical, shape, task_id=None, version_id=None):
    field_list, readings = reading_source(db, actor, task_id, version_id)
    fields = {field["key"]: field for field in field_list}
    if horizontal not in fields or vertical not in fields:
        fail("INVALID_INPUT", 422)
    pair = [(row["values"].get(horizontal), row["values"].get(vertical)) for row in readings]
    series = [(x, y) for x, y in pair if x is not None and y is not None and isfinite(x) and isfinite(y)]
    if not series:
        fail("NO_RECORD", 404)

    def label(key):
        field = fields[key]
        return escape(field["label"] + (f" ({field['unit']})" if field["unit"] else ""))

    xs, ys = zip(*series)
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    xs_span = max_x - min_x
    ys_span = max_y - min_y
    points = [
        (MARGIN + ((x - min_x) / xs_span if xs_span else 0.5) * (WIDTH - 2 * MARGIN),
         HEIGHT - MARGIN - ((y - min_y) / ys_span if ys_span else 0.5) * (HEIGHT - 2 * MARGIN))
        for x, y in series
    ]
    output = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">',
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#ffffff"/>',
        f'<path d="M{MARGIN} {MARGIN} V{HEIGHT-MARGIN} H{WIDTH-MARGIN}" fill="none" stroke="#536984"/>',
        f'<text x="{MARGIN}" y="{MARGIN-12}" font-size="14" fill="#112a48">{label(vertical)}</text>',
        f'<text x="{WIDTH-MARGIN}" y="{HEIGHT-15}" text-anchor="end" font-size="14" fill="#112a48">{label(horizontal)}</text>',
        f'<text x="{MARGIN}" y="{HEIGHT-MARGIN+16}" font-size="11">{min_x:.6g}</text>',
        f'<text x="{WIDTH-MARGIN}" y="{HEIGHT-MARGIN+16}" text-anchor="end" font-size="11">{max_x:.6g}</text>',
        f'<text x="{MARGIN-6}" y="{MARGIN}" text-anchor="end" font-size="11">{max_y:.6g}</text>',
        f'<text x="{MARGIN-6}" y="{HEIGHT-MARGIN}" text-anchor="end" font-size="11">{min_y:.6g}</text>',
    ]
    if shape == "line":
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        output.append(f'<polyline points="{coords}" fill="none" stroke="#2459ad" stroke-width="2"/>')
    for (x, y), (value_x, value_y) in zip(points, series):
        output.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="#2459ad"><title>{value_x}, {value_y}</title></circle>')
    output.append("</svg>")
    return download("\n".join(output).encode(), "image/svg+xml", "实验读数图.svg")
