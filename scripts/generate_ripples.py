#!/usr/bin/env python3
"""Generate unified Warm Film Amber Obsidian 12-Month Acoustic Ripples SVG from GitHub contributions.

Zero external dependencies (Python 3 standard library only).
Uses a solid warm obsidian hardware chassis (#161412 -> #0E0D0C) matching assets/banner.svg,
ensuring rich, consistent rendering on GitHub Dark, Dimmed, Light, and Dark-Reader browsers.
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
from collections import defaultdict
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

PALETTE: dict[str, Any] = {
    "chassis_top": "#161412",
    "chassis_bot": "#0E0D0C",
    "border": "#322B24",
    "screw_stroke": "#2C251F",
    "screw_fill": "#12100E",
    "rail": "#26211C",
    "bay_top": "#191512",
    "bay_bot": "#0B0908",
    "bay_stroke": "#383028",
    "grid": "#241E18",
    "text_primary": "#A89C8E",
    "text_strong": "#F3ECE1",
    "text_muted": "#7D7266",
    "tick": "#3D342B",
    # Warm Film Amber scale: Deep Umber -> Warm Bronze -> Soft Gold -> Amber Orange Peak
    "stops": [(0.0, "#6E553D"), (0.52, "#B38556"), (1.0, "#E0B47B")],
    "peak": "#F28A38",
    "led": "#E0A458",
}


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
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
            return f"#{int(round(r0 + (r1 - r0) * t)):02X}{int(round(g0 + (g1 - g0) * t)):02X}{int(round(b0 + (b1 - b0) * t)):02X}"
    return stops[-1][1]


def fetch_calendar_days(username: str, token: str) -> list[dict[str, Any]]:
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
            "User-Agent": "lz-deck-ripples-generator",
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

    days: list[dict[str, Any]] = []
    for week in user["contributionsCollection"]["contributionCalendar"]["weeks"]:
        days.extend(week.get("contributionDays", []))
    return days


def summarize_trailing_12_months(days: list[dict[str, Any]]) -> dict[str, Any]:
    monthly_totals: dict[str, int] = defaultdict(int)
    active_days = 0
    latest_ym = None

    for d in days:
        date_str = d.get("date", "")
        count = int(d.get("contributionCount", 0))
        if len(date_str) >= 7:
            ym = date_str[:7]
            monthly_totals[ym] += count
            if latest_ym is None or ym > latest_ym:
                latest_ym = ym
        if count > 0:
            active_days += 1

    if latest_ym:
        end_year, end_month = map(int, latest_ym.split("-"))
    else:
        today = dt.date.today()
        end_year, end_month = today.year, today.month

    keys: list[tuple[int, int]] = []
    y, m = end_year, end_month
    for _ in range(12):
        keys.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    keys.reverse()

    months: list[dict[str, Any]] = []
    for ky, km in keys:
        ym_key = f"{ky:04d}-{km:02d}"
        months.append({
            "key": ym_key,
            "label": MONTH_ABBR[km],
            "commits": monthly_totals.get(ym_key, 0),
        })

    total = sum(item["commits"] for item in months)
    peak_item = max(months, key=lambda x: x["commits"])
    return {
        "months": months,
        "total": total,
        "peak_label": peak_item["label"],
        "peak_commits": peak_item["commits"],
        "active_days": active_days,
    }


def build_demo_summary() -> dict[str, Any]:
    months = [
        {"key": "2026-01", "label": "JAN", "commits": 42},
        {"key": "2026-02", "label": "FEB", "commits": 68},
        {"key": "2026-03", "label": "MAR", "commits": 114},
        {"key": "2026-04", "label": "APR", "commits": 76},
        {"key": "2026-05", "label": "MAY", "commits": 54},
        {"key": "2026-06", "label": "JUN", "commits": 98},
        {"key": "2026-07", "label": "JUL", "commits": 136},
        {"key": "2026-08", "label": "AUG", "commits": 62},
        {"key": "2026-09", "label": "SEP", "commits": 108},
        {"key": "2026-10", "label": "OCT", "commits": 152},
        {"key": "2026-11", "label": "NOV", "commits": 88},
        {"key": "2026-12", "label": "DEC", "commits": 118},
    ]
    total = sum(m["commits"] for m in months)
    peak_item = max(months, key=lambda x: x["commits"])
    return {
        "months": months,
        "total": total,
        "peak_label": peak_item["label"],
        "peak_commits": peak_item["commits"],
        "active_days": 268,
    }


def render_svg(summary: dict[str, Any]) -> str:
    t = PALETTE
    months: list[dict[str, Any]] = summary["months"]
    total: int = summary["total"]
    peak_label: str = summary["peak_label"]
    peak: int = summary["peak_commits"]

    svg_h = 252
    bay_top = 46
    bay_h = 174
    mid_y = bay_top + bay_h / 2  # 133.0
    uid = "rp-obsidian"

    stats_text = (
        f"TOTAL {total} · PEAK {peak_label} ({peak}) · 12M FIELD"
        if peak > 0
        else "TOTAL 0 · 12M ACOUSTIC FIELD"
    )

    lines: list[str] = [
        f'<svg width="840" height="{svg_h}" viewBox="0 0 840 {svg_h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="12-Month Acoustic Ripples — {total} commits">',
        "  <defs>",
        f'    <linearGradient id="{uid}-chassis" x1="420" y1="0" x2="420" y2="{svg_h}" gradientUnits="userSpaceOnUse">',
        f'      <stop offset="0%" stop-color="{t["chassis_top"]}"/>',
        f'      <stop offset="100%" stop-color="{t["chassis_bot"]}"/>',
        "    </linearGradient>",
        f'    <linearGradient id="{uid}-bay" x1="420" y1="46" x2="420" y2="220" gradientUnits="userSpaceOnUse">',
        f'      <stop offset="0%" stop-color="{t["bay_top"]}"/>',
        f'      <stop offset="100%" stop-color="{t["bay_bot"]}"/>',
        "    </linearGradient>",
        f'    <radialGradient id="{uid}-led" cx="50%" cy="50%" r="50%">',
        f'      <stop offset="0%" stop-color="{t["led"]}" stop-opacity="0.68"/>',
        f'      <stop offset="100%" stop-color="{t["led"]}" stop-opacity="0"/>',
        "    </radialGradient>",
        f'    <clipPath id="{uid}-clip">',
        '      <rect x="29" y="47" width="782" height="172" rx="5"/>',
        "    </clipPath>",
        "  </defs>",
        "",
        "  <!-- Unified Warm Obsidian Anodized Chassis -->",
        f'  <rect x="0.5" y="0.5" width="839" height="{svg_h - 1}" rx="10" fill="url(#{uid}-chassis)" stroke="{t["border"]}"/>',
        "",
        "  <!-- Corner Chassis Micro-Screws -->",
        f'  <g stroke="{t["screw_stroke"]}" stroke-width="1" fill="{t["screw_fill"]}">',
        '    <circle cx="13" cy="13" r="3"/><line x1="11.2" y1="11.2" x2="14.8" y2="14.8"/>',
        '    <circle cx="827" cy="13" r="3"/><line x1="825.2" y1="14.8" x2="828.8" y2="11.2"/>',
        f'    <circle cx="13" cy="{svg_h - 13}" r="3"/><line x1="11.2" y1="{svg_h - 11.2}" x2="14.8" y2="{svg_h - 14.8}"/>',
        f'    <circle cx="827" cy="{svg_h - 13}" r="3"/><line x1="825.2" y1="{svg_h - 14.8}" x2="828.8" y2="{svg_h - 11.2}"/>',
        "  </g>",
        "",
        "  <!-- Top Telemetry Rail -->",
        f'  <line x1="28" y1="38" x2="812" y2="38" stroke="{t["rail"]}" stroke-width="1"/>',
        f'  <circle cx="34" cy="21" r="8" fill="url(#{uid}-led)">',
        '    <animate attributeName="r" values="6;10.5;6" dur="2.8s" repeatCount="indefinite"/>',
        '    <animate attributeName="opacity" values="0.38;0.9;0.38" dur="2.8s" repeatCount="indefinite"/>',
        "  </circle>",
        f'  <circle cx="34" cy="21" r="3.2" fill="{t["led"]}"/>',
        f'  <text x="46" y="24.5" fill="{t["text_primary"]}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10" letter-spacing="1.2">RP-12 // 12-MONTH ACOUSTIC RIPPLES</text>',
        f'  <text x="808" y="24.5" text-anchor="end" fill="{t["text_muted"]}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10" letter-spacing="0.9">{stats_text}</text>',
        "",
        "  <!-- Recessed Acoustic Resonance Chamber -->",
        f'  <rect x="28" y="{bay_top}" width="784" height="{bay_h}" rx="6" fill="url(#{uid}-bay)" stroke="{t["bay_stroke"]}" stroke-width="1"/>',
        f'  <g stroke="{t["grid"]}" stroke-width="0.75" stroke-dasharray="2 4">',
        f'    <line x1="36" y1="{mid_y:.1f}" x2="804" y2="{mid_y:.1f}"/>',
        f'    <line x1="36" y1="{mid_y - 42:.1f}" x2="804" y2="{mid_y - 42:.1f}"/>',
        f'    <line x1="36" y1="{mid_y + 42:.1f}" x2="804" y2="{mid_y + 42:.1f}"/>',
        "  </g>",
        "",
        "  <!-- 12-Month Scattered Acoustic Ripples (Warm Film Amber) -->",
        f'  <g clip-path="url(#{uid}-clip)">',
    ]

    y_offsets = [-28, 22, -34, 18, 30, -22, -32, 26, -18, 12, -26, 20]
    centers: list[tuple[float, float, dict[str, Any], float, str, bool]] = []

    for idx, m in enumerate(months):
        cx = 68.0 + idx * 64.0
        cy = mid_y + y_offsets[idx]
        count = m["commits"]
        ratio = (count / peak) if peak > 0 else 0.0
        is_peak = peak > 0 and ratio >= 0.85
        color = t["peak"] if is_peak else sample_gradient(t["stops"], min(1.0, ratio / 0.85))
        centers.append((cx, cy, m, ratio, color, is_peak))

    pts = " ".join(f"{cx:.1f},{cy:.1f}" for cx, cy, _, _, _, _ in centers)
    lines.append(f'    <polyline points="{pts}" fill="none" stroke="{t["grid"]}" stroke-width="1" stroke-dasharray="3 4"/>')

    for idx, (cx, cy, m, ratio, color, is_peak) in enumerate(centers):
        count = m["commits"]
        if count <= 0:
            # Subtle ambient standby ripple on quiet months so the 12-month field feels continuous
            lines.append(f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="10" fill="none" stroke="#4D3C2C" stroke-opacity="0.28" stroke-width="0.8"/>')
            lines.append(f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.2" fill="#6E553D" fill-opacity="0.65"/>')
            lines.append(
                f'    <line x1="{cx:.1f}" y1="{cy + 5:.1f}" x2="{cx:.1f}" y2="{bay_top + bay_h:.1f}" stroke="{t["grid"]}" stroke-width="0.7" stroke-dasharray="2 3"/>'
            )
            continue

        max_r = round(22 + math.pow(ratio, 0.78) * 54, 1)  # 22px .. 76px
        core_r = round(3.0 + ratio * 3.0, 1)
        num_rings = 2 if ratio < 0.4 else (3 if ratio < 0.75 else 4)
        dur = round(4.6 - ratio * 0.85, 2)

        lines.append(
            f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{max_r * 0.72:.1f}" fill="{color}" fill-opacity="0.055" stroke="{color}" stroke-opacity="0.24" stroke-width="0.85"/>'
        )
        lines.append(
            f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{max_r * 0.40:.1f}" fill="none" stroke="{color}" stroke-opacity="0.34" stroke-width="1"/>'
        )

        for r_i in range(num_rings):
            delay = round(((idx * 0.37) + (r_i * (dur / num_rings))) % dur, 2)
            sw = "1.55" if is_peak else "1.2"
            lines.append(f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{core_r}" fill="none" stroke="{color}" stroke-width="{sw}">')
            lines.append(f'      <animate attributeName="r" from="{core_r}" to="{max_r}" dur="{dur}s" begin="-{delay}s" repeatCount="indefinite"/>')
            lines.append(f'      <animate attributeName="stroke-opacity" values="0.88;0.42;0" dur="{dur}s" begin="-{delay}s" repeatCount="indefinite"/>')
            lines.append("    </circle>")

        lines.append(
            f'    <line x1="{cx:.1f}" y1="{cy + core_r + 3:.1f}" x2="{cx:.1f}" y2="{bay_top + bay_h:.1f}" stroke="{color}" stroke-opacity="0.2" stroke-width="0.8" stroke-dasharray="2 3"/>'
        )

        lines.append(f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{core_r + 3.0:.1f}" fill="{color}" fill-opacity="0.24">')
        lines.append(f'      <animate attributeName="r" values="{core_r + 1.5:.1f};{core_r + 4.5:.1f};{core_r + 1.5:.1f}" dur="2.6s" begin="-{idx * 0.2:.1f}s" repeatCount="indefinite"/>')
        lines.append("    </circle>")
        lines.append(f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{core_r}" fill="{color}"/>')

        # Show commit readout for active peak / notable months
        if is_peak or ratio >= 0.45:
            lines.append(
                f'    <text x="{cx:.1f}" y="{cy - core_r - 7:.1f}" text-anchor="middle" fill="{t["text_strong"] if is_peak else t["text_primary"]}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="8.5" font-weight="{"600" if is_peak else "500"}">{count}</text>'
            )

    lines.append("  </g>")
    lines.append("")
    lines.append("  <!-- Bottom Aligned 12-Month Scale Ruler -->")
    lines.append(f'  <g stroke="{t["tick"]}" stroke-width="0.9">')
    for cx, _, _, _, _, _ in centers:
        lines.append(f'    <line x1="{cx:.1f}" y1="{bay_top + bay_h}" x2="{cx:.1f}" y2="{bay_top + bay_h + 5}"/>')
    lines.append("  </g>")
    lines.append(
        '  <g font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="8.5" letter-spacing="0.8" text-anchor="middle">'
    )
    for cx, _, m, ratio, _, is_peak in centers:
        fill = t["peak"] if is_peak else (t["text_primary"] if m["commits"] > 0 else t["text_muted"])
        lines.append(f'    <text x="{cx:.1f}" y="{svg_h - 13}" fill="{fill}">{m["label"]}</text>')
    lines.append("  </g>")
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate unified Warm Film Amber 12-Month Acoustic Ripples SVG.")
    parser.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "Liubailu-code"))
    parser.add_argument("--out-dir", default="dist")
    parser.add_argument("--demo", action="store_true", help="Use deterministic demo data (no API call)")
    args = parser.parse_args()

    if args.demo:
        summary = build_demo_summary()
    else:
        token = os.environ.get("GH_CONTRIB_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            print("Error: GITHUB_TOKEN or GH_CONTRIB_TOKEN is required (or pass --demo).", file=sys.stderr)
            return 1
        days = fetch_calendar_days(args.user, token)
        summary = summarize_trailing_12_months(days)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    svg = render_svg(summary)
    out_path = out_dir / "contribution-ripples.svg"
    out_path.write_text(svg, encoding="utf-8")
    print(f"Wrote {out_path} ({summary['total']} commits, peak {summary['peak_label']}={summary['peak_commits']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
