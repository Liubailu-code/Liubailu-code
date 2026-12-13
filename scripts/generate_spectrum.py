#!/usr/bin/env python3
"""Generate animated dark & light 52-week vibrant studio VU spectrum SVGs from GitHub contributions.

Zero external dependencies (Python 3 standard library only).
Supports live GitHub GraphQL fetch via GITHUB_TOKEN / GH_CONTRIB_TOKEN, or --demo for local preview.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


GRAPHQL_URL = "https://api.github.com/graphql"
GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

MONTH_ABBR = [
    "", "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
    "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
]

THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "border": "#30363D",
        "screw_stroke": "#21262D",
        "rail": "#21262D",
        "bay_top": "#111620",
        "bay_bot": "#090D13",
        "bay_stroke": "#262D38",
        "grid": "#1B222D",
        "slot_off": "#151B24",
        "text_primary": "#8B949E",
        "text_muted": "#6E7681",
        "led_online": "#00C2FF",
        "peak_cap": "#FF2E88",
        "scan_line": "#00C2FF",
        "scan_trail": "#00C2FF",
        "scan_trail_opacity": "0.18",
        "tick": "#30363D",
        # Electric Indigo -> Cyber Cyan -> Neon Mint -> Solar Amber -> Hot Orange -> Electric Magenta
        "gradient": [
            (0.00, "#4B6BFF"),
            (0.24, "#00C2FF"),
            (0.48, "#24F0A8"),
            (0.70, "#FFC947"),
            (0.86, "#FF6432"),
            (1.00, "#FF2E88"),
        ],
    },
    "light": {
        "border": "#D0D7DE",
        "screw_stroke": "#D8DEE4",
        "rail": "#EAEEF2",
        "bay_top": "#F6F8FA",
        "bay_bot": "#EDF1F5",
        "bay_stroke": "#D8DEE4",
        "grid": "#E1E7ED",
        "slot_off": "#E5EBF1",
        "text_primary": "#57606A",
        "text_muted": "#6E7781",
        "led_online": "#0095E8",
        "peak_cap": "#E01875",
        "scan_line": "#0095E8",
        "scan_trail": "#0095E8",
        "scan_trail_opacity": "0.14",
        "tick": "#C5CED6",
        # High-contrast daylight synth spectrum
        "gradient": [
            (0.00, "#4353FF"),
            (0.24, "#0095E8"),
            (0.48, "#08B884"),
            (0.70, "#E59800"),
            (0.86, "#F04E23"),
            (1.00, "#E01875"),
        ],
    },
}


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def sample_gradient(stops: list[tuple[float, str]], pos: float) -> str:
    pos = max(0.0, min(1.0, pos))
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        if p0 <= pos <= p1:
            t = 0.0 if p1 == p0 else (pos - p0) / (p1 - p0)
            r0, g0, b0 = hex_to_rgb(c0)
            r1, g1, b1 = hex_to_rgb(c1)
            r = int(round(r0 + (r1 - r0) * t))
            g = int(round(g0 + (g1 - g0) * t))
            b = int(round(b0 + (b1 - b0) * t))
            return f"#{r:02X}{g:02X}{b:02X}"
    return stops[-1][1]


def fetch_contributions(username: str, token: str) -> list[dict[str, Any]]:
    payload = json.dumps({
        "query": GRAPHQL_QUERY,
        "variables": {"login": username},
    }).encode("utf-8")

    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "lz-deck-spectrum-generator",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub GraphQL HTTP {exc.code}: {body}") from exc

    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")

    user = data.get("data", {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user '{username}' not found.")

    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    return weeks[-52:]


def build_demo_weeks() -> list[dict[str, Any]]:
    """Deterministic realistic 52-week sample activity for local visual preview."""
    today = dt.date(2026, 12, 13)
    days_since_sun = (today.weekday() + 1) % 7
    current_sun = today - dt.timedelta(days=days_since_sun)
    start_sun = current_sun - dt.timedelta(weeks=51)

    weekly_profile = [
        6, 11, 14, 9, 4, 16, 22, 18, 12, 8, 15, 27, 34,
        24, 17, 10, 13, 19, 25, 31, 21, 14, 9, 12, 20, 28,
        38, 29, 18, 11, 7, 15, 23, 26, 19, 14, 22, 33, 41,
        35, 24, 16, 12, 18, 27, 30, 22, 15, 25, 36, 32, 20,
    ]

    weeks: list[dict[str, Any]] = []
    for w_idx, w_total in enumerate(weekly_profile):
        days = []
        remaining = w_total
        for d_idx in range(7):
            day_date = start_sun + dt.timedelta(weeks=w_idx, days=d_idx)
            weight = [0.06, 0.19, 0.21, 0.18, 0.17, 0.13, 0.06][d_idx]
            count = int(round(w_total * weight)) if d_idx < 6 else max(0, remaining)
            count = min(count, max(0, remaining))
            remaining -= count
            days.append({
                "date": day_date.isoformat(),
                "contributionCount": count,
            })
        weeks.append({"contributionDays": days})
    return weeks


def summarize_weeks(weeks: list[dict[str, Any]]) -> dict[str, Any]:
    while len(weeks) < 52:
        weeks.insert(0, {"contributionDays": []})
    weeks = weeks[-52:]

    weekly_totals: list[int] = []
    month_markers: list[tuple[int, str]] = []
    total_commits = 0
    active_days = 0
    last_month = -1

    for idx, week in enumerate(weeks):
        days = week.get("contributionDays", [])
        w_sum = 0
        first_month_in_week = None
        for d in days:
            c = int(d.get("contributionCount", 0))
            w_sum += c
            total_commits += c
            if c > 0:
                active_days += 1
            date_str = d.get("date", "")
            if len(date_str) >= 7 and first_month_in_week is None:
                try:
                    m = int(date_str[5:7])
                    first_month_in_week = m
                except ValueError:
                    pass

        weekly_totals.append(w_sum)

        if first_month_in_week is not None and first_month_in_week != last_month:
            if idx <= 50:
                if month_markers and idx - month_markers[-1][0] < 3:
                    if month_markers[-1][0] == 0:
                        month_markers[-1] = (idx, MONTH_ABBR[first_month_in_week])
                else:
                    month_markers.append((idx, MONTH_ABBR[first_month_in_week]))
            last_month = first_month_in_week

    peak_week = max(weekly_totals) if weekly_totals else 0
    return {
        "weekly_totals": weekly_totals,
        "month_markers": month_markers,
        "total_commits": total_commits,
        "peak_week": peak_week,
        "active_days": active_days,
    }


def commits_to_segments(count: int, peak: int, max_segments: int = 16) -> int:
    if count <= 0 or peak <= 0:
        return 0
    ratio = math.pow(count / peak, 0.72)
    return max(1, min(max_segments, int(round(ratio * max_segments))))


def render_svg(summary: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    weekly_totals: list[int] = summary["weekly_totals"]
    month_markers: list[tuple[int, str]] = summary["month_markers"]
    total_commits: int = summary["total_commits"]
    peak_week: int = summary["peak_week"]
    active_days: int = summary["active_days"]

    svg_h = 256
    bay_x = 28
    bay_y = 46
    bay_w = 784
    bay_h = 176

    start_x = 66
    col_w = 9
    col_pitch = 14  # 52 * 14 = 728px -> ends at x=789
    max_segs = 16
    seg_h = 6.2
    seg_gap = 2.6
    seg_step = seg_h + seg_gap  # 8.8px -> 16 segs = 138.2px tall
    base_y = 207.2  # bottom of segment 0 -> top of seg 15 = 69.0

    seg_colors = [
        sample_gradient(t["gradient"], s / (max_segs - 1))
        for s in range(max_segs)
    ]

    legend_stops = "\n".join(
        f'      <stop offset="{int(p * 100)}%" stop-color="{c}"/>'
        for p, c in t["gradient"]
    )

    lines: list[str] = [
        f'<svg width="840" height="{svg_h}" viewBox="0 0 840 {svg_h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="52-Week Contribution Spectrum — {total_commits} commits">',
        "  <defs>",
        f'    <linearGradient id="vu-bay-{theme_name}" x1="420" y1="{bay_y}" x2="420" y2="{bay_y + bay_h}" gradientUnits="userSpaceOnUse">',
        f'      <stop offset="0%" stop-color="{t["bay_top"]}"/>',
        f'      <stop offset="100%" stop-color="{t["bay_bot"]}"/>',
        "    </linearGradient>",
        f'    <linearGradient id="vu-legend-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">',
        legend_stops,
        "    </linearGradient>",
        f'    <radialGradient id="vu-led-glow-{theme_name}" cx="50%" cy="50%" r="50%">',
        f'      <stop offset="0%" stop-color="{t["led_online"]}" stop-opacity="0.72"/>',
        f'      <stop offset="100%" stop-color="{t["led_online"]}" stop-opacity="0"/>',
        "    </radialGradient>",
        f'    <linearGradient id="vu-scan-grad-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">',
        f'      <stop offset="0%" stop-color="{t["scan_trail"]}" stop-opacity="0"/>',
        f'      <stop offset="100%" stop-color="{t["scan_trail"]}" stop-opacity="{t["scan_trail_opacity"]}"/>',
        "    </linearGradient>",
        f'    <clipPath id="vu-bay-clip-{theme_name}">',
        f'      <rect x="{bay_x + 1}" y="{bay_y + 1}" width="{bay_w - 2}" height="{bay_h - 2}" rx="5"/>',
        "    </clipPath>",
        "  </defs>",
        "",
        "  <!-- Transparent Chassis for seamless GitHub Dark / Dimmed / Light blending -->",
        f'  <rect x="0.5" y="0.5" width="839" height="{svg_h - 1}" rx="10" fill="none" stroke="{t["border"]}"/>',
        "",
        "  <!-- Corner Chassis Micro-Screws -->",
        f'  <g stroke="{t["screw_stroke"]}" stroke-width="1" fill="none">',
        '    <circle cx="13" cy="13" r="3"/><line x1="11.2" y1="11.2" x2="14.8" y2="14.8"/>',
        '    <circle cx="827" cy="13" r="3"/><line x1="825.2" y1="14.8" x2="828.8" y2="11.2"/>',
        f'    <circle cx="13" cy="{svg_h - 13}" r="3"/><line x1="11.2" y1="{svg_h - 11.2}" x2="14.8" y2="{svg_h - 14.8}"/>',
        f'    <circle cx="827" cy="{svg_h - 13}" r="3"/><line x1="825.2" y1="{svg_h - 14.8}" x2="828.8" y2="{svg_h - 11.2}"/>',
        "  </g>",
        "",
        "  <!-- Top Telemetry Rail with breathing status LED -->",
        f'  <line x1="28" y1="38" x2="812" y2="38" stroke="{t["rail"]}" stroke-width="1"/>',
        f'  <circle cx="34" cy="21" r="8.5" fill="url(#vu-led-glow-{theme_name})">',
        '    <animate attributeName="r" values="6.5;11;6.5" dur="2.4s" repeatCount="indefinite"/>',
        '    <animate attributeName="opacity" values="0.4;0.95;0.4" dur="2.4s" repeatCount="indefinite"/>',
        "  </circle>",
        f'  <circle cx="34" cy="21" r="3.4" fill="{t["led_online"]}"/>',
        f'  <text x="46" y="24.5" fill="{t["text_primary"]}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10" letter-spacing="1.2">VU-52 // ANNUAL COMMIT SPECTRUM</text>',
        f'  <rect x="290" y="19" width="54" height="4" rx="2" fill="url(#vu-legend-{theme_name})"/>',
        f'  <text x="808" y="24.5" text-anchor="end" fill="{t["text_muted"]}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10" letter-spacing="0.9">TOTAL {total_commits} · PEAK {peak_week}/WK · ACTIVE {active_days}D</text>',
        "",
        "  <!-- Recessed Spectrum Meter Bay -->",
        f'  <rect x="{bay_x}" y="{bay_y}" width="{bay_w}" height="{bay_h}" rx="6" fill="url(#vu-bay-{theme_name})" stroke="{t["bay_stroke"]}" stroke-width="1"/>',
    ]

    y_peak_line = round(base_y - 15 * seg_step - seg_h, 1)  # 69.0
    y_75_line = round(base_y - 11 * seg_step - seg_h, 1)    # 104.2
    y_50_line = round(base_y - 7 * seg_step - seg_h, 1)     # 139.4
    y_25_line = round(base_y - 3 * seg_step - seg_h, 1)     # 174.6
    y_zero_line = round(base_y, 1)                          # 207.2

    lines.extend([
        f'  <g stroke="{t["grid"]}" stroke-width="0.75" stroke-dasharray="2 3">',
        f'    <line x1="62" y1="{y_peak_line}" x2="796" y2="{y_peak_line}"/>',
        f'    <line x1="62" y1="{y_75_line}" x2="796" y2="{y_75_line}"/>',
        f'    <line x1="62" y1="{y_50_line}" x2="796" y2="{y_50_line}"/>',
        f'    <line x1="62" y1="{y_25_line}" x2="796" y2="{y_25_line}"/>',
        f'    <line x1="62" y1="{y_zero_line}" x2="796" y2="{y_zero_line}"/>',
        "  </g>",
        f'  <g fill="{t["text_muted"]}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="8" letter-spacing="0.6" text-anchor="end">',
        f'    <text x="56" y="{y_peak_line + 3}">PEAK</text>',
        f'    <text x="56" y="{y_75_line + 3}">75%</text>',
        f'    <text x="56" y="{y_50_line + 3}">50%</text>',
        f'    <text x="56" y="{y_25_line + 3}">25%</text>',
        f'    <text x="56" y="{y_zero_line}">0</text>',
        "  </g>",
        "",
        "  <!-- 52-Week 16-Segment Vibrant Gradient LED Bars with Live Shimmer -->",
        "  <g>",
    ])

    for w_idx, count in enumerate(weekly_totals):
        x = start_x + w_idx * col_pitch
        lit = commits_to_segments(count, peak_week, max_segs)
        phase = (w_idx * 0.14) % 2.8

        for seg in range(max_segs):
            y = round(base_y - (seg + 1) * seg_h - seg * seg_gap, 1)
            if seg < lit:
                color = seg_colors[seg]
                if seg == lit - 1:
                    # Top active LED dances subtly with a staggered harmonic wave across the 52 weeks
                    lines.append(
                        f'    <rect x="{x}" y="{y}" width="{col_w}" height="{seg_h}" rx="1.4" fill="{color}">'
                        f'<animate attributeName="opacity" values="1;0.38;1" dur="2.2s" begin="{phase:.2f}s" repeatCount="indefinite"/>'
                        "</rect>"
                    )
                elif seg == lit - 2 and lit >= 5:
                    # Subtle secondary harmonic shimmer just under the tip
                    lines.append(
                        f'    <rect x="{x}" y="{y}" width="{col_w}" height="{seg_h}" rx="1.4" fill="{color}">'
                        f'<animate attributeName="opacity" values="0.94;0.68;0.94" dur="2.2s" begin="{phase + 0.18:.2f}s" repeatCount="indefinite"/>'
                        "</rect>"
                    )
                else:
                    lines.append(
                        f'    <rect x="{x}" y="{y}" width="{col_w}" height="{seg_h}" rx="1.4" fill="{color}" fill-opacity="0.88"/>'
                    )
            else:
                lines.append(
                    f'    <rect x="{x}" y="{y}" width="{col_w}" height="{seg_h}" rx="1.4" fill="{t["slot_off"]}"/>'
                )

        # Dedicated pulsing & floating Neon Magenta Peak-Hold LED rail above high-output weeks (lit >= 13)
        if lit >= 13:
            lines.append(
                f'    <rect x="{x}" y="55.5" width="{col_w}" height="2.8" rx="1" fill="{t["peak_cap"]}">'
                f'<animate attributeName="y" values="55.5;53.4;55.5" dur="2.0s" begin="{phase:.2f}s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="1;0.45;1" dur="2.0s" begin="{phase:.2f}s" repeatCount="indefinite"/>'
                "</rect>"
            )

    lines.append("  </g>")
    lines.append("")
    lines.append("  <!-- Gliding Tape-Head Playhead Scanner Beam across all 52 weeks -->")
    lines.append(f'  <g clip-path="url(#vu-bay-clip-{theme_name})">')
    lines.append("    <g>")
    lines.append(
        '      <animateTransform attributeName="transform" type="translate" from="26 0" to="796 0" dur="9s" repeatCount="indefinite"/>'
    )
    lines.append(
        f'      <rect x="0" y="{bay_y + 1}" width="38" height="{bay_h - 2}" fill="url(#vu-scan-grad-{theme_name})"/>'
    )
    lines.append(
        f'      <line x1="38" y1="{bay_y + 2}" x2="38" y2="{bay_y + bay_h - 2}" stroke="{t["scan_line"]}" stroke-opacity="0.72" stroke-width="1.4"/>'
    )
    lines.append(
        f'      <circle cx="38" cy="{bay_y + bay_h - 5}" r="2.2" fill="{t["peak_cap"]}"/>'
    )
    lines.append("    </g>")
    lines.append("  </g>")
    lines.append("")
    lines.append("  <!-- Bottom Month Scale Ruler -->")
    lines.append(
        f'  <text x="56" y="241" text-anchor="end" fill="{t["text_muted"]}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="8.5" letter-spacing="0.8">52W</text>'
    )

    lines.append(f'  <g stroke="{t["tick"]}" stroke-width="0.9">')
    marker_indices = {idx for idx, _ in month_markers}
    for w_idx in range(52):
        tx = start_x + w_idx * col_pitch + col_w / 2
        tick_len = 6.0 if w_idx in marker_indices else 3.0
        lines.append(f'    <line x1="{tx:.1f}" y1="222" x2="{tx:.1f}" y2="{222 + tick_len:.1f}"/>')
    lines.append("  </g>")

    lines.append(
        f'  <g fill="{t["text_muted"]}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="8.5" letter-spacing="0.9">'
    )
    for idx, label in month_markers:
        mx = start_x + idx * col_pitch
        lines.append(f'    <text x="{mx}" y="241">{label}</text>')
    lines.append("  </g>")

    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate animated 52-week vibrant VU spectrum SVGs.")
    parser.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "Liubailu-code"))
    parser.add_argument("--out-dir", default="dist")
    parser.add_argument("--demo", action="store_true", help="Use deterministic demo data (no API call)")
    args = parser.parse_args()

    if args.demo:
        weeks = build_demo_weeks()
    else:
        token = os.environ.get("GH_CONTRIB_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            print("Error: GITHUB_TOKEN or GH_CONTRIB_TOKEN is required (or pass --demo).", file=sys.stderr)
            return 1
        weeks = fetch_contributions(args.user, token)

    summary = summarize_weeks(weeks)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    for theme_name in ("dark", "light"):
        svg = render_svg(summary, theme_name)
        out_path = out_dir / f"contribution-spectrum-{theme_name}.svg"
        out_path.write_text(svg, encoding="utf-8")
        print(f"Wrote {out_path} ({summary['total_commits']} commits, peak {summary['peak_week']}/wk)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
