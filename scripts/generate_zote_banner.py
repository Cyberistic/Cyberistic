#!/usr/bin/env python3
"""
Generate Cyberistic's hero banner SVG with a true 3D raymarched (donut.c-style)
spinning ASCII art sculpture of Zote the Mighty crying.

Pure Python stdlib (zero dependencies). Computes 3D Signed Distance Fields (SDF)
for Zote's sculpted pale mask, iconic twin curved forked horns, deeply carved
angry scowling eyes, wailing grumpy mouth, tattered cloak collar, and Z-buffered
3D cascading cyan tear streams.
"""

from __future__ import annotations

import html
import math
from pathlib import Path

# Classic donut.c luminance ramp (shadow -> bright specular)
RAMP = ".,-~:;=!*#$@"

# High-resolution crisp 3D ASCII grid!
COLS = 72
ROWS = 30
NUM_FRAMES = 30
LOOP_SECONDS = 3.0


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smin(a: float, b: float, k: float) -> float:
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def sd_capsule_tapered(
    px: float, py: float, pz: float,
    ax: float, ay: float, az: float,
    bx: float, by: float, bz: float,
    ra: float, rb: float,
) -> float:
    pax, pay, paz = px - ax, py - ay, pz - az
    bax, bay, baz = bx - ax, by - ay, bz - az
    denom = bax * bax + bay * bay + baz * baz
    h = clamp((pax * bax + pay * bay + paz * baz) / denom, 0.0, 1.0)
    dx = pax - bax * h
    dy = pay - bay * h
    dz = paz - baz * h
    r = ra + (rb - ra) * h
    return math.sqrt(dx * dx + dy * dy + dz * dz) - r


def sd_ellipsoid(px: float, py: float, pz: float, rx: float, ry: float, rz: float) -> float:
    k0 = math.sqrt((px / rx) ** 2 + (py / ry) ** 2 + (pz / rz) ** 2)
    if k0 < 1e-6:
        return -min(rx, ry, rz)
    k1 = math.sqrt((px / (rx * rx)) ** 2 + (py / (ry * ry)) ** 2 + (pz / (rz * rz)) ** 2)
    return k0 * (k0 - 1.0) / k1


# Zote's iconic upright curved twin outer horns (compact, tall, inward-hooking — unmistakably Zote!)
OUTER_HORN_PTS = [
    (0.42, 0.36, 0.02, 0.165),
    (0.62, 0.60, 0.02, 0.145),
    (0.67, 0.90, 0.00, 0.118),
    (0.60, 1.18, -0.02, 0.088),
    (0.46, 1.35, -0.03, 0.048),
]

# Zote's iconic inner secondary crown prongs nestled cleanly inside the outer horns
INNER_PRONG_PTS = [
    (0.36, 0.44, 0.03, 0.125),
    (0.31, 0.76, 0.03, 0.095),
    (0.22, 1.00, 0.02, 0.052),
]


