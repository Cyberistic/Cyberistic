#!/usr/bin/env python3
"""
Generate Cyberistic's animated Hollow Knight / Silksong / Zote / Batman contribution graph SVG.

Reads a GitHub GraphQL contributionCalendar JSON payload (or fetches live via `gh api graphql`)
and builds a 100% pure-SVG + CSS-animated Greenpath / Pharloom diorama where every real
contribution cell detaches from the 53x7 GitHub calendar, swarms into the towering Shade Lord,
faces off against Batman (Batarang), Hornet from Silksong (Needle & Silk Slash), and Zote the
Mighty (Life Ender), and shatters back into the activity chart.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

# 28x23 Shade Lord silhouette mosaic (340 solid pixels + 25 orbiting spores = 365 days!)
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
]

# Lush Lifeblood / City of Tears blue contribution palette
LEVEL_TO_COLOR = {
    "NONE": "#0e1624",
    "FIRST_QUARTILE": "#133559",
    "SECOND_QUARTILE": "#1d6396",
    "THIRD_QUARTILE": "#38bdf8",
    "FOURTH_QUARTILE": "#eef8ff",
}

LEVEL_RANK = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

# Target fill color once morphed into the Void Beast
TARGET_COLOR = {
    "E": "#7dd3fc",      # Luminous Lifeblood backlight behind razor-sharp white eyes
    "H": "#14203b",      # Deep Abyssal sapphire-obsidian horns
    "C": "#101b33",      # Outstretched shadow claws
    "B": "#0c1428",      # Void carapace
    "S": "#5cc8ff",      # Orbiting Lifeblood spores
}

TARGET_STROKE = {
    "E": "#f0f9ff",
    "H": "#4f7cff",
    "C": "#38bdf8",
    "B": "#243b63",
    "S": "#bae6fd",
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
    grid_h = len(SHADE_LORD_GRID)
    grid_w = len(SHADE_LORD_GRID[0])
    step = 11.0
    origin_x = 602.0 - (grid_w * step) / 2.0
    origin_y = 198.0 - (grid_h * step) / 2.0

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

    extra_idx = 0
    while cursor < len(ranked):
        cell = ranked[cursor]
        cursor += 1
        angle = extra_idx * 2.39996
        radius = 152.0 + (extra_idx % 4) * 14.0
        tx = 602.0 + math.cos(angle) * radius * 1.1
        ty = 198.0 + math.sin(angle) * radius * 0.82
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
    height = 410
    duration = 16.0

    # Calendar layout centered nicely above the mossy grotto floor
    num_cols = max((c["col"] for c in cells), default=52) + 1
    cell_size = 11.0
    step_x = 14.3
    step_y = 14.3
    cal_w = (num_cols - 1) * step_x + cell_size
    grid_ox = (width - cal_w) / 2.0 + 16.0  # slight shift right to clear Batman's ruin pillar
    grid_oy = 116.0

    targets = build_shade_targets()
    assigned = assign_cells_to_targets(cells, targets, grid_ox, grid_oy, step_x, step_y)

    z_order = {"S": 0, "B": 1, "C": 2, "H": 3, "E": 4}
    assigned.sort(key=lambda item: (z_order[item["part"]], item["col"], item["row"]))

    # Minimal month labels only (fade out when Shade Lord awakens)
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
            if lx - last_label_x >= 26.0 and lx <= width - 55.0:
                month_labels_svg.append(
                    f'<text x="{lx:.1f}" y="{grid_oy - 10:.1f}" class="cal-label">{month_names[ym[1] - 1]}</text>'
                )
                last_label_x = lx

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
        start_fill = LEVEL_TO_COLOR.get(item["level"], "#101b1a")
        end_fill = TARGET_COLOR[part]

        stagger = ((item["col"] * 7 + item["row"] * 13) % 29) / 29.0
        t_start = 20.5 + stagger * 4.5
        t_mid = t_start + 5.5
        t_arrive = 33.0 + stagger * 4.5
        t_hold_end = 71.5 + stagger * 2.0
        t_scatter = t_hold_end + 3.2
        t_return = 84.5 + stagger * 4.0

        angle = math.atan2(dy, dx) + (0.65 if idx % 2 == 0 else -0.65)
        dist = math.hypot(dx, dy)
        arc = min(56.0, dist * 0.22)
        mx = dx * 0.52 + math.cos(angle) * arc
        my = dy * 0.52 + math.sin(angle) * arc - 14.0

        bob_y = -4.0 if part in ("H", "E") else (-2.5 if part == "B" else -5.0)
        if part == "S":
            bob_x = 6.0 if idx % 2 == 0 else -6.0
            bob_y = -11.0 if idx % 3 == 0 else 8.0
        else:
            bob_x = 0.0

        vx = tx - 602.0
        vy = ty - 198.0
        vlen = math.hypot(vx, vy) or 1.0
        burst_mag = 22.0 + (idx % 5) * 9.0
        bx = dx + (vx / vlen) * burst_mag
        by = dy + (vy / vlen) * burst_mag

        if part == "S":
            s_end = 0.36 if item["level"] == "NONE" else 0.48
            op_end = 0.52 if item["level"] == "NONE" else 0.88
        elif part == "E":
            s_end = 0.60
            op_end = 0.52
        else:
            s_end = 0.96
            op_end = 0.98

        trem_x = 2.0 if idx % 2 == 0 else -2.0
        trem_y = -1.8 if idx % 3 == 0 else 1.8

        kf = (
            f"@keyframes m{idx}{{"
            f"0%,{t_start - 1.5:.1f}%{{transform:translate(0,0) scale(1);fill:{start_fill};opacity:1}}"
            f"{t_start:.1f}%{{transform:translate({trem_x:.1f}px,{trem_y:.1f}px) scale(1.06);fill:{start_fill};opacity:1}}"
            f"{t_mid:.1f}%{{transform:translate({mx:.1f}px,{my:.1f}px) scale(0.76);fill:#38bdf8;opacity:0.92}}"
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

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="Hollow Knight Silksong, Zote, and Batman vs Shade Lord contribution graph ({commits_fmt})">
  <defs>
    <linearGradient id="grottoBg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#050912"/>
      <stop offset="52%" stop-color="#091224"/>
      <stop offset="100%" stop-color="#050a16"/>
    </linearGradient>
    <radialGradient id="canopyMist" cx="35%" cy="18%" r="60%">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.16"/>
      <stop offset="55%" stop-color="#1d4ed8" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#050912" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="abyssRift" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.26"/>
      <stop offset="42%" stop-color="#4f46e5" stop-opacity="0.18"/>
      <stop offset="78%" stop-color="#0b1120" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#050912" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="silkBurstGrad" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.96"/>
      <stop offset="38%" stop-color="#7dd3fc" stop-opacity="0.62"/>
      <stop offset="72%" stop-color="#38bdf8" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#1d4ed8" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="silkSlashGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#0284c7" stop-opacity="0"/>
      <stop offset="42%" stop-color="#7dd3fc" stop-opacity="0.88"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="1"/>
    </linearGradient>
    <linearGradient id="needleUpper" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#cbd5e1"/>
      <stop offset="45%" stop-color="#f8fafc"/>
      <stop offset="100%" stop-color="#ffffff"/>
    </linearGradient>
    <linearGradient id="needleLower" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#475569"/>
      <stop offset="55%" stop-color="#7dd3fc"/>
      <stop offset="100%" stop-color="#e0f2fe"/>
    </linearGradient>
    <linearGradient id="bossLine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0"/>
      <stop offset="25%" stop-color="#94a3b8" stop-opacity="0.6"/>
      <stop offset="50%" stop-color="#f8fafc" stop-opacity="0.95"/>
      <stop offset="75%" stop-color="#94a3b8" stop-opacity="0.6"/>
      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="mossGround" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0f2947"/>
      <stop offset="45%" stop-color="#0a1b33"/>
      <stop offset="100%" stop-color="#050d1c"/>
    </linearGradient>
    <linearGradient id="pillarStone" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#0f1b2e"/>
      <stop offset="60%" stop-color="#182a45"/>
      <stop offset="100%" stop-color="#0b1424"/>
    </linearGradient>
    <linearGradient id="shellPale" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#cbd5e1"/>
    </linearGradient>
    <linearGradient id="hornetRed" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#e11d48"/>
      <stop offset="100%" stop-color="#7f1d1d"/>
    </linearGradient>
    <linearGradient id="batCape" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#1e293b"/>
      <stop offset="100%" stop-color="#070a10"/>
    </linearGradient>
    <filter id="eyeGlow" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="3.6" result="b"/>
      <feMerge>
        <feMergeNode in="b"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="slashGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="4" result="b"/>
      <feMerge>
        <feMergeNode in="b"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="softGlow" x="-35%" y="-35%" width="170%" height="170%">
      <feGaussianBlur stdDeviation="2.4" result="b"/>
      <feMerge>
        <feMergeNode in="b"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <style>
    .hud-count {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
      font-size: 10.5px;
      letter-spacing: 1.8px;
      fill: #7dd3fc;
      opacity: 0.58;
    }}
    .cal-label {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
      font-size: 9.5px;
      fill: #54749c;
    }}
    .boss-title {{
      font-family: 'Cinzel', 'Didot', 'Palatino Linotype', Georgia, serif;
      font-weight: 700;
      font-size: 26px;
      letter-spacing: 6px;
      fill: #f1f5f9;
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
      animation: eyesAwaken {duration:.1f}s ease-in-out infinite;
    }}
    .phase-rift {{
      opacity: 0;
      animation: riftExpand {duration:.1f}s ease-in-out infinite;
    }}
    .vine-sway-a {{
      transform-box: fill-box;
      transform-origin: top center;
      animation: swayA 5.2s ease-in-out infinite;
    }}
    .vine-sway-b {{
      transform-box: fill-box;
      transform-origin: top center;
      animation: swayB 6.4s ease-in-out infinite;
    }}
    .fern-sway {{
      transform-box: fill-box;
      transform-origin: bottom center;
      animation: swayA 4.6s ease-in-out infinite;
    }}
    .spore-a {{ animation: sporeUp 6.5s ease-in-out infinite; }}
    .spore-b {{ animation: sporeUp 8.0s ease-in-out infinite 2.1s; }}
    .spore-c {{ animation: sporeUp 7.2s ease-in-out infinite 3.8s; }}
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
    .bat-cape {{
      transform-box: fill-box;
      transform-origin: top center;
      animation: capeRipple 3.8s ease-in-out infinite;
    }}
    .batarang-throw {{
      opacity: 0;
      animation: batarangArc {duration:.1f}s linear infinite;
    }}
    .batarang-spin {{
      animation: spinFast 0.35s linear infinite;
    }}
    .hornet-actor {{
      animation: hornetStrike {duration:.1f}s ease-in-out infinite;
    }}
    .hornet-needle {{
      transform-box: fill-box;
      transform-origin: 20% 60%;
      animation: needleThrust {duration:.1f}s ease-in-out infinite;
    }}
    .silk-wave {{
      opacity: 0;
      animation: silkProjectile {duration:.1f}s ease-out infinite;
    }}
    .zote-actor {{
      animation: zoteHeroics {duration:.1f}s ease-in-out infinite;
    }}
    .impact-flash {{
      opacity: 0;
      animation: impactBurst {duration:.1f}s ease-out infinite;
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
    @keyframes swayA {{
      0%, 100% {{ transform: rotate(-2.5deg); }}
      50% {{ transform: rotate(2.8deg); }}
    }}
    @keyframes swayB {{
      0%, 100% {{ transform: rotate(2.2deg); }}
      50% {{ transform: rotate(-2.6deg); }}
    }}
    @keyframes sporeUp {{
      0% {{ transform: translate(0, 12px); opacity: 0; }}
      22% {{ opacity: 0.8; }}
      80% {{ opacity: 0.45; }}
      100% {{ transform: translate(10px, -62px); opacity: 0; }}
    }}
    @keyframes writheL {{
      0%, 100% {{ transform: rotate(-4deg) skewX(-2deg); }}
      50% {{ transform: rotate(5deg) skewX(3deg); }}
    }}
    @keyframes writheR {{
      0%, 100% {{ transform: rotate(4deg) skewX(2deg); }}
      50% {{ transform: rotate(-5deg) skewX(-3deg); }}
    }}
    @keyframes capeRipple {{
      0%, 100% {{ transform: skewX(-2deg) scaleX(1); }}
      50% {{ transform: skewX(3.5deg) scaleX(1.04); }}
    }}
    @keyframes spinFast {{
      from {{ transform: rotate(0deg); }}
      to {{ transform: rotate(360deg); }}
    }}
    @keyframes batarangArc {{
      0%, 58% {{ opacity: 0; transform: translate(0px, 0px) scale(0.85); }}
      60% {{ opacity: 1; transform: translate(55px, -74px) scale(1); }}
      65% {{ opacity: 1; transform: translate(275px, -138px) scale(1.1); }}
      69% {{ opacity: 1; transform: translate(490px, -46px) scale(1.04); }}
      72%, 100% {{ opacity: 0; transform: translate(535px, -30px) scale(0.6); }}
    }}
    @keyframes hornetStrike {{
      0%, 24% {{ transform: translate(0px, 0px); }}
      36%, 56% {{ transform: translate(22px, -3px); }}
      61% {{ transform: translate(78px, -18px); }}
      66% {{ transform: translate(46px, 0px); }}
      78%, 100% {{ transform: translate(0px, 0px); }}
    }}
    @keyframes needleThrust {{
      0%, 35% {{ transform: rotate(0deg); }}
      40%, 57% {{ transform: rotate(-16deg); }}
      61% {{ transform: rotate(34deg); }}
      67% {{ transform: rotate(8deg); }}
      78%, 100% {{ transform: rotate(0deg); }}
    }}
    @keyframes silkProjectile {{
      0%, 59% {{ opacity: 0; transform: translate(0px, 0px) scale(0.45); }}
      61% {{ opacity: 1; transform: translate(36px, -22px) scale(1); }}
      68% {{ opacity: 1; transform: translate(310px, -82px) scale(1.22); }}
      72%, 100% {{ opacity: 0; transform: translate(365px, -96px) scale(1.45); }}
    }}
    @keyframes zoteHeroics {{
      0%, 36% {{ transform: translate(0px, 0px) rotate(0deg); }}
      44% {{ transform: translate(4px, -6px) rotate(6deg); }}
      50% {{ transform: translate(4px, 0px) rotate(-4deg); }}
      59% {{ transform: translate(12px, -18px) rotate(-22deg); }}
      64% {{ transform: translate(-8px, -4px) rotate(14deg); }}
      69% {{ transform: translate(0px, 0px) rotate(0deg); }}
      100% {{ transform: translate(0px, 0px) rotate(0deg); }}
    }}
    @keyframes impactBurst {{
      0%, 67% {{ opacity: 0; transform: scale(0.2); }}
      70% {{ opacity: 0.96; transform: scale(1.15); }}
      75% {{ opacity: 0.45; transform: scale(1.75); }}
      80%, 100% {{ opacity: 0; transform: scale(2.1); }}
    }}

    {all_css}
  </style>

  <!-- Outer Lifeblood / City of Tears Blue Frame -->
  <rect x="2" y="2" width="{width - 4}" height="{height - 4}" rx="14" fill="url(#grottoBg)" stroke="#1b3252" stroke-width="1.5"/>
  <rect x="9" y="9" width="{width - 18}" height="{height - 18}" rx="10" fill="none" stroke="#22426b" stroke-width="0.75" stroke-opacity="0.65"/>

  <!-- Soft Lifeblood Canopy Mist -->
  <ellipse cx="320" cy="110" rx="420" ry="180" fill="url(#canopyMist)"/>

  <!-- Minimal Contribution Count Top-Right -->
  <text x="802" y="28" text-anchor="end" class="hud-count">{commits_fmt}</text>

  <!-- LUSH OVERHEAD HANGING VINES & BIOLUMINESCENT LIFEBLOOD BLUE FLORA -->
  <g class="vine-sway-a" fill="none" stroke-linecap="round">
    <path d="M 38 10 C 44 46, 26 78, 36 126" stroke="#113c63" stroke-width="2.6"/>
    <path d="M 78 10 C 86 40, 74 68, 84 96" stroke="#185485" stroke-width="1.9"/>
    <path d="M 142 10 C 136 38, 150 56, 144 82" stroke="#134875" stroke-width="1.6"/>
    <path d="M 218 10 C 224 28, 214 44, 222 64" stroke="#124069" stroke-width="1.4"/>
    <ellipse cx="35" cy="48" rx="7.5" ry="3" transform="rotate(-30 35 48)" fill="#1b679e"/>
    <ellipse cx="42" cy="76" rx="7" ry="2.8" transform="rotate(24 42 76)" fill="#2480bd"/>
    <ellipse cx="31" cy="102" rx="6.5" ry="2.6" transform="rotate(-26 31 102)" fill="#16588a"/>
    <ellipse cx="82" cy="52" rx="6.5" ry="2.5" transform="rotate(28 82 52)" fill="#2480bd"/>
    <ellipse cx="78" cy="74" rx="5.5" ry="2.2" transform="rotate(-24 78 74)" fill="#1b679e"/>
    <ellipse cx="144" cy="46" rx="6" ry="2.3" transform="rotate(-24 144 46)" fill="#1b679e"/>
    <ellipse cx="220" cy="36" rx="5" ry="2" transform="rotate(24 220 36)" fill="#1f74ad"/>
    <!-- Hanging Lifeblood & glowing crystal buds -->
    <path d="M 32 124 Q 36 135 40 124 Q 36 128 32 124 Z" fill="#38bdf8" filter="url(#softGlow)"/>
    <circle cx="84" cy="98" r="2.7" fill="#7dd3fc" filter="url(#softGlow)"/>
    <circle cx="144" cy="84" r="2.3" fill="#bae6fd" filter="url(#softGlow)"/>
    <circle cx="222" cy="66" r="2.0" fill="#7dd3fc" filter="url(#softGlow)"/>
  </g>
  <g class="vine-sway-b" fill="none" stroke-linecap="round">
    <path d="M 310 10 C 316 32, 306 50, 314 70" stroke="#124069" stroke-width="1.6"/>
    <path d="M 435 10 C 429 26, 440 40, 434 56" stroke="#124069" stroke-width="1.4"/>
    <path d="M 555 10 C 549 28, 561 42, 555 60" stroke="#124069" stroke-width="1.4"/>
    <path d="M 702 10 C 708 36, 696 58, 706 88" stroke="#185485" stroke-width="1.8"/>
    <path d="M 832 10 C 824 44, 844 76, 834 124" stroke="#113c63" stroke-width="2.5"/>
    <path d="M 868 10 C 864 50, 878 86, 868 146" stroke="#154d7d" stroke-width="2.3"/>
    <ellipse cx="312" cy="42" rx="5.5" ry="2.2" transform="rotate(26 312 42)" fill="#1f74ad"/>
    <ellipse cx="436" cy="34" rx="5" ry="2" transform="rotate(-24 436 34)" fill="#1a6396"/>
    <ellipse cx="702" cy="48" rx="6" ry="2.4" transform="rotate(-26 702 48)" fill="#1f74ad"/>
    <ellipse cx="836" cy="56" rx="7" ry="2.8" transform="rotate(28 836 56)" fill="#2480bd"/>
    <ellipse cx="830" cy="92" rx="6.5" ry="2.5" transform="rotate(-24 830 92)" fill="#185f91"/>
    <ellipse cx="872" cy="76" rx="7" ry="2.8" transform="rotate(-28 872 76)" fill="#2480bd"/>
    <ellipse cx="866" cy="112" rx="6.5" ry="2.5" transform="rotate(24 866 112)" fill="#1b679e"/>
    <path d="M 864 144 Q 868 155 872 144 Q 868 148 864 144 Z" fill="#38bdf8" filter="url(#softGlow)"/>
    <circle cx="706" cy="90" r="2.4" fill="#7dd3fc" filter="url(#softGlow)"/>
    <circle cx="314" cy="72" r="2.0" fill="#7dd3fc" filter="url(#softGlow)"/>
  </g>

  <!-- Abyssal Rift Behind Void Beast -->
  <g transform="translate(602, 198)">
    <ellipse cx="0" cy="0" rx="235" ry="155" fill="url(#abyssRift)" class="phase-rift"/>
  </g>

  <!-- Writhing Void Tendrils -->
  <g class="phase-boss">
    <g class="tendril-l" fill="none" stroke-linecap="round">
      <path d="M 495 270 C 445 248, 428 194, 395 164" stroke="#0b1124" stroke-width="11"/>
      <path d="M 495 270 C 445 248, 428 194, 395 164" stroke="#38bdf8" stroke-opacity="0.38" stroke-width="1.4"/>
      <path d="M 510 298 C 455 294, 420 260, 374 254" stroke="#0b1124" stroke-width="9"/>
      <path d="M 510 298 C 455 294, 420 260, 374 254" stroke="#6366f1" stroke-opacity="0.38" stroke-width="1.2"/>
    </g>
    <g class="tendril-r" fill="none" stroke-linecap="round">
      <path d="M 708 270 C 758 246, 778 192, 812 160" stroke="#0b1124" stroke-width="11"/>
      <path d="M 708 270 C 758 246, 778 192, 812 160" stroke="#38bdf8" stroke-opacity="0.38" stroke-width="1.4"/>
      <path d="M 694 300 C 750 294, 786 264, 834 252" stroke="#0b1124" stroke-width="9"/>
      <path d="M 694 300 C 750 294, 786 264, 834 252" stroke="#6366f1" stroke-opacity="0.38" stroke-width="1.2"/>
    </g>
  </g>

  <!-- Minimal Calendar Month Labels (fade out when awakened) -->
  <g class="phase-cal">
    {all_months}
  </g>

  <!-- THE 365 REAL CONTRIBUTION CELLS -->
  <g id="contribution-cells">
    {all_rects}
  </g>

  <!-- Blazing Shade Lord Vector Eyes Overlay -->
  <g transform="translate(602, 198)">
    <g class="phase-eyes" filter="url(#eyeGlow)" fill="#ffffff">
      <path d="M -52 -24 Q -33 -30 -16 -12 Q -35 -6 -52 -24 Z"/>
      <path d="M 52 -24 Q 33 -30 16 -12 Q 35 -6 52 -24 Z"/>
      <path d="M -46 5 Q -30 0 -16 13 Q -32 18 -46 5 Z"/>
      <path d="M 46 5 Q 30 0 16 13 Q 32 18 46 5 Z"/>
      <path d="M -36 27 Q -24 24 -13 33 Q -25 36 -36 27 Z"/>
      <path d="M 36 27 Q 24 24 13 33 Q 25 36 36 27 Z"/>
    </g>
  </g>

  <!-- Minimal Boss Mark removed — pure visual storytelling -->

  <!-- Ruin Pillar on Left (for Batman!) with Lifeblood Blue Ivy -->
  <g>
    <path d="M 30 370 L 34 258 L 88 258 L 94 370 Z" fill="url(#pillarStone)" stroke="#213c5e" stroke-width="1"/>
    <rect x="26" y="250" width="68" height="11" rx="2" fill="#162842" stroke="#284c78" stroke-width="1"/>
    <!-- Creeping Lifeblood-blue moss & ivy over Batman's pillar -->
    <path d="M 28 254 C 38 264, 52 256, 62 266 C 72 258, 82 266, 92 256 L 92 250 L 28 250 Z" fill="#154975"/>
    <path d="M 42 260 C 46 286, 38 308, 46 336" fill="none" stroke="#1d659c" stroke-width="1.8"/>
    <ellipse cx="44" cy="284" rx="5.5" ry="2.2" transform="rotate(-25 44 284)" fill="#2a86c4"/>
    <ellipse cx="42" cy="312" rx="5" ry="2" transform="rotate(26 42 312)" fill="#2274b0"/>
    <!-- Glowing Lifeblood mushrooms at base of pillar -->
    <path d="M 88 356 Q 94 344 100 356 Z" fill="#38bdf8" opacity="0.8" filter="url(#softGlow)"/>
    <line x1="94" y1="356" x2="94" y2="365" stroke="#bae6fd" stroke-width="1.6"/>
  </g>

  <!-- LUSH TWILIGHT BLUE GROTTO FLOOR & BACKGROUND FERNS -->
  <path d="M 16 364 Q 140 348 290 360 Q 520 374 884 356 L 884 398 L 16 398 Z" fill="url(#mossGround)" stroke="#1a426e" stroke-width="1.2"/>
  <path d="M 18 366 Q 140 350 290 362 Q 520 376 882 358" fill="none" stroke="#38bdf8" stroke-opacity="0.4" stroke-width="2"/>

  <!-- Lush Overgrown Lifeblood-Blue Bushes Along Floor -->
  <g fill="#0c2542" stroke="#1c568a" stroke-opacity="0.58" stroke-width="1">
    <path d="M 248 364 C 254 342, 274 336, 286 346 C 296 334, 318 338, 326 364 Z"/>
    <path d="M 520 370 C 528 352, 546 348, 558 356 C 568 346, 588 350, 594 370 Z"/>
    <path d="M 730 364 C 738 338, 764 330, 782 342 C 796 326, 830 330, 846 350 C 858 340, 876 344, 882 362 L 730 364 Z"/>
  </g>

  <!-- Swaying Twilight-Blue Ferns, Reeds & Glowing Lifeblood Buds -->
  <g class="fern-sway" stroke-linecap="round">
    <!-- Left-mid fern cluster -->
    <path d="M 110 366 C 102 342, 92 328, 80 322" fill="none" stroke="#1b6599" stroke-width="2"/>
    <path d="M 114 366 C 118 340, 128 326, 138 322" fill="none" stroke="#227cb8" stroke-width="1.8"/>
    <!-- Center-left lush fern & glowing Lifeblood flower -->
    <path d="M 278 364 C 266 340, 256 326, 240 320" fill="none" stroke="#195c8c" stroke-width="2.2"/>
    <path d="M 282 364 C 284 336, 294 322, 308 314" fill="none" stroke="#2689c9" stroke-width="2"/>
    <path d="M 286 364 C 298 346, 312 338, 326 336" fill="none" stroke="#185482" stroke-width="1.7"/>
    <ellipse cx="262" cy="336" rx="6" ry="2.2" transform="rotate(-35 262 336)" fill="#2c9bd9"/>
    <ellipse cx="292" cy="332" rx="6" ry="2.2" transform="rotate(32 292 332)" fill="#2c9bd9"/>
    <path d="M 304 313 Q 310 304 316 313 Q 310 318 304 313 Z" fill="#38bdf8" filter="url(#softGlow)"/>
    <!-- Mid-right tuft, fern & glowing buds -->
    <path d="M 418 370 C 412 348, 404 338, 396 334" fill="none" stroke="#185887" stroke-width="1.7"/>
    <path d="M 424 370 C 428 346, 436 334, 446 328" fill="none" stroke="#227cb8" stroke-width="1.8"/>
    <circle cx="446" cy="327" r="2.2" fill="#7dd3fc" filter="url(#softGlow)"/>
    <path d="M 556 370 C 546 348, 536 338, 524 332" fill="none" stroke="#185887" stroke-width="1.8"/>
    <path d="M 562 370 C 566 346, 578 334, 592 328" fill="none" stroke="#227cb8" stroke-width="1.8"/>
    <circle cx="592" cy="328" r="2.2" fill="#7dd3fc" filter="url(#softGlow)"/>
    <path d="M 664 366 C 658 344, 648 334, 638 328" fill="none" stroke="#185887" stroke-width="1.7"/>
    <path d="M 670 366 C 676 342, 688 332, 698 326" fill="none" stroke="#2689c9" stroke-width="1.8"/>
    <path d="M 694 326 Q 699 318 704 326 Q 699 330 694 326 Z" fill="#60a5fa" filter="url(#softGlow)"/>
    <!-- Right lush fern thicket & Lifeblood blooms -->
    <path d="M 785 364 C 774 336, 760 320, 744 314" fill="none" stroke="#195c8c" stroke-width="2.3"/>
    <path d="M 792 364 C 796 332, 810 314, 828 306" fill="none" stroke="#2689c9" stroke-width="2.2"/>
    <path d="M 800 364 C 818 342, 836 332, 856 328" fill="none" stroke="#185482" stroke-width="2"/>
    <ellipse cx="766" cy="330" rx="7" ry="2.5" transform="rotate(-32 766 330)" fill="#2c9bd9"/>
    <ellipse cx="808" cy="324" rx="7" ry="2.5" transform="rotate(30 808 324)" fill="#2c9bd9"/>
    <ellipse cx="834" cy="340" rx="6" ry="2.3" transform="rotate(20 834 340)" fill="#227cb8"/>
    <path d="M 824 305 Q 830 296 836 305 Q 830 310 824 305 Z" fill="#38bdf8" filter="url(#softGlow)"/>
    <path d="M 740 314 Q 745 306 750 314 Q 745 318 740 314 Z" fill="#7dd3fc" filter="url(#softGlow)"/>
  </g>

  <!-- Drifting Luminous Lifeblood Spores -->
  <g filter="url(#softGlow)">
    <circle cx="165" cy="336" r="1.8" fill="#7dd3fc" class="spore-a"/>
    <circle cx="295" cy="328" r="1.6" fill="#bae6fd" class="spore-b"/>
    <circle cx="430" cy="340" r="1.7" fill="#38bdf8" class="spore-c"/>
    <circle cx="770" cy="324" r="1.9" fill="#7dd3fc" class="spore-a"/>
    <circle cx="840" cy="316" r="1.5" fill="#bae6fd" class="spore-b"/>
  </g>

  <!-- 1. BATMAN (Arkham / Animated Series silhouette perched on mossy pillar, billowing scalloped cape + throwing Batarang!) -->
  <g transform="translate(60, 206)">
    <!-- Wide dramatic billowing scalloped Bat-cape behind him -->
    <path class="bat-cape" d="
      M -10 10
      C -28 14, -44 28, -50 48
      Q -36 39 -26 49
      Q -16 40 -4 50
      Q 6 41 16 49
      Q 24 41 32 47
      C 30 30, 22 16, 12 10 Z"
      fill="url(#batCape)" stroke="#64748b" stroke-opacity="0.55" stroke-width="0.9"/>
    <!-- Moonlight rim highlight along cape crest -->
    <path class="bat-cape" d="M -10 10 C -26 14, -41 26, -48 44" fill="none" stroke="#94a3b8" stroke-opacity="0.45" stroke-width="1"/>
    <!-- Broad armored torso & dark chest bat-symbol -->
    <path d="M -12 10 L 12 10 L 9 32 L -9 32 Z" fill="#1e293b" stroke="#334155" stroke-width="0.8"/>
    <!-- Draped front cape fold across left shoulder -->
    <path d="M -12 10 C -18 22, -19 36, -15 47 L -6 42 L -6 14 Z" fill="#090d16" stroke="#334155" stroke-opacity="0.6" stroke-width="0.7"/>
    <!-- Crisp Bat emblem on chest -->
    <path d="M -5.5 16.5 L -2.5 17.5 L 0 15.2 L 2.5 17.5 L 5.5 16.5 L 3.2 20 L 0 18.8 L -3.2 20 Z" fill="#05070c"/>
    <!-- Gold tactical utility belt with pouches -->
    <rect x="-9" y="29" width="18" height="3.2" rx="1" fill="#ca8a04" stroke="#713f12" stroke-width="0.5"/>
    <rect x="-2" y="28.6" width="4" height="4" rx="0.6" fill="#eab308"/>
    <!-- Right gauntlet raised slightly with triple bat-fins -->
    <path d="M 10 14 L 18 22 L 15 26 L 8 20 Z" fill="#0b0f19" stroke="#475569" stroke-width="0.7"/>
    <path d="M 15 18 L 19 17 M 16.5 20.5 L 20.5 19.5" stroke="#94a3b8" stroke-width="0.9" stroke-linecap="round"/>
    <!-- Crouched dark boots anchored to mossy stone ledge -->
    <path d="M -8 32 L -11 45 L -3 45 L -2 34 Z M 2 34 L 4 45 L 12 45 L 9 32 Z" fill="#090d16" stroke="#334155" stroke-opacity="0.5" stroke-width="0.7"/>
    <!-- Sculpted Batman Cowl with tall sharp swept ears -->
    <path d="
      M -7.5 10
      L -8 -6
      L -7.5 -22
      L -3 -11
      L 3 -11
      L 7.5 -22
      L 8 -6
      L 7.5 10
      C 4 12, -4 12, -7.5 10 Z"
      fill="#070a12" stroke="#64748b" stroke-opacity="0.65" stroke-width="0.85"/>
    <!-- Sculpted chin/jaw opening beneath cowl -->
    <path d="M -3.5 3.5 L 4.5 3.5 L 3.2 9.5 Q 0.5 11 -2.5 9.5 Z" fill="#cbd5e1" opacity="0.82"/>
    <line x1="-1.2" y1="7.2" x2="2.6" y2="7.2" stroke="#334155" stroke-width="0.9" stroke-linecap="round"/>
    <!-- Fierce angled glowing white Batman eyes -->
    <path d="M -3.8 -3.5 L 0.5 -2.0 L -3.2 -1.2 Z" fill="#ffffff" filter="url(#softGlow)"/>
    <path d="M 5.8 -3.5 L 1.8 -2.0 L 5.2 -1.2 Z" fill="#ffffff" filter="url(#softGlow)"/>
  </g>

  <!-- Spinning Batarang thrown by Batman (arcs high across sky into monster at 60%-70%) -->
  <g transform="translate(80, 218)">
    <g class="batarang-throw">
      <g class="batarang-spin" filter="url(#softGlow)">
        <path d="M -15 -4 Q -6 -8.5 0 -2 Q 6 -8.5 15 -4 Q 9.5 2.5 4 1.2 L 0 5.5 L -4 1.2 Q -9.5 2.5 -15 -4 Z" fill="#e2e8f0" stroke="#94a3b8" stroke-width="0.7"/>
      </g>
    </g>
  </g>

  <!-- 2. ZOTE / KNIGHT (clean unbroken twin curved horns, scowl & sculpted Pure Nail in foreground!) -->
  <g transform="translate(142, 314)">
    <g class="zote-actor">
      <!-- Zote's tattered dark grey cloak -->
      <path d="M -5 20 C -11 29, -13 38, -13 44 L -5 41 L 1 46 L 7 41 L 13 44 L 14 36 C 14 28, 11 22, 8 20 Z" fill="#1e2636" stroke="#475569" stroke-width="0.9"/>
      <!-- Iconic Hollow Knight Pure Nail / Needle held in foreground -->
      <g transform="translate(8, 29) rotate(-32)">
        <!-- Wrapped dark grip & sculpted teardrop pommel -->
        <path d="M -11 0 C -10 -3, -6 -3.2, -4 -1.6 L -4 1.6 C -6 3.2, -10 3, -11 0 Z" fill="#94a3b8" stroke="#334155" stroke-width="0.6"/>
        <rect x="-4.5" y="-1.9" width="7.5" height="3.8" rx="0.9" fill="#334155" stroke="#1e293b" stroke-width="0.6"/>
        <!-- Flared Hallownest Pure Nail cross-guard -->
        <path d="M 2.5 -5.4 L 5.8 -3.6 L 5.8 3.6 L 2.5 5.4 L 3.8 0 Z" fill="#e2e8f0" stroke="#64748b" stroke-width="0.65"/>
        <!-- Long tapered dual-bevel Pure Nail blade with ornate Hallownest fuller -->
        <polygon points="5.5,-3.8 46,0 5.5,0" fill="url(#needleUpper)"/>
        <polygon points="5.5,0 46,0 5.5,3.8" fill="url(#needleLower)"/>
        <path d="M 5.5 -3.8 L 46 0 L 5.5 3.8 Z" fill="none" stroke="#94a3b8" stroke-opacity="0.85" stroke-width="0.65"/>
        <!-- Ornate engraved spiral / fuller lines on Pure Nail -->
        <line x1="7" y1="0" x2="38" y2="0" stroke="#ffffff" stroke-opacity="0.92" stroke-width="0.75"/>
        <path d="M 9 -1.5 Q 13 -2.2 17 -1.1 M 9 1.5 Q 13 2.2 17 1.1" fill="none" stroke="#38bdf8" stroke-opacity="0.75" stroke-width="0.65"/>
        <circle cx="46" cy="0" r="1.4" fill="#ffffff" filter="url(#softGlow)"/>
      </g>
      <!-- Zote's clean unbroken Hollow Knight vessel mask with smooth curved forked horns -->
      <path d="
        M -12 3
        C -14 -4, -14 -13, -9 -18
        L -6 -16
        C -8 -12, -8 -6, -4 -3
        C -1 -2, 4 -2, 7 -3
        C 11 -6, 11 -12, 9 -16
        L 12 -18
        C 17 -13, 17 -4, 15 3
        C 16 14, 12 22, 2 23
        C -9 22, -13 14, -12 3 Z"
        fill="url(#shellPale)" stroke="#0f172a" stroke-width="1.05"/>
      <!-- Zote's signature scowling narrowed eyes & grumpy frown -->
      <path d="M -6.5 8 L 0.5 10.5 Q -2.5 14 -6.5 12 Z" fill="#05070c"/>
      <path d="M 10.5 8 L 3.5 10.5 Q 6.5 14 10.5 12 Z" fill="#05070c"/>
      <path d="M -0.2 17 Q 2 15.2 4.2 17" fill="none" stroke="#05070c" stroke-width="1.3" stroke-linecap="round"/>
    </g>
  </g>

  <!-- 3. HORNET — SILKSONG (clean crescent horns, crimson cloak & museum-grade Silksong Needle!) -->
  <g transform="translate(216, 292)">
    <g class="hornet-actor">
      <!-- Slender Void legs -->
      <path d="M -2 58 L -3 68 M 6 58 L 7 68" stroke="#070a10" stroke-width="2.2" stroke-linecap="round"/>
      <!-- Sweeping Crimson Silksong Cloak -->
      <path d="M -2 24 C -16 36, -24 52, -26 64 L -12 58 L -3 66 L 6 58 L 16 64 L 22 52 C 19 38, 14 28, 9 24 Z" fill="url(#hornetRed)" stroke="#fda4af" stroke-opacity="0.45" stroke-width="0.9"/>
      <!-- Hornet's Iconic Silksong Needle in foreground: elongated teardrop eye-pommel, sculpted tang, dual-bevel steel spire & flowing silk thread -->
      <g class="hornet-needle">
        <g transform="translate(8, 42) rotate(-20)">
          <!-- Flowing translucent blue-white silk thread looped through the Needle's eye -->
          <path d="M -20 0 C -32 8, -30 -16, -46 -10 C -56 -6, -52 10, -64 6" fill="none" stroke="#bae6fd" stroke-width="1.35" stroke-opacity="0.85" stroke-linecap="round"/>
          <!-- Iconic elongated oval/teardrop Needle eye pommel -->
          <path d="M -22 0 C -21 -6, -11 -6.8, -4 -2.4 L -4 2.4 C -11 6.8, -21 6, -22 0 Z" fill="#f1f5f9" stroke="#64748b" stroke-width="0.9"/>
          <ellipse cx="-13.5" cy="0" rx="5" ry="2.4" fill="#091224" stroke="#94a3b8" stroke-width="0.65"/>
          <!-- Sculpted tapered hilt & collar ring -->
          <rect x="-4.5" y="-2.8" width="9.5" height="5.6" rx="1.6" fill="#cbd5e1" stroke="#475569" stroke-width="0.7"/>
          <path d="M 4.5 -4.8 L 7.8 -3.3 L 7.8 3.3 L 4.5 4.8 Z" fill="#f8fafc" stroke="#64748b" stroke-width="0.65"/>
          <!-- Long razor-sharp dual-bevel Silksong Needle blade -->
          <polygon points="7.5,-3.2 78,0 7.5,0" fill="url(#needleUpper)"/>
          <polygon points="7.5,0 78,0 7.5,3.2" fill="url(#needleLower)"/>
          <!-- Razor outline & gleaming fuller ridge -->
          <path d="M 7.5 -3.2 L 78 0 L 7.5 3.2 Z" fill="none" stroke="#94a3b8" stroke-opacity="0.8" stroke-width="0.65"/>
          <line x1="8.5" y1="0" x2="64" y2="0" stroke="#ffffff" stroke-opacity="0.92" stroke-width="0.75"/>
          <!-- Tip glint star -->
          <circle cx="78" cy="0" r="1.7" fill="#ffffff" filter="url(#softGlow)"/>
        </g>
      </g>
      <!-- Hornet's clean, unbroken graceful twin crescent horns -->
      <path d="
        M 4 4
        C 0 2, -4 -7, -6 -24
        C -12 -14, -14 0, -10 13
        C -7 22, -1 26, 4 26
        C 9 26, 15 22, 18 13
        C 22 0, 20 -14, 14 -24
        C 12 -7, 8 2, 4 4 Z"
        fill="url(#shellPale)" stroke="#0f172a" stroke-width="1.05"/>
      <!-- Hornet's sharp slanted dark eyes facing right -->
      <path d="M -1 12 Q 3 10 6 16 Q 1 18 -1 12 Z" fill="#05070c"/>
      <path d="M 10 12 Q 13 10 15 16 Q 11 18 10 12 Z" fill="#05070c"/>
    </g>
  </g>

  <!-- Hornet's Ice-Blue Silk Needle Slash Wave (flies into Void Beast at 60%-70%) -->
  <g transform="translate(278, 294)">
    <g class="silk-wave" filter="url(#slashGlow)">
      <path d="M -44 0 C -14 -24, 24 -26, 54 0 C 24 26, -14 24, -44 0 Z" fill="url(#silkSlashGrad)"/>
      <path d="M 6 -15 C 24 -12, 38 -5, 56 0 C 38 5, 24 12, 6 15 C 22 5, 22 -5, 6 -15 Z" fill="#ffffff"/>
      <path d="M -52 -6 C -26 -16, 4 -12, 32 -4" fill="none" stroke="#bae6fd" stroke-width="1.4"/>
      <path d="M -52 6 C -26 16, 4 12, 32 4" fill="none" stroke="#bae6fd" stroke-width="1.4"/>
    </g>
  </g>

  <!-- Lifeblood & Soul Shatter Shockwave -->
  <g transform="translate(602, 198)">
    <g class="impact-flash">
      <circle cx="0" cy="0" r="95" fill="url(#silkBurstGrad)"/>
      <circle cx="0" cy="0" r="116" fill="none" stroke="#e0f2fe" stroke-width="2.2" stroke-opacity="0.85"/>
      <circle cx="0" cy="0" r="74" fill="none" stroke="#38bdf8" stroke-width="1.5" stroke-dasharray="6 8"/>
    </g>
  </g>
</svg>
"""
    return svg


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Hollow Knight / Silksong / Zote / Batman contribution SVG.")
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
