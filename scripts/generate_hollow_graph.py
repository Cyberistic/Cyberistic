#!/usr/bin/env python3
"""
Generate Cyberistic's animated Hollow Knight Shade Lord contribution graph SVG.

Reads a GitHub GraphQL contributionCalendar JSON payload (or fetches live via `gh api graphql`)
and builds a 100% pure-SVG + CSS-animated diorama where every real contribution cell
detaches from the 53x7 GitHub calendar, swarms into the towering Shade Lord of Hallownest,
faces off against The Knight's Pure Nail slash, and shatters back into the activity chart.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

# 28x23 Shade Lord silhouette mosaic (~310 solid pixels + ~55 orbiting Soul motes = 365 days!)
# Legend:
#   '.' = empty
#   'H' = Sweeping Abyssal Crown Horns (grand outer horns + fierce inner spikes)
#   'E' = Blazing Pure-White Shade Lord Eyes (3 fierce pairs)
#   'B' = Towering Void Carapace & Tattered Mantle
#   'C' = Outstretched Void Claws
SHADE_LORD_GRID = [
    "...HH..................HH...",
    "..HHH......H....H......HHH..",
    ".HHHH.....HH....HH.....HHHH.",
    ".HHHH.....HH....HH.....HHHH.",
    "..HHHH...HHH....HHH...HHHH..",
    "...HHHHH.HHHHHHHHHH.HHHHH...",
    "....HHHHHHHHHHHHHHHHHHHH....",
    ".....HHHBBBBBBBBBBBBHHH.....",
    "......HBBBBBBBBBBBBBBH......",
    "......BBBBEEBBBBEEBBBB......",
    "......BBBEEEBBBBEEEBBB......",
    "....C.BBBBBBBBBBBBBBBB.C....",
    "..CCC..BBBEEBBBBEEBBB..CCC..",
    ".CCCC..BBBBBBBBBBBBBB..CCCC.",
    ".CCC.C..BBBEEBBEEBBB..C.CCC.",
    "..C..C..BBBBBBBBBBBB..C..C..",
    ".....C..BBBBBBBBBBBB..C.....",
    ".......BBBBBBBBBBBBBB.......",
    "......BBBBBBBBBBBBBBBB......",
    ".....BBBBB.BBBBBB.BBBBB.....",
    "....BBBB...BBBBBB...BBBB....",
    "...BBB.....BB..BB.....BBB...",
    "...B.......B....B.......B...",
]

# Orbiting Soul/Void mote coordinates (grid-relative) for leftover / low-activity cells
AURA_RING_OFFSETS = [
    (-3, 2), (30, 2), (-4, 7), (31, 7), (-5, 13), (32, 13), (-3, 18), (30, 18),
    (1, -2), (8, -2), (14, -3), (20, -2), (26, -2),
    (-1, 22), (7, 24), (14, 25), (21, 24), (28, 22),
    (-6, 4), (33, 4), (-6, 10), (33, 10), (-6, 16), (33, 16),
    (-2, 0), (29, 0), (11, -2), (16, -2), (5, -1), (22, -1),
    (-4, 20), (31, 20), (2, 24), (25, 24), (10, 25), (17, 25),
    (-7, 8), (34, 8), (-7, 14), (34, 14), (-2, 11), (29, 11),
    (0, 5), (27, 5), (0, 19), (27, 19), (4, 24), (23, 24),
    (13, -4), (9, -3), (18, -3), (-5, 2), (32, 2), (-5, 19), (32, 19),
    (-8, 11), (35, 11), (-3, 23), (30, 23), (12, 26), (15, 26),
    (-1, 8), (28, 8), (-1, 16), (28, 16), (6, -2), (21, -2),
    (-3, 5), (30, 5), (-3, 15), (30, 15), (8, 25), (19, 25),
    (-4, 14), (31, 14), (-2, 24), (29, 24), (11, -4), (16, -4),
    (-7, 5), (34, 5), (-7, 17), (34, 17), (3, -2), (24, -2),
]

LEVEL_TO_COLOR = {
    "NONE": "#131926",
    "FIRST_QUARTILE": "#1b3b5a",
    "SECOND_QUARTILE": "#256d96",
    "THIRD_QUARTILE": "#52c4ff",
    "FOURTH_QUARTILE": "#eef6ff",
}

LEVEL_RANK = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

# Target fill color once morphed into the Shade Lord
TARGET_COLOR = {
    "E": "#38bdf8",      # Glowing Lifeblood eye-socket aura behind crisp white vector eyes
    "H": "#1a2540",      # Deep Abyssal obsidian horns with indigo sheen
    "C": "#152038",      # Shadow claws
    "B": "#11182c",      # Core Void carapace
    "S": "#5cc8ff",      # Orbiting Lifeblood/Soul motes
}

TARGET_STROKE = {
    "E": "#e0f2fe",
    "H": "#5c7cfa",
    "C": "#38bdf8",
    "B": "#2b3d63",
    "S": "#e0f2fe",
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            contributionLevel
            date
            weekday
          }
        }
      }
    }
  }
}
"""