def zote_sdf(px: float, py: float, pz: float, mouth_open: float) -> tuple[float, int]:
    """
    Evaluate Zote the Mighty's 3D SDF at local point (px, py, pz).
    Returns (signed_distance, material_id):
      1 = Pale White Shell & Horns
      2 = Hollow Void Eye Socket / Grumpy Wailing Mouth
      3 = Dark Tattered Cloak Collar
    """
    ax = abs(px)

    # 1. Zote's iconic pale rounded-vertical mask skull (slightly fuller at cheeks, smooth chin)
    cheek_flare = 1.0 + 0.08 * math.exp(-((py + 0.10) * 2.2) ** 2)
    d_head = sd_ellipsoid(px / cheek_flare, py + 0.04, pz, 0.62, 0.64, 0.48)

    # 2. Sweeping forked twin horns
    d_outer = 1e9
    for i in range(len(OUTER_HORN_PTS) - 1):
        x0, y0, z0, r0 = OUTER_HORN_PTS[i]
        x1, y1, z1, r1 = OUTER_HORN_PTS[i + 1]
        d_outer = min(d_outer, sd_capsule_tapered(ax, py, pz, x0, y0, z0, x1, y1, z1, r0, r1))

    d_inner = 1e9
    for i in range(len(INNER_PRONG_PTS) - 1):
        x0, y0, z0, r0 = INNER_PRONG_PTS[i]
        x1, y1, z1, r1 = INNER_PRONG_PTS[i + 1]
        d_inner = min(d_inner, sd_capsule_tapered(ax, py, pz, x0, y0, z0, x1, y1, z1, r0, r1))

    d_horns = smin(d_outer, d_inner, 0.06)
    d_shell = smin(d_head, d_horns, 0.11)

    # 3. Deeply carved angry scowling Zote eyes (slanted inward \ / with heavy flat angry brow!)
    ex = ax - 0.245
    ey = py - 0.09
    # Tilt inward by ~25 degrees so outer corners angle UP and inner corners angle DOWN (\ /)
    ca, sa = 0.906, 0.423
    rex = ex * ca + ey * sa
    rey = -ex * sa + ey * ca
    d_eye_oval = sd_ellipsoid(rex, rey, pz - 0.46, 0.185, 0.145, 0.24)
    # Sharp flat angry brow overhang cutting the top of each eye
    d_eye_brow = rey - 0.030
    d_eye_cut = max(d_eye_oval, d_eye_brow)

    # 4. Deeply carved grumpy / wailing Zote mouth (centered cleanly above his chin!)
    mx = px
    my = py + 0.27
    mouth_ry = 0.098 + 0.038 * mouth_open
    d_mouth_oval = sd_ellipsoid(mx, my, pz - 0.46, 0.155, mouth_ry, 0.22)
    # Carve subtle frown arch on bottom
    d_mouth_frown = -(math.sqrt(mx * mx + (my + 0.105) ** 2) - 0.068)
    d_mouth_cut = max(d_mouth_oval, d_mouth_frown)

    d_face_cut = min(d_eye_cut, d_mouth_cut)

    # Carve cavities crisply into the front face
    if d_shell < 0.02 and d_face_cut < 0.0 and pz > 0.10:
        # We are inside the hollow black eye socket or crying mouth!
        d_carved = max(d_shell, -d_face_cut)
        return d_carved, 2

    d_carved = max(d_shell, -d_face_cut)
    mat = 2 if (-d_face_cut >= d_shell - 0.015 and pz > 0.12) else 1

    # 5. Hunched tattered cloak collar below Zote's chin
    ang = math.atan2(pz, px)
    tatter = 0.055 * math.sin(ang * 5.0)
    d_cloak = sd_ellipsoid(px, py + 0.84, pz + 0.02, 0.56 + tatter, 0.30, 0.44 + tatter)
    # Jagged tattered cloak hem at the bottom
    hem = -1.04 + 0.055 * math.sin(ang * 7.0)
    d_cloak = max(d_cloak, -(py - hem))

    if d_cloak < d_carved:
        return d_cloak, 3
    return d_carved, mat


def calc_normal(px: float, py: float, pz: float, mouth_open: float) -> tuple[float, float, float]:
    eps = 0.004
    dx = zote_sdf(px + eps, py, pz, mouth_open)[0] - zote_sdf(px - eps, py, pz, mouth_open)[0]
    dy = zote_sdf(px, py + eps, pz, mouth_open)[0] - zote_sdf(px, py - eps, pz, mouth_open)[0]
    dz = zote_sdf(px, py, pz + eps, mouth_open)[0] - zote_sdf(px, py, pz - eps, mouth_open)[0]
    length = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
    return dx / length, dy / length, dz / length


