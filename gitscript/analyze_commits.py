"""
Commit Analyzer — reads commits.json and generates an Excel report
with code quality metrics and estimated development hours.

Output: git_commit_analysis.xlsx
"""

import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

INPUT_FILE = "commits.json"
OUTPUT_FILE = "git_commit_analysis.xlsx"

SESSION_GAP_HOURS = 2
LINES_PER_HOUR_ESTIMATE = 40

LANG_MAP = {
    ".java": "Java", ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript",
    ".tsx": "React/TSX", ".jsx": "React/JSX", ".svelte": "Svelte", ".html": "HTML",
    ".css": "CSS", ".scss": "SCSS", ".sql": "SQL", ".xml": "XML", ".yml": "YAML",
    ".yaml": "YAML", ".json": "JSON", ".md": "Markdown", ".sh": "Shell",
    ".ps1": "PowerShell", ".kt": "Kotlin", ".go": "Go", ".rs": "Rust",
    ".rb": "Ruby", ".php": "PHP", ".c": "C", ".cpp": "C++", ".h": "C/C++ Header",
    ".cs": "C#", ".swift": "Swift", ".dart": "Dart", ".vue": "Vue",
    ".gradle": "Gradle", ".properties": "Properties", ".toml": "TOML",
    ".tf": "Terraform", ".dockerfile": "Docker", ".proto": "Protobuf",
}

QUALITY_KEYWORDS = {
    "positive": [
        "refactor", "clean", "optimize", "improve", "fix bug", "test",
        "unit test", "integration test", "documentation", "security",
        "validate", "error handling", "review", "lint", "format",
    ],
    "negative": [
        "hotfix", "hack", "workaround", "todo", "fixme", "quick fix",
        "wip", "broken", "revert", "temp", "dirty",
    ],
}

COMMIT_SIZE_THRESHOLDS = {
    "Tiny (1-10 lines)": (1, 10),
    "Small (11-50 lines)": (11, 50),
    "Medium (51-200 lines)": (51, 200),
    "Large (201-500 lines)": (201, 500),
    "Very Large (500+ lines)": (501, float("inf")),
}

# ── Style constants ──────────────────────────────────────────────────

HEADER_FILL = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
HEADER_FONT = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
ALT_ROW_FILL = PatternFill(start_color="F2F7FB", end_color="F2F7FB", fill_type="solid")
TITLE_FONT = Font(name="Calibri", bold=True, size=14, color="1F4E79")
SUBTITLE_FONT = Font(name="Calibri", bold=True, size=11, color="2E75B6")
NUMBER_FORMAT_PCT = "0.0%"
NUMBER_FORMAT_HOURS = "0.0"
THIN_BORDER = Border(
    left=Side(style="thin", color="D9E2F3"),
    right=Side(style="thin", color="D9E2F3"),
    top=Side(style="thin", color="D9E2F3"),
    bottom=Side(style="thin", color="D9E2F3"),
)


def load_commits(path: str) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if isinstance(data, dict):
        data = [data]
    for c in data:
        c["_dt"] = datetime.fromisoformat(c["date"])
    return sorted(data, key=lambda x: x["_dt"])


def detect_language(filepath: str) -> str:
    name = filepath.lower()
    if "dockerfile" in name:
        return "Docker"
    ext = Path(filepath).suffix.lower()
    return LANG_MAP.get(ext, "Other")