def fetch_contributions(login: str) -> dict[str, Any]:
    cmd = [
        "gh", "api", "graphql",
        "-f", f"query={GRAPHQL_QUERY}",
        "-f", f"login={login}",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def extract_calendar(payload: dict[str, Any]) -> tuple[int, list[dict[str, Any]]]:
    cal = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    total = int(cal["totalContributions"])
    cells: list[dict[str, Any]] = []
    for week_idx, week in enumerate(cal["weeks"]):
        for day in week["contributionDays"]:
            cells.append({
                "col": week_idx,
                "row": int(day["weekday"]),
                "count": int(day["contributionCount"]),
                "level": day["contributionLevel"],
                "date": day["date"],
            })
    return total, cells


def build_shade_targets() -> dict[str, list[tuple[float, float]]]:
    """Return target (x, y) screen coordinates grouped by Shade Lord body part."""
    grid_h = len(SHADE_LORD_GRID)
    grid_w = len(SHADE_LORD_GRID[0])
    # Position Shade Lord on the right-center of the 900x400 canvas
    step = 11.2
    origin_x = 576.0 - (grid_w * step) / 2.0
    origin_y = 196.0 - (grid_h * step) / 2.0

    groups: dict[str, list[tuple[float, float]]] = {"E": [], "H": [], "C": [], "B": [], "S": []}
    for r, line in enumerate(SHADE_LORD_GRID):
        for c, ch in enumerate(line):
            if ch in groups:
                tx = origin_x + (c + 0.5) * step
                ty = origin_y + (r + 0.5) * step
                groups[ch].append((tx, ty))

    for oc, orow in AURA_RING_OFFSETS:
        tx = origin_x + (oc + 0.5) * step
        ty = origin_y + (orow + 0.5) * step
        groups["S"].append((tx, ty))

    return groups


def assign_cells_to_targets(
    cells: list[dict[str, Any]],
    targets: dict[str, list[tuple[float, float]]],
    grid_origin_x: float,
    grid_origin_y: float,
    grid_step_x: float,
    grid_step_y: float,
) -> list[dict[str, Any]]:
    """Assign each real contribution day to a specific pixel in the Shade Lord."""
    # Sort days by activity descending so brightest commits power the eyes, horns, and claws
    ranked = sorted(
        cells,
        key=lambda d: (LEVEL_RANK.get(d["level"], 0), d["count"], d["col"]),
        reverse=True,
    )

    priority_order = ["E", "H", "C", "B", "S"]
    assigned: list[dict[str, Any]] = []
    cursor = 0

    for part in priority_order:
        pts = list(targets[part])
        if not pts or cursor >= len(ranked):
            continue
        take = min(len(pts), len(ranked) - cursor)
        chunk = ranked[cursor : cursor + take]
        cursor += take

        # Sort both chunk and target points spatially by angle around centroid
        # so cells flow smoothly like liquid void without chaotic cross-screen tangle
        if part != "S":
            chunk_sorted = sorted(chunk, key=lambda d: (d["col"], d["row"]))
            pts_sorted = sorted(pts[:take], key=lambda p: (p[0], p[1]))
        else:
            chunk_sorted = sorted(chunk, key=lambda d: (d["col"] * 7 + d["row"]))
            pts_sorted = pts[:take]

        for cell, (tx, ty) in zip(chunk_sorted, pts_sorted):
            sx = grid_origin_x + cell["col"] * grid_step_x
            sy = grid_origin_y + cell["row"] * grid_step_y
            assigned.append({
                **cell,
                "sx": sx,
                "sy": sy,
                "tx": tx,
                "ty": ty,
                "part": part,
            })

    # If there are still leftover days (e.g. leap year > available aura offsets), wrap into extra aura
    extra_idx = 0
    while cursor < len(ranked):
        cell = ranked[cursor]
        cursor += 1
        angle = (extra_idx * 2.39996)  # golden angle
        radius = 152.0 + (extra_idx % 4) * 14.0
        tx = 572.0 + math.cos(angle) * radius * 1.15
        ty = 196.0 + math.sin(angle) * radius * 0.85
        sx = grid_origin_x + cell["col"] * grid_step_x
        sy = grid_origin_y + cell["row"] * grid_step_y
        assigned.append({
            **cell,
            "sx": sx,
            "sy": sy,
            "tx": tx,
            "ty": ty,
            "part": "S",
        })
        extra_idx += 1

    return assigned


def generate_svg(total_contributions: int, cells: list[dict[str, Any]]) -> str:
    width = 900
    height = 400
    duration = 16.0  # seconds

    # Calendar layout: 53 weeks centered cleanly on canvas
    num_cols = max((c["col"] for c in cells), default=52) + 1
    cell_size = 11.0
    step_x = 14.4
    step_y = 14.4
    cal_w = (num_cols - 1) * step_x + cell_size
    cal_h = 6 * step_y + cell_size
    grid_ox = (width - cal_w) / 2.0
    grid_oy = 154.0

    targets = build_shade_targets()
    assigned = assign_cells_to_targets(cells, targets, grid_ox, grid_oy, step_x, step_y)

    # Sort rendering order so eyes and soul motes draw on top of the void body
    z_order = {"S": 0, "B": 1, "C": 2, "H": 3, "E": 4}
    assigned.sort(key=lambda item: (z_order[item["part"]], item["col"], item["row"]))

    # Month labels across the 53 weeks
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    seen_months: set[tuple[int, int]] = set()
    month_labels_svg: list[str] = []
    last_label_x = -100.0
    for c in sorted(cells, key=lambda d: (d["col"], d["row"])):
        parts = c["date"].split("-")
        if len(parts) != 3:
            continue
        ym = (int(parts[0]), int(parts[1]))
        if ym not in seen_months:
            seen_months.add(ym)
            lx = grid_ox + c["col"] * step_x
            if lx - last_label_x >= 26.0 and lx <= width - 75.0:
                month_labels_svg.append(
                    f'<text x="{lx:.1f}" y="{grid_oy - 10:.1f}" class="cal-label">{month_names[ym[1] - 1]}</text>'
                )
                last_label_x = lx

    # Generate per-cell CSS keyframes + rect elements
    css_rules: list[str] = []
    rects_svg: list[str] = []

    for idx, item in enumerate(assigned):
        sx = item["sx"]
        sy = item["sy"]
        cx = sx + cell_size / 2.0
        cy = sy + cell_size / 2.0
        tx = item["tx"]
        ty = item["ty"]
        dx = tx - cx
        dy = ty - cy
        part = item["part"]
        start_fill = LEVEL_TO_COLOR.get(item["level"], "#131926")
        end_fill = TARGET_COLOR[part]

        # Deterministic gentle curve midpoint & stagger
        stagger = ((item["col"] * 7 + item["row"] * 13) % 29) / 29.0  # 0..1
        t_start = 20.5 + stagger * 4.5          # 20.5% - 25.0%
        t_mid = t_start + 5.5                   # 26.0% - 30.5%
        t_arrive = 33.0 + stagger * 4.5         # 33.0% - 37.5%
        t_hold_end = 71.5 + stagger * 2.0       # 71.5% - 73.5%
        t_scatter = t_hold_end + 3.2            # 74.7% - 76.7%
        t_return = 84.5 + stagger * 4.0         # 84.5% - 88.5%

        # Midpoint arc offset (swirls gracefully inward/upward)
        angle = math.atan2(dy, dx) + (0.65 if idx % 2 == 0 else -0.65)
        dist = math.hypot(dx, dy)
        arc = min(56.0, dist * 0.22)
        mx = dx * 0.52 + math.cos(angle) * arc
        my = dy * 0.52 + math.sin(angle) * arc - 14.0

        # Subtle breathing hover offset during boss hold
        bob_y = -4.0 if part in ("H", "E") else (-2.5 if part == "B" else -5.0)
        if part == "S":
            bob_x = 6.0 if idx % 2 == 0 else -6.0
            bob_y = -11.0 if idx % 3 == 0 else 8.0
        else:
            bob_x = 0.0

        # Shatter burst vector right when the Knight's Pure Nail hits (~71-75%)
        vx = tx - 572.0
        vy = ty - 196.0
        vlen = math.hypot(vx, vy) or 1.0
        burst_mag = 22.0 + (idx % 5) * 9.0
        bx = dx + (vx / vlen) * burst_mag
        by = dy + (vy / vlen) * burst_mag

        # Scale in monster form (tight mosaic tiles, soft cyan eye glow, tiny motes for S)
        if part == "S":
            s_end = 0.36 if item["level"] == "NONE" else 0.48
            op_end = 0.52 if item["level"] == "NONE" else 0.88
        elif part == "E":
            s_end = 0.62
            op_end = 0.55
        else:
            s_end = 0.96
            op_end = 0.98

        # Initial tremor offset
        trem_x = 2.0 if idx % 2 == 0 else -2.0
        trem_y = -1.8 if idx % 3 == 0 else 1.8

        # Compact single-line keyframe for minimal SVG size & 100% browser support
        kf = (
            f"@keyframes m{idx}{{"
            f"0%,{t_start - 1.5:.1f}%{{transform:translate(0,0) scale(1);fill:{start_fill};opacity:1}}"
            f"{t_start:.1f}%{{transform:translate({trem_x:.1f}px,{trem_y:.1f}px) scale(1.06);fill:{start_fill};opacity:1}}"
            f"{t_mid:.1f}%{{transform:translate({mx:.1f}px,{my:.1f}px) scale(0.76);fill:#4ea8de;opacity:0.92}}"
            f"{t_arrive:.1f}%{{transform:translate({dx:.1f}px,{dy:.1f}px) scale({s_end:.2f});fill:{end_fill};opacity:{op_end:.2f}}}"
            f"54%{{transform:translate({dx + bob_x:.1f}px,{dy + bob_y:.1f}px) scale({s_end:.2f});fill:{end_fill};opacity:{op_end:.2f}}}"
            f"{t_hold_end:.1f}%{{transform:translate({dx:.1f}px,{dy:.1f}px) scale({s_end:.2f});fill:{end_fill};opacity:{op_end:.2f}}}"
            f"{t_scatter:.1f}%{{transform:translate({bx:.1f}px,{by:.1f}px) scale(0.68);fill:#e0f2fe;opacity:0.95}}"
            f"{t_return:.1f}%,100%{{transform:translate(0,0) scale(1);fill:{start_fill};opacity:1}}"
            f"}}"
        )
        css_rules.append(kf)

        stroke_attr = f' stroke="{TARGET_STROKE[part]}" stroke-opacity="0.45" stroke-width="0.65"' if part in ("H", "C", "E", "B") else ""
        half = cell_size / 2.0
        rects_svg.append(
            f'<g transform="translate({cx:.1f},{cy:.1f})">'
            f'<rect x="{-half:.1f}" y="{-half:.1f}" width="{cell_size:.0f}" height="{cell_size:.0f}" rx="2.2" '
            f'fill="{start_fill}"{stroke_attr} style="animation:m{idx} {duration:.1f}s ease-in-out infinite"/>'
            f'</g>'
        )

    commits_fmt = f"{total_contributions:,}"
    all_css = "\n".join(css_rules)
    all_rects = "\n    ".join(rects_svg)
    all_months = "\n    ".join(month_labels_svg)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="Hollow Knight Shade Lord animated GitHub contribution graph ({commits_fmt} contributions)">
  <defs>
    <linearGradient id="slabBg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#06080e"/>
      <stop offset="50%" stop-color="#0a0e18"/>
      <stop offset="100%" stop-color="#06080f"/>
    </linearGradient>
    <radialGradient id="abyssRift" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.28"/>
      <stop offset="40%" stop-color="#4f46e5" stop-opacity="0.16"/>
      <stop offset="78%" stop-color="#0b1120" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#06080e" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="soulBurstGrad" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.95"/>
      <stop offset="38%" stop-color="#7dd3fc" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="slashGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0"/>
      <stop offset="55%" stop-color="#bae6fd" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="1"/>
    </linearGradient>
    <linearGradient id="bossLine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0"/>
      <stop offset="25%" stop-color="#94a3b8" stop-opacity="0.65"/>
      <stop offset="50%" stop-color="#f8fafc" stop-opacity="0.95"/>
      <stop offset="75%" stop-color="#94a3b8" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="groundGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#141c2f"/>
      <stop offset="100%" stop-color="#070a12"/>
    </linearGradient>
    <linearGradient id="knightShell" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#cbd5e1"/>
    </linearGradient>
    <filter id="eyeGlow" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="3.8" result="b"/>
      <feMerge>
        <feMergeNode in="b"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="slashGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="4.5" result="b"/>
      <feMerge>
        <feMergeNode in="b"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="softHalo" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.2" result="b"/>
      <feMerge>
        <feMergeNode in="b"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <style>
    .hud-left {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
      font-size: 10.5px;
      letter-spacing: 2.2px;
      fill: #7f95b8;
    }}
    .hud-right {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
      font-size: 10.5px;
      letter-spacing: 1.6px;
      fill: #94a9c9;
    }}
    .cal-label {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
      font-size: 9.5px;
      fill: #5d7294;
    }}
    .boss-eyebrow {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
      font-size: 9.5px;
      letter-spacing: 3.5px;
      fill: #7dd3fc;
    }}
    .boss-title {{
      font-family: 'Cinzel', 'Didot', 'Palatino Linotype', Georgia, serif;
      font-weight: 700;
      font-size: 27px;
      letter-spacing: 5.5px;
      fill: #f1f5f9;
    }}
    .boss-sub {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
      font-size: 11px;
      letter-spacing: 2.4px;
      fill: #94a3b8;
    }}
    .phase-cal {{
      animation: calFade {duration:.1f}s ease-in-out infinite;
    }}
    .phase-boss {{
      opacity: 0;
      animation: bossFade {duration:.1f}s ease-in-out infinite;
    }}
    .phase-eyes {{
      opacity: 0;
      transform-box: fill-box;
      transform-origin: center;
      animation: eyesAwaken {duration:.1f}s ease-in-out infinite;
    }}
    .phase-rift {{
      opacity: 0;
      transform-box: fill-box;
      transform-origin: center;
      animation: riftExpand {duration:.1f}s ease-in-out infinite;
    }}
    .tendril-l {{
      transform-box: fill-box;
      transform-origin: right bottom;
      animation: writheL 3.2s ease-in-out infinite;
    }}
    .tendril-r {{
      transform-box: fill-box;
      transform-origin: left bottom;
      animation: writheR 3.6s ease-in-out infinite;
    }}
    .knight-actor {{
      animation: knightBattle {duration:.1f}s ease-in-out infinite;
    }}
    .knight-nail {{
      transform-box: fill-box;
      transform-origin: 20% 70%;
      animation: nailSwing {duration:.1f}s ease-in-out infinite;
    }}
    .soul-wave {{
      opacity: 0;
      animation: soulProjectile {duration:.1f}s ease-out infinite;
    }}
    .impact-flash {{
      opacity: 0;
      transform-box: fill-box;
      transform-origin: center;
      animation: impactBurst {duration:.1f}s ease-out infinite;
    }}
    .lantern-glow {{
      animation: lanternPulse 3.2s ease-in-out infinite;
    }}

    @keyframes calFade {{
      0%, 19% {{ opacity: 1; }}
      24%, 85% {{ opacity: 0; }}
      90%, 100% {{ opacity: 1; }}
    }}
    @keyframes bossFade {{
      0%, 34% {{ opacity: 0; transform: translateY(8px); }}
      40%, 69% {{ opacity: 1; transform: translateY(0px); }}
      74%, 100% {{ opacity: 0; transform: translateY(-6px); }}
    }}
    @keyframes eyesAwaken {{
      0%, 35% {{ opacity: 0; transform: scaleY(0.08); }}
      39% {{ opacity: 1; transform: scaleY(1.18); }}
      43%, 54% {{ opacity: 1; transform: translateY(-3px) scaleY(1); }}
      56% {{ opacity: 0.95; transform: translateY(-3px) scaleY(0.12); }}
      58%, 70% {{ opacity: 1; transform: translateY(0px) scaleY(1); }}
      74%, 100% {{ opacity: 0; transform: scaleY(0.1); }}
    }}
    @keyframes riftExpand {{
      0%, 20% {{ opacity: 0; transform: scale(0.45); }}
      35%, 68% {{ opacity: 1; transform: scale(1.06); }}
      76%, 100% {{ opacity: 0; transform: scale(0.45); }}
    }}
    @keyframes writheL {{
      0%, 100% {{ transform: rotate(-4deg) skewX(-2deg); }}
      50% {{ transform: rotate(5deg) skewX(3deg); }}
    }}
    @keyframes writheR {{
      0%, 100% {{ transform: rotate(4deg) skewX(2deg); }}
      50% {{ transform: rotate(-5deg) skewX(-3deg); }}
    }}
    @keyframes knightBattle {{
      0%, 24% {{ transform: translate(0px, 0px); }}
      36%, 56% {{ transform: translate(24px, -2px); }}
      61% {{ transform: translate(62px, -8px); }}
      65% {{ transform: translate(44px, 0px); }}
      78%, 100% {{ transform: translate(0px, 0px); }}
    }}
    @keyframes nailSwing {{
      0%, 35% {{ transform: rotate(0deg); }}
      40%, 57% {{ transform: rotate(-18deg); }}
      61% {{ transform: rotate(52deg); }}
      67% {{ transform: rotate(12deg); }}
      78%, 100% {{ transform: rotate(0deg); }}
    }}
    @keyframes soulProjectile {{
      0%, 59% {{ opacity: 0; transform: translate(0px, 0px) scale(0.5); }}
      61% {{ opacity: 1; transform: translate(35px, -18px) scale(1); }}
      68% {{ opacity: 1; transform: translate(325px, -68px) scale(1.25); }}
      72%, 100% {{ opacity: 0; transform: translate(375px, -78px) scale(1.5); }}
    }}
    @keyframes impactBurst {{
      0%, 67% {{ opacity: 0; transform: scale(0.2); }}
      70% {{ opacity: 0.95; transform: scale(1.15); }}
      75% {{ opacity: 0.45; transform: scale(1.75); }}
      80%, 100% {{ opacity: 0; transform: scale(2.1); }}
    }}
    @keyframes lanternPulse {{
      0%, 100% {{ opacity: 0.55; }}
      50% {{ opacity: 0.95; }}
    }}

    {all_css}
  </style>

  <!-- Outer Hallownest Slate Frame -->
  <rect x="2" y="2" width="{width - 4}" height="{height - 4}" rx="14" fill="url(#slabBg)" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="9" y="9" width="{width - 18}" height="{height - 18}" rx="10" fill="none" stroke="#334155" stroke-width="0.7" stroke-opacity="0.6"/>

  <!-- Subtle Abyssal Background Columns & Arch -->
  <g stroke="#1e293b" stroke-opacity="0.42" fill="none" stroke-width="1">
    <path d="M 48 360 L 48 56 C 48 44, 58 38, 70 38"/>
    <path d="M 852 360 L 852 56 C 852 44, 842 38, 830 38"/>
    <line x1="28" y1="48" x2="872" y2="48" stroke-opacity="0.35"/>
  </g>

  <!-- Top HUD Header -->
  <text x="34" y="33" class="hud-left">THE ABYSSAL LOG // CONTRIBUTION ARCHIVE</text>
  <text x="866" y="33" text-anchor="end" class="hud-right">{commits_fmt} COMMITS · 53 WEEKS</text>

  <!-- Abyssal Rift Behind Shade Lord -->
  <g transform="translate(572, 196)">
    <ellipse cx="0" cy="0" rx="235" ry="155" fill="url(#abyssRift)" class="phase-rift"/>
  </g>

  <!-- Writhing Void Tendrils Behind Shade Lord (appear once morphed) -->
  <g class="phase-boss">
    <g class="tendril-l" fill="none" stroke-linecap="round">
      <path d="M 465 268 C 415 246, 398 192, 365 162" stroke="#0c1222" stroke-width="11"/>
      <path d="M 465 268 C 415 246, 398 192, 365 162" stroke="#38bdf8" stroke-opacity="0.32" stroke-width="1.4"/>
      <path d="M 480 296 C 425 292, 390 258, 344 252" stroke="#0c1222" stroke-width="9"/>
      <path d="M 480 296 C 425 292, 390 258, 344 252" stroke="#6366f1" stroke-opacity="0.35" stroke-width="1.2"/>
      <path d="M 500 318 C 456 334, 412 318, 378 338" stroke="#0c1222" stroke-width="7"/>
    </g>
    <g class="tendril-r" fill="none" stroke-linecap="round">
      <path d="M 678 268 C 728 244, 748 190, 782 158" stroke="#0c1222" stroke-width="11"/>
      <path d="M 678 268 C 728 244, 748 190, 782 158" stroke="#38bdf8" stroke-opacity="0.32" stroke-width="1.4"/>
      <path d="M 664 298 C 720 292, 756 262, 804 250" stroke="#0c1222" stroke-width="9"/>
      <path d="M 664 298 C 720 292, 756 262, 804 250" stroke="#6366f1" stroke-opacity="0.35" stroke-width="1.2"/>
      <path d="M 644 318 C 688 335, 732 318, 768 336" stroke="#0c1222" stroke-width="7"/>
    </g>
  </g>

  <!-- Calendar Month Labels & Legend (visible in Act I & Act IV) -->
  <g class="phase-cal">
    {all_months}
    <text x="{grid_ox - 24:.1f}" y="{grid_oy + 23:.1f}" class="cal-label">Mon</text>
    <text x="{grid_ox - 24:.1f}" y="{grid_oy + 52:.1f}" class="cal-label">Wed</text>
    <text x="{grid_ox - 24:.1f}" y="{grid_oy + 81:.1f}" class="cal-label">Fri</text>

    <!-- Bottom-right Legend -->
    <g transform="translate(692, 286)">
      <text x="0" y="9" class="cal-label">Less</text>
      <rect x="32" y="0" width="10" height="10" rx="2" fill="#131926" stroke="#1e293b" stroke-width="0.6"/>
      <rect x="46" y="0" width="10" height="10" rx="2" fill="#1b3b5a"/>
      <rect x="60" y="0" width="10" height="10" rx="2" fill="#256d96"/>
      <rect x="74" y="0" width="10" height="10" rx="2" fill="#52c4ff"/>
      <rect x="88" y="0" width="10" height="10" rx="2" fill="#eef6ff"/>
      <text x="106" y="9" class="cal-label">More</text>
    </g>
    <text x="450" y="314" text-anchor="middle" class="cal-label" opacity="0.72">real-time activity chart · watch the abyss awaken</text>
  </g>

  <!-- THE 365 REAL CONTRIBUTION CELLS (morphing live into the Shade Lord!) -->
  <g id="contribution-cells">
    {all_rects}
  </g>

  <!-- Blazing Shade Lord Vector Eyes Overlay (locks onto the eye clusters when awakened) -->
  <g transform="translate(576, 196)">
    <g class="phase-eyes" filter="url(#eyeGlow)" fill="#ffffff">
      <!-- Upper fierce slanted Shade Lord eyes (rows 9-10) -->
      <path d="M -52 -24 Q -33 -30 -16 -12 Q -35 -6 -52 -24 Z"/>
      <path d="M 52 -24 Q 33 -30 16 -12 Q 35 -6 52 -24 Z"/>
      <!-- Middle wide glaring Void eyes (row 12) -->
      <path d="M -46 5 Q -30 0 -16 13 Q -32 18 -46 5 Z"/>
      <path d="M 46 5 Q 30 0 16 13 Q 32 18 46 5 Z"/>
      <!-- Lower narrow Abyssal eyes (row 14) -->
      <path d="M -36 27 Q -24 24 -13 33 Q -25 36 -36 27 Z"/>
      <path d="M 36 27 Q 24 24 13 33 Q 25 36 36 27 Z"/>
    </g>
  </g>

  <!-- Hallownest Boss Title Card (left side, fades in when Shade Lord awakens) -->
  <g transform="translate(186, 152)">
    <g class="phase-boss">
      <rect x="-130" y="-34.6" width="260" height="1.2" fill="url(#bossLine)"/>
      <text x="0" y="-14" text-anchor="middle" class="boss-eyebrow">ABYSSAL ENTITY</text>
      <text x="2" y="18" text-anchor="middle" class="boss-title" filter="url(#softHalo)">SHADE LORD</text>
      <text x="0" y="40" text-anchor="middle" class="boss-sub">OF {commits_fmt} COMMITS</text>
      <rect x="-138" y="53.3" width="276" height="1.4" fill="url(#bossLine)"/>
      <polygon points="0,49 5,54 0,59 -5,54" fill="#eef6ff" filter="url(#softHalo)"/>
    </g>
  </g>

  <!-- Hallownest Stone Floor Ledge & Glowing Bench Lantern -->
  <path d="M 22 362 Q 150 348 295 358 Q 520 368 878 356 L 878 386 L 22 386 Z" fill="url(#groundGrad)" stroke="#1e293b" stroke-width="1"/>
  <!-- Small Hallownest Soul Lantern on far left -->
  <g transform="translate(64, 316)">
    <path d="M 0 42 L 0 12 C 0 4, 14 4, 14 12" fill="none" stroke="#475569" stroke-width="1.8" stroke-linecap="round"/>
    <ellipse cx="14" cy="19" rx="11" ry="11" fill="#5cc8ff" opacity="0.18" class="lantern-glow"/>
    <path d="M 10 15 L 18 15 L 16.5 23 L 11.5 23 Z" fill="#e0f2fe" stroke="#64748b" stroke-width="0.9" class="lantern-glow"/>
  </g>

  <!-- THE KNIGHT (stands at bottom-left, dashes & unleashes Pure Nail + Shade Soul!) -->
  <g transform="translate(124, 304)">
    <g class="knight-actor">
      <!-- Pure Nail held ready -->
      <g class="knight-nail">
        <path d="M 16 28 L 54 14 L 58 15 L 18 33 Z" fill="#e2e8f0" stroke="#94a3b8" stroke-width="0.7" filter="url(#softHalo)"/>
        <line x1="12" y1="26" x2="21" y2="35" stroke="#cbd5e1" stroke-width="2" stroke-linecap="round"/>
      </g>
      <!-- Tattered Slate Cloak -->
      <path d="M -2 24 C -10 34, -14 45, -15 52 L -5 48 L 1 54 L 8 48 L 15 53 L 18 44 C 17 34, 14 27, 10 24 Z" fill="#2c3750" stroke="#475569" stroke-width="0.9"/>
      <!-- Tiny Void legs -->
      <path d="M 0 48 L -1 55 M 8 48 L 9 55" stroke="#090c14" stroke-width="2.6" stroke-linecap="round"/>
      <!-- Iconic Pale Twin-Horned Mask facing slightly right -->
      <path d="
        M 4 2
        C -1 2, -5 -3, -7 -10
        C -8 -15, -6 -20, -2 -22
        C -4 -17, -2 -12, 1 -10
        C -1 -14, -10 -15, -12 -6
        C -14 4, -12 16, -5 22
        C 1 27, 13 26, 17 20
        C 21 13, 21 0, 17 -8
        C 14 -15, 7 -14, 7 -9
        C 10 -12, 12 -17, 10 -22
        C 14 -20, 15 -14, 13 -8
        C 11 -2, 8 2, 4 2 Z"
        fill="url(#knightShell)" stroke="#0f172a" stroke-width="1"/>
      <!-- Dark Hollow Eyes looking right toward the Shade Lord -->
      <ellipse cx="4.5" cy="11.5" rx="2.7" ry="4.1" fill="#05070d"/>
      <ellipse cx="13.2" cy="11.5" rx="2.3" ry="3.8" fill="#05070d"/>
    </g>
  </g>

  <!-- Shade Soul / Pure Nail Slash Wave (flies from Knight into the Shade Lord at 60%-70%) -->
  <g transform="translate(185, 300)">
    <g class="soul-wave" filter="url(#slashGlow)">
      <path d="M -38 0 C -12 -22, 20 -24, 46 0 C 20 24, -12 22, -38 0 Z" fill="url(#slashGrad)"/>
      <path d="M 8 -14 C 24 -12, 36 -5, 48 0 C 36 5, 24 12, 8 14 C 20 5, 20 -5, 8 -14 Z" fill="#ffffff"/>
      <circle cx="24" cy="-3" r="2.2" fill="#0b1120"/>
      <circle cx="24" cy="3" r="2.2" fill="#0b1120"/>
    </g>
  </g>

  <!-- Soul Shatter Shockwave (triggers when Nail Wave hits Shade Lord -> scatters cells back to chart!) -->
  <g transform="translate(572, 196)">
    <g class="impact-flash">
      <circle cx="0" cy="0" r="95" fill="url(#soulBurstGrad)"/>
      <circle cx="0" cy="0" r="115" fill="none" stroke="#e0f2fe" stroke-width="2.2" stroke-opacity="0.75"/>
      <circle cx="0" cy="0" r="72" fill="none" stroke="#7dd3fc" stroke-width="1.4" stroke-dasharray="6 8"/>
    </g>
  </g>

  <!-- Subtle Corner Filigree -->
  <g stroke="#64748b" stroke-opacity="0.5" fill="none" stroke-width="1.1">
    <path d="M 20 38 L 20 20 L 38 20"/>
    <path d="M 880 38 L 880 20 L 862 20"/>
    <path d="M 20 362 L 20 380 L 38 380"/>
    <path d="M 880 362 L 880 380 L 862 380"/>
  </g>
</svg>
"""
    return svg


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Hollow Knight animated contribution SVG.")
    parser.add_argument("--login", default="Cyberistic", help="GitHub username")
    parser.add_argument("--input-json", type=Path, default=None, help="Optional cached GraphQL JSON file")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("assets/hollow-activity.svg"),
        help="Output SVG file path",
    )
    args = parser.parse_args()

    if args.input_json is not None:
        payload = json.loads(args.input_json.read_text(encoding="utf-8"))
    else:
        payload = fetch_contributions(args.login)

    total, cells = extract_calendar(payload)
    svg = generate_svg(total, cells)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(svg, encoding="utf-8")
    print(f"Generated {args.output} ({len(svg):,} bytes, {len(cells)} cells, {total:,} contributions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