def render_frame(frame_idx: int) -> list[list[tuple[str, str]]]:
    """Raymarch one high-res 3D ASCII frame of Zote spinning & crying like donut.c."""
    t = frame_idx / NUM_FRAMES
    # True 360-degree donut.c turntable spin (slightly eased to linger on his glorious scowling face!)
    yaw = 2.0 * math.pi * t - 0.28 * math.sin(2.0 * math.pi * t)
    # Gentle sobbing pitch bob
    pitch = 0.09 * math.sin(4.0 * math.pi * t) + 0.05
    mouth_open = 0.5 + 0.5 * math.sin(6.0 * math.pi * t)

    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    # Strong classic 3D key light + cool rim light for dramatic donut.c depth!
    lx, ly, lz = -0.48, 0.56, 0.68
    llen = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / llen, ly / llen, lz / llen

    rx, ry, rz = 0.68, 0.36, -0.64
    rlen = math.sqrt(rx * rx + ry * ry + rz * rz)
    rx, ry, rz = rx / rlen, ry / rlen, rz / rlen

    # Tight zoomed-in perspective camera so Zote fills the full 30-row canvas cleanly!
    cam_z = 2.78
    fov_scale = 1.62
    char_aspect = 0.54
    view_span_y = 1.56
    center_y = 0.14

    grid: list[list[tuple[str, str]]] = [[(" ", "") for _ in range(COLS)] for _ in range(ROWS)]
    zbuf: list[list[float]] = [[1e9 for _ in range(COLS)] for _ in range(ROWS)]

    def world_to_local(wx: float, wy: float, wz: float) -> tuple[float, float, float]:
        y1 = wy * cp + wz * sp
        z1 = -wy * sp + wz * cp
        x2 = wx * cy - z1 * sy
        z2 = wx * sy + z1 * cy
        return x2, y1, z2

    def local_to_world(lx0: float, ly0: float, lz0: float) -> tuple[float, float, float]:
        x1 = lx0 * cy + lz0 * sy
        z1 = -lx0 * sy + lz0 * cy
        y2 = ly0 * cp - z1 * sp
        z2 = ly0 * sp + z1 * cp
        return x1, y2, z2

    for row in range(ROWS):
        ny = (0.5 - (row + 0.5) / ROWS) * view_span_y + center_y
        for col in range(COLS):
            nx = ((col + 0.5) / COLS - 0.5) * view_span_y * (COLS / ROWS) * char_aspect

            rdx, rdy, rdz = nx, ny - center_y * 0.18, -fov_scale
            inv_len = 1.0 / math.sqrt(rdx * rdx + rdy * rdy + rdz * rdz)
            rdx *= inv_len
            rdy *= inv_len
            rdz *= inv_len

            # Bounding sphere around (0, 0.12, 0), radius 1.52
            ocy = -0.12
            ocz = cam_z
            b_dot = rdy * ocy + rdz * ocz
            c_val = ocy * ocy + ocz * ocz - 1.52 * 1.52
            disc = b_dot * b_dot - c_val
            if disc < 0.0:
                continue

            t_dist = max(0.2, -b_dot - math.sqrt(disc))
            t_max = -b_dot + math.sqrt(disc)

            hit = False
            hit_mat = 1
            hit_local = (0.0, 0.0, 0.0)

            for _ in range(34):
                wx = rdx * t_dist
                wy = rdy * t_dist
                wz = cam_z + rdz * t_dist
                lpx, lpy, lpz = world_to_local(wx, wy, wz)
                d, mat = zote_sdf(lpx, lpy, lpz, mouth_open)
                if d < 0.006:
                    hit = True
                    hit_mat = mat
                    hit_local = (lpx, lpy, lpz)
                    break
                t_dist += d * 0.90
                if t_dist > t_max:
                    break

            if not hit:
                continue

            zbuf[row][col] = t_dist

            if hit_mat == 2:
                # Deep hollow pitch-black eye sockets & wailing mouth cavity (crisp contrast!)
                grid[row][col] = (" ", "")
                continue

            nlx, nly, nlz = calc_normal(hit_local[0], hit_local[1], hit_local[2], mouth_open)
            nwx, nwy, nwz = local_to_world(nlx, nly, nlz)

            diff = max(0.0, nwx * lx + nwy * ly + nwz * lz)
            rim = max(0.0, nwx * rx + nwy * ry + nwz * rz)
            hx, hy, hz = lx - rdx, ly - rdy, lz - rdz
            hlen = math.sqrt(hx * hx + hy * hy + hz * hz) or 1.0
            spec = max(0.0, (nwx * hx + nwy * hy + nwz * hz) / hlen) ** 12

            if hit_mat == 3:
                # Dark tattered cloak collar
                lum = 0.14 + 0.44 * diff + 0.24 * rim
                idx = int(clamp(lum, 0.0, 0.999) * len(RAMP))
                grid[row][col] = (RAMP[idx], "z-cloak")
            else:
                # Zote's gleaming sculpted Pale Shell & Sweeping Forked Horns!
                lum = 0.12 + 0.74 * diff + 0.26 * rim + 0.34 * spec
                idx = int(clamp(lum, 0.0, 0.999) * len(RAMP))
                ch = RAMP[idx]
                if lum >= 0.78:
                    cls = "z-hi"
                elif lum >= 0.46:
                    cls = "z-mid"
                else:
                    cls = "z-low"
                grid[row][col] = (ch, cls)

    # Project rich Z-buffered 3D cascading cyan tear streams pouring symmetrically out of BOTH 3D eyes!
    tear_chars = ["|", ";", ":", "|", "'", "o"]
    for side in (-1.0, 1.0):
        # Tear origin just outside the lower cheek rim of each carved 3D eye socket
        ex_loc, ey_loc, ez_loc = side * 0.245, -0.01, 0.56
        ewx, ewy, ewz = local_to_world(ex_loc, ey_loc, ez_loc)
        # Normal direction of front face in world space (for clean front-facing tear visibility)
        fnx, fny, fnz = local_to_world(0.0, 0.0, 1.0)

        for stream_offset in (-0.025, 0.025):
            for drop_i in range(8):
                phase = (t * 2.0 + drop_i / 8.0 + (0.05 if side > 0 else 0.0) + (0.03 if stream_offset > 0 else 0.0)) % 1.0
                fall = phase * 1.15
                twx = ewx + stream_offset * cy + fnx * (0.04 * math.sin(phase * math.pi))
                twy = ewy - fall
                twz = ewz + fnz * (0.08 * math.sin(phase * math.pi))

                dz_cam = cam_z - twz
                if dz_cam <= 0.25:
                    continue

                proj_x = (twx * fov_scale) / dz_cam
                proj_y = (twy * fov_scale) / dz_cam + center_y * 0.18
                col_f = ((proj_x / (view_span_y * (COLS / ROWS) * char_aspect)) + 0.5) * COLS - 0.5
                row_f = (0.5 - ((proj_y - center_y) / view_span_y)) * ROWS - 0.5
                c_i = int(round(col_f))
                r_i = int(round(row_f))

                if 0 <= r_i < ROWS and 0 <= c_i < COLS:
                    ray_dist = math.sqrt(twx * twx + twy * twy + dz_cam * dz_cam)
                    if ray_dist < zbuf[r_i][c_i] + 0.12:
                        ch = tear_chars[(drop_i + frame_idx) % len(tear_chars)]
                        if phase > 0.86:
                            ch = "~" if (frame_idx + drop_i) % 2 == 0 else "."
                        grid[r_i][c_i] = (ch, "z-tear")

    return grid


