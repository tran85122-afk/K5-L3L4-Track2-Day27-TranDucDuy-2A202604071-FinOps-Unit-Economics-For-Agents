"""Vẽ pareto.csv thành pareto.svg (không cần matplotlib).

    python ex03_cascade_pareto/plot_pareto.py
"""

from __future__ import annotations

import csv
from html import escape

from cascade import generate_eval_dataset, large_only

W, H = 760, 480
ML, MR, MT, MB = 80, 40, 96, 64
X_MAX, Y_MIN, Y_MAX = 0.009, 0.80, 1.00
GATE = 0.90
BLUE, ORANGE = "#257de0", "#f47230"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def sx(cost: float) -> float:
    return ML + cost / X_MAX * (W - ML - MR)


def sy(rate: float) -> float:
    return MT + (Y_MAX - rate) / (Y_MAX - Y_MIN) * (H - MT - MB)


def text(x, y, s, size=12, fill=INK2, anchor="start", weight="normal"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(s)}</text>')


def load(path="pareto.csv"):
    with open(path, encoding="utf-8") as f:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]


def group_points(rows):
    groups: dict[tuple, list] = {}
    for r in rows:
        groups.setdefault((round(r["cost_per_resolved"], 8), r["resolution_rate"]), []).append(r)
    points = []
    for (cost, rate), rs in groups.items():
        ths = [r["threshold"] for r in rs]
        label = f"{min(ths):.1f}" if len(ths) == 1 else f"{min(ths):.1f}–{max(ths):.1f}"
        points.append({"cost": cost, "rate": rate, "label": label, "ths": ths,
                       "escalation": rs[0]["escalation_rate"]})
    return sorted(points, key=lambda p: p["cost"])


def render(rows, base) -> str:
    pts = group_points(rows)
    chosen = min((p for p in pts if p["rate"] >= GATE), key=lambda p: p["cost"])
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
           f'font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
           f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
           text(ML, 28, "Đường Pareto: cost per resolved ticket và resolution rate", 16, INK, weight="600"),
           text(ML, 48, "Cascade Haiku 5.5 → Sonnet 5.5, 1.000 ticket giả lập, human_cost = $0", 12)]

    lx = ML
    out.append(f'<circle cx="{lx + 5}" cy="70" r="5" fill="{BLUE}"/>')
    out.append(text(lx + 16, 74, "Cascade (mỗi điểm là một ngưỡng confidence)"))
    lx += 300
    out.append(f'<rect x="{lx}" y="65" width="10" height="10" rx="2" fill="{ORANGE}"/>')
    out.append(text(lx + 16, 74, "100% Sonnet (baseline)"))

    for i in range(10):
        v = i * 0.001
        x = sx(v)
        out.append(f'<line x1="{x:.1f}" y1="{MT}" x2="{x:.1f}" y2="{H - MB}" stroke="{GRID}" stroke-width="1"/>')
        out.append(text(x, H - MB + 18, f"${v:.3f}", 11, anchor="middle"))
    for i in range(5):
        v = Y_MIN + i * 0.05
        y = sy(v)
        out.append(f'<line x1="{ML}" y1="{y:.1f}" x2="{W - MR}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        out.append(text(ML - 8, y + 4, f"{v:.0%}", 11, anchor="end"))
    out.append(f'<line x1="{ML}" y1="{H - MB}" x2="{W - MR}" y2="{H - MB}" stroke="{AXIS}" stroke-width="1"/>')
    out.append(text((ML + W - MR) / 2, H - 18, "Cost per resolved ticket (USD)", 12, anchor="middle"))
    out.append(f'<text transform="translate(22 {(MT + H - MB) / 2:.1f}) rotate(-90)" font-size="12" '
               f'fill="{INK2}" text-anchor="middle">Resolution rate</text>')

    gy = sy(GATE)
    out.append(f'<line x1="{ML}" y1="{gy:.1f}" x2="{W - MR}" y2="{gy:.1f}" stroke="{INK2}" '
               f'stroke-width="1" stroke-dasharray="4 4"/>')
    out.append(text(W - MR - 4, gy + 16, "Eval gate 90%", 11, anchor="end"))

    path = " ".join(f'{"M" if i == 0 else "L"}{sx(p["cost"]):.1f},{sy(p["rate"]):.1f}' for i, p in enumerate(pts))
    out.append(f'<path d="{path}" fill="none" stroke="{BLUE}" stroke-width="2" stroke-linejoin="round"/>')

    for p in pts:
        x, y = sx(p["cost"]), sy(p["rate"])
        tip = (f'Ngưỡng {p["label"]}: resolution {p["rate"]:.1%}, escalate {p["escalation"]:.1%}, '
               f'${p["cost"]:.5f}/resolved')
        out.append(f'<g><title>{escape(tip)}</title>'
                   f'<circle cx="{x:.1f}" cy="{y:.1f}" r="12" fill="transparent"/>'
                   f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{BLUE}" stroke="#ffffff" stroke-width="2"/></g>')
        is_chosen = p is chosen
        label = f"{p['label']} (chọn)" if is_chosen else p["label"]
        dy = -12 if p["rate"] > 0.975 else 18
        out.append(text(x + (0 if p["rate"] > 0.975 else 8), y + dy, label, 11,
                        INK if is_chosen else INK2, "middle" if p["rate"] > 0.975 else "start",
                        "600" if is_chosen else "normal"))

    bx, by = sx(base["cost_per_resolved"]), sy(base["resolution_rate"])
    tip = f'100% Sonnet: resolution {base["resolution_rate"]:.1%}, ${base["cost_per_resolved"]:.5f}/resolved'
    out.append(f'<g><title>{escape(tip)}</title>'
               f'<rect x="{bx - 12:.1f}" y="{by - 12:.1f}" width="24" height="24" fill="transparent"/>'
               f'<rect x="{bx - 5:.1f}" y="{by - 5:.1f}" width="10" height="10" rx="2" fill="{ORANGE}" '
               f'stroke="#ffffff" stroke-width="2"/></g>')
    out.append(text(bx, by + 20, "Sonnet", 11, INK2, "middle"))
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    base = large_only(generate_eval_dataset())
    with open("pareto.svg", "w", encoding="utf-8") as f:
        f.write(render(load(), base))
    print("Đã ghi pareto.svg")