def score_commit_quality(commit: dict) -> tuple[float, str]:
    """Rate commit quality 0-100 based on heuristics."""
    score = 50.0
    reasons = []

    subject = (commit.get("subject") or "").lower()
    body = (commit.get("body") or "").lower()
    combined = f"{subject} {body}"

    # Message quality
    msg_len = len(commit.get("subject", ""))
    if msg_len == 0:
        score -= 20
        reasons.append("empty message")
    elif msg_len < 10:
        score -= 10
        reasons.append("very short message")
    elif 20 <= msg_len <= 72:
        score += 10
        reasons.append("good message length")

    if body.strip():
        score += 5
        reasons.append("has body description")

    for kw in QUALITY_KEYWORDS["positive"]:
        if kw in combined:
            score += 5
            reasons.append(f"+{kw}")
    for kw in QUALITY_KEYWORDS["negative"]:
        if kw in combined:
            score -= 5
            reasons.append(f"-{kw}")

    # Commit size (prefer small, focused commits)
    total_changes = commit.get("insertions", 0) + commit.get("deletions", 0)
    if 1 <= total_changes <= 50:
        score += 10
        reasons.append("small focused commit")
    elif 51 <= total_changes <= 200:
        score += 5
        reasons.append("medium commit")
    elif total_changes > 500:
        score -= 10
        reasons.append("very large commit")

    # File count (prefer fewer files per commit)
    files_changed = commit.get("files_changed", 0)
    if 1 <= files_changed <= 5:
        score += 5
    elif files_changed > 15:
        score -= 10
        reasons.append("too many files changed")

    # Conventional commit format bonus
    if re.match(r"^(feat|fix|refactor|test|docs|chore|style|perf|ci|build)(\(.*?\))?:", subject):
        score += 10
        reasons.append("conventional commit format")

    return max(0, min(100, score)), "; ".join(reasons[:5])


def estimate_work_sessions(commits: list[dict]) -> list[dict]:
    """Group commits into work sessions based on time gaps."""
    if not commits:
        return []

    sessions = []
    current_session = {"start": commits[0]["_dt"], "commits": [commits[0]]}

    for c in commits[1:]:
        gap = (c["_dt"] - current_session["commits"][-1]["_dt"]).total_seconds() / 3600
        if gap > SESSION_GAP_HOURS:
            current_session["end"] = current_session["commits"][-1]["_dt"]
            sessions.append(current_session)
            current_session = {"start": c["_dt"], "commits": [c]}
        else:
            current_session["commits"].append(c)

    current_session["end"] = current_session["commits"][-1]["_dt"]
    sessions.append(current_session)

    for s in sessions:
        duration = (s["end"] - s["start"]).total_seconds() / 3600
        total_lines = sum(c.get("insertions", 0) + c.get("deletions", 0) for c in s["commits"])
        code_hours = total_lines / LINES_PER_HOUR_ESTIMATE
        s["duration_hours"] = max(duration, 0.5)
        s["estimated_hours"] = max(s["duration_hours"], code_hours)
        s["total_lines"] = total_lines

    return sessions