def build_frame_svg(frame_idx: int, grid: list[list[tuple[str, str]]]) -> str:
    lines: list[str] = []
    line_h = 7.6
    for r, row_cells in enumerate(grid):
        last_non_space = -1
        for i in range(len(row_cells) - 1, -1, -1):
            if row_cells[i][0] != " ":
                last_non_space = i
                break
        if last_non_space < 0:
            continue

        runs: list[tuple[str, str]] = []
        cur_cls = row_cells[0][1]
        cur_buf: list[str] = []
        for c in range(last_non_space + 1):
            ch, cls = row_cells[c]
            if cls == cur_cls:
                cur_buf.append(ch)
            else:
                runs.append((cur_cls, "".join(cur_buf)))
                cur_cls = cls
                cur_buf = [ch]
        runs.append((cur_cls, "".join(cur_buf)))

        parts: list[str] = []
        for cls, text in runs:
            esc = html.escape(text, quote=False)
            if cls:
                parts.append(f'<tspan class="{cls}">{esc}</tspan>')
            else:
                parts.append(esc)
        y_pos = (r + 1) * line_h
        lines.append(f'<text class="ascii-row" xml:space="preserve" y="{y_pos:.1f}">{"".join(parts)}</text>')

    return f'<g class="f{frame_idx}">\n      ' + "\n      ".join(lines) + "\n    </g>"


def generate_banner_svg(output_path: Path) -> None:
    frames_svg: list[str] = []
    keyframes_css: list[str] = []

    step_pct = 100.0 / NUM_FRAMES
    sample_frames: dict[int, list[list[tuple[str, str]]]] = {}

    for i in range(NUM_FRAMES):
        grid = render_frame(i)
        if i in (0, 5, 10, 15):
            sample_frames[i] = grid
        frames_svg.append(build_frame_svg(i, grid))

        p_start = i * step_pct
        p_end = (i + 1) * step_pct
        if i == 0:
            kf = f"@keyframes kf0{{0%,{p_end - 0.01:.2f}%{{opacity:1}}{p_end:.2f}%,100%{{opacity:0}}}}"
        elif i == NUM_FRAMES - 1:
            kf = f"@keyframes kf{i}{{0%,{p_start - 0.01:.2f}%{{opacity:0}}{p_start:.2f}%,100%{{opacity:1}}}}"
        else:
            kf = (
                f"@keyframes kf{i}{{"
                f"0%,{p_start - 0.01:.2f}%{{opacity:0}}"
                f"{p_start:.2f}%,{p_end - 0.01:.2f}%{{opacity:1}}"
                f"{p_end:.2f}%,100%{{opacity:0}}}}"
            )
        keyframes_css.append(kf)
        keyframes_css.append(
            f".f{i}{{opacity:{'1' if i == 0 else '0'};animation:kf{i} {LOOP_SECONDS:.2f}s steps(1) infinite}}"
        )

    all_kf = "\n    ".join(keyframes_css)
    all_frames = "\n    ".join(frames_svg)

    # Center the 72-char ASCII block (72 * ~4.5px = ~324px wide -> x = 450 - 162 = 288)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 302" width="900" height="302" role="img" aria-label="Cyberistic — 3D ASCII Zote crying">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#06090f"/>
      <stop offset="55%" stop-color="#0a1019"/>
      <stop offset="100%" stop-color="#060a10"/>
    </linearGradient>
    <radialGradient id="aura" cx="50%" cy="44%" r="44%">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.17"/>
      <stop offset="45%" stop-color="#2563eb" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#06090f" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="bladeL" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0"/>
      <stop offset="55%" stop-color="#93c5fd" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#e0f2fe" stop-opacity="0.95"/>
    </linearGradient>
    <linearGradient id="bladeR" x1="1" y1="0" x2="0" y2="0">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0"/>
      <stop offset="55%" stop-color="#93c5fd" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#e0f2fe" stop-opacity="0.95"/>
    </linearGradient>
    <filter id="glow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.6" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <style>
    .title {{
      font-family: 'Cinzel', 'Didot', 'Bodoni MT', 'Palatino Linotype', Georgia, serif;
      font-weight: 700;
      letter-spacing: 14px;
      fill: #f1f5f9;
    }}
    .rune {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
      font-size: 12px;
      fill: #93c5fd;
      opacity: 0.30;
    }}
    .rune-crypto {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
      font-size: 12px;
      fill: #7dd3fc;
      opacity: 0.30;
    }}
    .rune-bomb {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
      font-size: 12px;
      fill: #fda4af;
      opacity: 0.34;
    }}
    .ascii-row {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Consolas, 'Liberation Mono', monospace;
      font-size: 7.5px;
      font-weight: 700;
    }}
    .z-hi {{ fill: #ffffff; }}
    .z-mid {{ fill: #cbd5e1; }}
    .z-low {{ fill: #64748b; }}
    .z-cloak {{ fill: #334155; }}
    .z-tear {{ fill: #5cc8ff; }}

    @keyframes swayVine {{
      0%, 100% {{ transform: rotate(-2deg); }}
      50% {{ transform: rotate(2.5deg); }}
    }}
    @keyframes runePulse {{
      0%, 100% {{ opacity: 0.20; }}
      50% {{ opacity: 0.50; }}
    }}
    .vine-l {{ transform-box: fill-box; transform-origin: top left; animation: swayVine 5.4s ease-in-out infinite; }}
    .vine-r {{ transform-box: fill-box; transform-origin: top right; animation: swayVine 6.1s ease-in-out infinite 0.8s; }}
    .r1 {{ animation: runePulse 4.6s ease-in-out infinite; }}
    .r2 {{ animation: runePulse 5.4s ease-in-out infinite 1.3s; }}
    .r3 {{ animation: runePulse 6.0s ease-in-out infinite 2.5s; }}

    {all_kf}
  </style>

  <!-- Outer obsidian tablet -->
  <rect x="2" y="2" width="896" height="298" rx="14" fill="url(#bg)" stroke="#1e293b" stroke-width="1.5"/>
  <rect x="9" y="9" width="882" height="284" rx="10" fill="none" stroke="#2c3e50" stroke-width="0.7" stroke-opacity="0.65"/>

  <!-- Soft atmospheric glow -->
  <ellipse cx="450" cy="130" rx="340" ry="126" fill="url(#aura)"/>

  <!-- Hallownest stone arch -->
  <g stroke="#293845" stroke-opacity="0.40" fill="none" stroke-width="0.9">
    <path d="M 140 293 C 140 102, 262 18, 450 18 C 638 18, 760 102, 760 293"/>
    <path d="M 215 293 C 215 128, 310 38, 450 38 C 590 38, 685 128, 685 293" stroke-dasharray="3 5"/>
  </g>

  <!-- Hanging Lifeblood-Blue Vines framing corners -->
  <g class="vine-l" fill="none" stroke-linecap="round">
    <path d="M 24 10 C 30 50, 42 74, 36 126" stroke="#113c63" stroke-width="2.1"/>
    <path d="M 50 10 C 58 44, 52 64, 64 98" stroke="#185485" stroke-width="1.5"/>
    <ellipse cx="32" cy="58" rx="6" ry="2.5" transform="rotate(-28 32 58)" fill="#1b679e"/>
    <ellipse cx="41" cy="90" rx="5.5" ry="2.3" transform="rotate(24 41 90)" fill="#2480bd"/>
    <ellipse cx="57" cy="60" rx="5" ry="2.1" transform="rotate(32 57 60)" fill="#1b679e"/>
    <circle cx="36" cy="128" r="2.2" fill="#7dd3fc" opacity="0.8" filter="url(#glow)"/>
  </g>
  <g class="vine-r" fill="none" stroke-linecap="round">
    <path d="M 876 10 C 870 50, 858 74, 864 126" stroke="#113c63" stroke-width="2.1"/>
    <path d="M 850 10 C 842 44, 848 64, 836 98" stroke="#185485" stroke-width="1.5"/>
    <ellipse cx="868" cy="58" rx="6" ry="2.5" transform="rotate(28 868 58)" fill="#1b679e"/>
    <ellipse cx="859" cy="90" rx="5.5" ry="2.3" transform="rotate(-24 859 90)" fill="#2480bd"/>
    <ellipse cx="843" cy="60" rx="5" ry="2.1" transform="rotate(-32 843 60)" fill="#1b679e"/>
    <circle cx="864" cy="128" r="2.2" fill="#7dd3fc" opacity="0.8" filter="url(#glow)"/>
  </g>

  <!-- Runes: Crypto focus + Odin + Fork Bomb -->
  <text x="84" y="76" class="rune-crypto r1">zk-SNARK</text>
  <text x="202" y="54" class="rune-crypto r3">Groth16</text>
  <text x="104" y="156" class="rune-crypto r2">H(m ∥ r)</text>
  <text x="64" y="242" class="rune-bomb r1">:(){{ :|:&amp; }};:</text>

  <text x="648" y="54" class="rune-crypto r2">e(gᵃ, gᵇ)</text>
  <text x="738" y="78" class="rune-crypto r1">ZKP::Verify</text>
  <text x="748" y="158" class="rune r3">odin</text>
  <text x="734" y="242" class="rune r2">jj::CoW</text>

  <!-- TRUE 3D RAYMARCHED SPINNING ASCII ZOTE CRYING (30 frames, donut.c shading!) -->
  <g transform="translate(300, 12)">
    {all_frames}
  </g>

  <!-- Title -->
  <text x="457" y="264" text-anchor="middle" font-size="31" class="title" filter="url(#glow)">CYBERISTIC</text>

  <!-- Needle Divider -->
  <g transform="translate(450, 280)">
    <rect x="-230" y="-0.7" width="216" height="1.4" fill="url(#bladeL)"/>
    <rect x="14" y="-0.7" width="216" height="1.4" fill="url(#bladeR)"/>
    <polygon points="0,-4.6 5.4,0 0,4.6 -5.4,0" fill="#e0f2fe" filter="url(#glow)"/>
    <circle cx="-230" cy="0" r="1.7" fill="#38bdf8" opacity="0.75"/>
    <circle cx="230" cy="0" r="1.7" fill="#38bdf8" opacity="0.75"/>
  </g>
</svg>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(svg, encoding="utf-8")
    print(f"Generated {output_path} ({len(svg):,} bytes, {NUM_FRAMES} 3D frames, {COLS}x{ROWS})")

    for label, idx in [("FRONT (0°)", 0), ("3/4 VIEW (~50°)", 5), ("BACK (180°)", 15)]:
        print(f"\n--- {label} ---")
        for row in sample_frames[idx]:
            line = "".join(ch for ch, _ in row).rstrip()
            if line:
                print(line)


if __name__ == "__main__":
    generate_banner_svg(Path("/Users/cyberistic/Documents/Cyberistic/assets/hero-zote-3d.svg"))