def style_header_row(ws, row_num: int, max_col: int):
    for col in range(1, max_col + 1):
        cell = ws.cell(row=row_num, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER


def style_data_rows(ws, start_row: int, end_row: int, max_col: int):
    for row in range(start_row, end_row + 1):
        for col in range(1, max_col + 1):
            cell = ws.cell(row=row, column=col)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if (row - start_row) % 2 == 1:
                cell.fill = ALT_ROW_FILL


def auto_width(ws, max_col: int, max_width: int = 40):
    for col in range(1, max_col + 1):
        max_len = 0
        for row in ws.iter_rows(min_col=col, max_col=col, values_only=False):
            for cell in row:
                val = str(cell.value) if cell.value else ""
                max_len = max(max_len, min(len(val), max_width))
        ws.column_dimensions[get_column_letter(col)].width = max_len + 3


def write_title(ws, title: str, row: int = 1):
    ws.cell(row=row, column=1, value=title).font = TITLE_FONT


# ── Sheet builders ───────────────────────────────────────────────────

def build_commit_log(wb: Workbook, commits: list[dict]):
    ws = wb.create_sheet("Commit Log")

    headers = [
        "Date", "Time", "Repo", "Branch", "Subject", "Files Changed",
        "Insertions", "Deletions", "Net Lines", "Quality Score", "Quality Notes"
    ]
    write_title(ws, "Detailed Commit Log", 1)
    for col, h in enumerate(headers, 1):
        ws.cell(row=3, column=col, value=h)
    style_header_row(ws, 3, len(headers))

    for i, c in enumerate(commits):
        row = i + 4
        score, notes = score_commit_quality(c)
        net = c.get("insertions", 0) - c.get("deletions", 0)
        ws.cell(row=row, column=1, value=c["_dt"].strftime("%Y-%m-%d"))
        ws.cell(row=row, column=2, value=c["_dt"].strftime("%H:%M"))
        ws.cell(row=row, column=3, value=c.get("repo", ""))
        ws.cell(row=row, column=4, value=c.get("branch", ""))
        ws.cell(row=row, column=5, value=c.get("subject", ""))
        ws.cell(row=row, column=6, value=c.get("files_changed", 0))
        ws.cell(row=row, column=7, value=c.get("insertions", 0))
        ws.cell(row=row, column=8, value=c.get("deletions", 0))
        ws.cell(row=row, column=9, value=net)
        ws.cell(row=row, column=10, value=round(score, 1))
        ws.cell(row=row, column=11, value=notes)

        # Color-code quality score
        cell = ws.cell(row=row, column=10)
        if score >= 70:
            cell.font = Font(color="006100", bold=True)
            cell.fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
        elif score >= 50:
            cell.font = Font(color="9C6500", bold=True)
            cell.fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
        else:
            cell.font = Font(color="9C0006", bold=True)
            cell.fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")

    style_data_rows(ws, 4, 3 + len(commits), len(headers))
    auto_width(ws, len(headers))
    ws.freeze_panes = "A4"


def build_summary(wb: Workbook, commits: list[dict], sessions: list[dict]):
    ws = wb.create_sheet("Summary Dashboard")
    write_title(ws, "Development Activity Summary — Jan to Apr 2026", 1)

    total_insertions = sum(c.get("insertions", 0) for c in commits)
    total_deletions = sum(c.get("deletions", 0) for c in commits)
    total_hours = sum(s["estimated_hours"] for s in sessions)
    avg_quality = sum(score_commit_quality(c)[0] for c in commits) / max(len(commits), 1)
    repos = set(c.get("repo", "") for c in commits)
    all_files = []
    for c in commits:
        all_files.extend(c.get("files", []))
    langs = defaultdict(int)
    for f in all_files:
        langs[detect_language(f)] += 1

    metrics = [
        ("Total Commits", len(commits)),
        ("Repositories", len(repos)),
        ("Total Work Sessions", len(sessions)),
        ("Estimated Total Hours", round(total_hours, 1)),
        ("Total Lines Added", total_insertions),
        ("Total Lines Deleted", total_deletions),
        ("Net Lines of Code", total_insertions - total_deletions),
        ("Average Quality Score", f"{avg_quality:.1f} / 100"),
        ("Avg Commits per Day", round(len(commits) / max(1, 120), 1)),
        ("Avg Lines per Commit", round((total_insertions + total_deletions) / max(len(commits), 1), 1)),
    ]

    ws.cell(row=3, column=1, value="Metric").font = SUBTITLE_FONT
    ws.cell(row=3, column=2, value="Value").font = SUBTITLE_FONT
    style_header_row(ws, 3, 2)

    for i, (metric, value) in enumerate(metrics):
        ws.cell(row=4 + i, column=1, value=metric)
        ws.cell(row=4 + i, column=2, value=value)
    style_data_rows(ws, 4, 3 + len(metrics), 2)

    # Language breakdown
    lang_start = 4 + len(metrics) + 2
    ws.cell(row=lang_start, column=1, value="Language Breakdown").font = SUBTITLE_FONT
    ws.cell(row=lang_start + 1, column=1, value="Language")
    ws.cell(row=lang_start + 1, column=2, value="Files Touched")
    ws.cell(row=lang_start + 1, column=3, value="Percentage")
    style_header_row(ws, lang_start + 1, 3)

    sorted_langs = sorted(langs.items(), key=lambda x: x[1], reverse=True)
    total_files = sum(langs.values()) or 1
    for i, (lang, count) in enumerate(sorted_langs):
        row = lang_start + 2 + i
        ws.cell(row=row, column=1, value=lang)
        ws.cell(row=row, column=2, value=count)
        pct_cell = ws.cell(row=row, column=3, value=count / total_files)
        pct_cell.number_format = NUMBER_FORMAT_PCT

    if sorted_langs:
        style_data_rows(ws, lang_start + 2, lang_start + 1 + len(sorted_langs), 3)

    auto_width(ws, 3, 30)
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 20


def build_weekly_breakdown(wb: Workbook, commits: list[dict], sessions: list[dict]):
    ws = wb.create_sheet("Weekly Breakdown")
    write_title(ws, "Weekly Development Breakdown", 1)

    weeks = defaultdict(lambda: {"commits": 0, "insertions": 0, "deletions": 0, "hours": 0.0, "quality_sum": 0.0})

    for c in commits:
        iso_cal = c["_dt"].isocalendar()
        week_key = f"{iso_cal.year}-W{iso_cal.week:02d}"
        weeks[week_key]["commits"] += 1
        weeks[week_key]["insertions"] += c.get("insertions", 0)
        weeks[week_key]["deletions"] += c.get("deletions", 0)
        weeks[week_key]["quality_sum"] += score_commit_quality(c)[0]

    for s in sessions:
        iso_cal = s["start"].isocalendar()
        week_key = f"{iso_cal.year}-W{iso_cal.week:02d}"
        weeks[week_key]["hours"] += s["estimated_hours"]

    headers = ["Week", "Commits", "Lines Added", "Lines Deleted", "Net Lines", "Est. Hours", "Avg Quality"]
    for col, h in enumerate(headers, 1):
        ws.cell(row=3, column=col, value=h)
    style_header_row(ws, 3, len(headers))

    sorted_weeks = sorted(weeks.items())
    for i, (week, data) in enumerate(sorted_weeks):
        row = 4 + i
        avg_q = data["quality_sum"] / max(data["commits"], 1)
        ws.cell(row=row, column=1, value=week)
        ws.cell(row=row, column=2, value=data["commits"])
        ws.cell(row=row, column=3, value=data["insertions"])
        ws.cell(row=row, column=4, value=data["deletions"])
        ws.cell(row=row, column=5, value=data["insertions"] - data["deletions"])
        hours_cell = ws.cell(row=row, column=6, value=round(data["hours"], 1))
        hours_cell.number_format = NUMBER_FORMAT_HOURS
        ws.cell(row=row, column=7, value=round(avg_q, 1))

    if sorted_weeks:
        style_data_rows(ws, 4, 3 + len(sorted_weeks), len(headers))

        # Commits per week bar chart
        chart = BarChart()
        chart.type = "col"
        chart.title = "Commits per Week"
        chart.y_axis.title = "Commits"
        chart.x_axis.title = "Week"
        chart.style = 10
        cats = Reference(ws, min_col=1, min_row=4, max_row=3 + len(sorted_weeks))
        vals = Reference(ws, min_col=2, min_row=3, max_row=3 + len(sorted_weeks))
        chart.add_data(vals, titles_from_data=True)
        chart.set_categories(cats)
        chart.shape = 4
        chart.width = 20
        chart.height = 12
        ws.add_chart(chart, "I3")

        # Hours per week line chart
        chart2 = LineChart()
        chart2.title = "Estimated Hours per Week"
        chart2.y_axis.title = "Hours"
        chart2.style = 10
        vals2 = Reference(ws, min_col=6, min_row=3, max_row=3 + len(sorted_weeks))
        chart2.add_data(vals2, titles_from_data=True)
        chart2.set_categories(cats)
        chart2.width = 20
        chart2.height = 12
        ws.add_chart(chart2, "I20")

    auto_width(ws, len(headers))
    ws.freeze_panes = "A4"


def build_repo_breakdown(wb: Workbook, commits: list[dict]):
    ws = wb.create_sheet("Per Repository")
    write_title(ws, "Repository Breakdown", 1)

    repos = defaultdict(lambda: {"commits": 0, "insertions": 0, "deletions": 0, "quality_sum": 0.0, "files": set()})
    for c in commits:
        r = c.get("repo", "unknown")
        repos[r]["commits"] += 1
        repos[r]["insertions"] += c.get("insertions", 0)
        repos[r]["deletions"] += c.get("deletions", 0)
        repos[r]["quality_sum"] += score_commit_quality(c)[0]
        for f in c.get("files", []):
            repos[r]["files"].add(f)

    headers = ["Repository", "Commits", "Lines Added", "Lines Deleted", "Net Lines", "Unique Files", "Avg Quality"]
    for col, h in enumerate(headers, 1):
        ws.cell(row=3, column=col, value=h)
    style_header_row(ws, 3, len(headers))

    sorted_repos = sorted(repos.items(), key=lambda x: x[1]["commits"], reverse=True)
    for i, (repo, data) in enumerate(sorted_repos):
        row = 4 + i
        avg_q = data["quality_sum"] / max(data["commits"], 1)
        ws.cell(row=row, column=1, value=repo)
        ws.cell(row=row, column=2, value=data["commits"])
        ws.cell(row=row, column=3, value=data["insertions"])
        ws.cell(row=row, column=4, value=data["deletions"])
        ws.cell(row=row, column=5, value=data["insertions"] - data["deletions"])
        ws.cell(row=row, column=6, value=len(data["files"]))
        ws.cell(row=row, column=7, value=round(avg_q, 1))

    if sorted_repos:
        style_data_rows(ws, 4, 3 + len(sorted_repos), len(headers))

    auto_width(ws, len(headers))
    ws.freeze_panes = "A4"


def build_daily_heatmap(wb: Workbook, commits: list[dict]):
    ws = wb.create_sheet("Daily Activity")
    write_title(ws, "Daily Commit Activity", 1)

    daily = defaultdict(int)
    for c in commits:
        day_key = c["_dt"].strftime("%Y-%m-%d")
        daily[day_key] += 1

    headers = ["Date", "Day of Week", "Commits", "Activity Level"]
    for col, h in enumerate(headers, 1):
        ws.cell(row=3, column=col, value=h)
    style_header_row(ws, 3, len(headers))

    sorted_days = sorted(daily.items())
    max_commits = max(daily.values()) if daily else 1

    for i, (day, count) in enumerate(sorted_days):
        row = 4 + i
        dt = datetime.strptime(day, "%Y-%m-%d")
        ws.cell(row=row, column=1, value=day)
        ws.cell(row=row, column=2, value=dt.strftime("%A"))
        ws.cell(row=row, column=3, value=count)

        intensity = count / max_commits
        if intensity >= 0.75:
            level = "High"
            fill = PatternFill(start_color="006100", end_color="006100", fill_type="solid")
            font = Font(color="FFFFFF", bold=True)
        elif intensity >= 0.4:
            level = "Medium"
            fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
            font = Font(color="9C6500")
        else:
            level = "Low"
            fill = PatternFill(start_color="F2F7FB", end_color="F2F7FB", fill_type="solid")
            font = Font(color="1F4E79")

        cell = ws.cell(row=row, column=4, value=level)
        cell.fill = fill
        cell.font = font

    if sorted_days:
        style_data_rows(ws, 4, 3 + len(sorted_days), len(headers))

    auto_width(ws, len(headers))
    ws.freeze_panes = "A4"


def build_hour_distribution(wb: Workbook, commits: list[dict]):
    ws = wb.create_sheet("Time Distribution")
    write_title(ws, "Commits by Hour of Day", 1)

    hourly = defaultdict(int)
    for c in commits:
        hourly[c["_dt"].hour] += 1

    headers = ["Hour", "Commits", "Time Block"]
    for col, h in enumerate(headers, 1):
        ws.cell(row=3, column=col, value=h)
    style_header_row(ws, 3, len(headers))

    for hour in range(24):
        row = 4 + hour
        if 6 <= hour < 12:
            block = "Morning"
        elif 12 <= hour < 17:
            block = "Afternoon"
        elif 17 <= hour < 21:
            block = "Evening"
        else:
            block = "Night"

        ws.cell(row=row, column=1, value=f"{hour:02d}:00")
        ws.cell(row=row, column=2, value=hourly.get(hour, 0))
        ws.cell(row=row, column=3, value=block)

    style_data_rows(ws, 4, 27, len(headers))

    # Bar chart
    chart = BarChart()
    chart.type = "col"
    chart.title = "Commits by Hour of Day"
    chart.y_axis.title = "Commits"
    chart.x_axis.title = "Hour"
    chart.style = 10
    cats = Reference(ws, min_col=1, min_row=4, max_row=27)
    vals = Reference(ws, min_col=2, min_row=3, max_row=27)
    chart.add_data(vals, titles_from_data=True)
    chart.set_categories(cats)
    chart.width = 22
    chart.height = 14
    ws.add_chart(chart, "E3")

    auto_width(ws, len(headers))


def build_quality_analysis(wb: Workbook, commits: list[dict]):
    ws = wb.create_sheet("Quality Analysis")
    write_title(ws, "Code Quality Deep Dive", 1)

    scores = [score_commit_quality(c) for c in commits]
    quality_dist = {"Excellent (80-100)": 0, "Good (60-79)": 0, "Fair (40-59)": 0, "Needs Work (0-39)": 0}

    for score, _ in scores:
        if score >= 80:
            quality_dist["Excellent (80-100)"] += 1
        elif score >= 60:
            quality_dist["Good (60-79)"] += 1
        elif score >= 40:
            quality_dist["Fair (40-59)"] += 1
        else:
            quality_dist["Needs Work (0-39)"] += 1

    headers = ["Quality Tier", "Count", "Percentage"]
    for col, h in enumerate(headers, 1):
        ws.cell(row=3, column=col, value=h)
    style_header_row(ws, 3, len(headers))

    total = len(commits) or 1
    for i, (tier, count) in enumerate(quality_dist.items()):
        row = 4 + i
        ws.cell(row=row, column=1, value=tier)
        ws.cell(row=row, column=2, value=count)
        pct_cell = ws.cell(row=row, column=3, value=count / total)
        pct_cell.number_format = NUMBER_FORMAT_PCT

    style_data_rows(ws, 4, 7, len(headers))

    if any(quality_dist.values()):
        chart = PieChart()
        chart.title = "Quality Distribution"
        chart.style = 10
        cats = Reference(ws, min_col=1, min_row=4, max_row=7)
        vals = Reference(ws, min_col=2, min_row=3, max_row=7)
        chart.add_data(vals, titles_from_data=True)
        chart.set_categories(cats)
        chart.width = 16
        chart.height = 12
        chart.dataLabels = DataLabelList()
        chart.dataLabels.showPercent = True
        ws.add_chart(chart, "E3")

    # Commit size distribution
    size_start = 10
    ws.cell(row=size_start, column=1, value="Commit Size Distribution").font = SUBTITLE_FONT
    ws.cell(row=size_start + 1, column=1, value="Size Category")
    ws.cell(row=size_start + 1, column=2, value="Count")
    style_header_row(ws, size_start + 1, 2)

    size_dist = defaultdict(int)
    for c in commits:
        total_changes = c.get("insertions", 0) + c.get("deletions", 0)
        for label, (lo, hi) in COMMIT_SIZE_THRESHOLDS.items():
            if lo <= total_changes <= hi:
                size_dist[label] += 1
                break
        else:
            if total_changes == 0:
                size_dist["Empty (0 lines)"] = size_dist.get("Empty (0 lines)", 0) + 1

    for i, (label, count) in enumerate(size_dist.items()):
        row = size_start + 2 + i
        ws.cell(row=row, column=1, value=label)
        ws.cell(row=row, column=2, value=count)

    if size_dist:
        style_data_rows(ws, size_start + 2, size_start + 1 + len(size_dist), 2)

    auto_width(ws, 3)


def build_work_sessions(wb: Workbook, sessions: list[dict]):
    ws = wb.create_sheet("Work Sessions")
    write_title(ws, "Estimated Work Sessions & Hours", 1)

    headers = ["Session #", "Date", "Start", "End", "Commits", "Lines Changed", "Est. Hours"]
    for col, h in enumerate(headers, 1):
        ws.cell(row=3, column=col, value=h)
    style_header_row(ws, 3, len(headers))

    total_hours = 0.0
    for i, s in enumerate(sessions):
        row = 4 + i
        ws.cell(row=row, column=1, value=i + 1)
        ws.cell(row=row, column=2, value=s["start"].strftime("%Y-%m-%d"))
        ws.cell(row=row, column=3, value=s["start"].strftime("%H:%M"))
        ws.cell(row=row, column=4, value=s["end"].strftime("%H:%M"))
        ws.cell(row=row, column=5, value=len(s["commits"]))
        ws.cell(row=row, column=6, value=s["total_lines"])
        hours_cell = ws.cell(row=row, column=7, value=round(s["estimated_hours"], 1))
        hours_cell.number_format = NUMBER_FORMAT_HOURS
        total_hours += s["estimated_hours"]

    if sessions:
        style_data_rows(ws, 4, 3 + len(sessions), len(headers))

        # Total row
        total_row = 4 + len(sessions)
        ws.cell(row=total_row, column=1, value="TOTAL").font = Font(bold=True)
        ws.cell(row=total_row, column=5, value=sum(len(s["commits"]) for s in sessions)).font = Font(bold=True)
        ws.cell(row=total_row, column=6, value=sum(s["total_lines"] for s in sessions)).font = Font(bold=True)
        total_cell = ws.cell(row=total_row, column=7, value=round(total_hours, 1))
        total_cell.font = Font(bold=True)
        total_cell.number_format = NUMBER_FORMAT_HOURS

    auto_width(ws, len(headers))
    ws.freeze_panes = "A4"


def main():
    input_path = INPUT_FILE
    if len(sys.argv) > 1:
        input_path = sys.argv[1]

    if not Path(input_path).exists():
        print(f"ERROR: {input_path} not found. Run pull_commits.ps1 first.")
        sys.exit(1)

    print(f"Loading commits from {input_path}...")
    commits = load_commits(input_path)
    print(f"Loaded {len(commits)} commits.")

    if not commits:
        print("No commits found. Nothing to analyze.")
        sys.exit(0)

    sessions = estimate_work_sessions(commits)
    print(f"Identified {len(sessions)} work sessions.")

    wb = Workbook()
    wb.remove(wb.active)

    build_summary(wb, commits, sessions)
    build_commit_log(wb, commits)
    build_weekly_breakdown(wb, commits, sessions)
    build_repo_breakdown(wb, commits)
    build_daily_heatmap(wb, commits)
    build_hour_distribution(wb, commits)
    build_quality_analysis(wb, commits)
    build_work_sessions(wb, sessions)

    wb.save(OUTPUT_FILE)
    print(f"\nExcel report saved: {OUTPUT_FILE}")
    print("Sheets: Summary Dashboard, Commit Log, Weekly Breakdown, Per Repository,")
    print("        Daily Activity, Time Distribution, Quality Analysis, Work Sessions")


if __name__ == "__main__":
    main()
