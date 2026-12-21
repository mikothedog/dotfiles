"""Provide Waybar's center clock and its calendar tooltip."""

import calendar
from contextlib import closing
from datetime import date, datetime, time, timedelta
from html import escape
import json
from pathlib import Path
import sqlite3
import sys

COMPACT = Path(__file__).with_name(".compact-clock")


ACCENT = "#C86432"
PARCHMENT = "#F4F2EC"
WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN",
          "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
AGENDA_DAYS = 7
AGENDA_LIMIT = 5
DATABASE = Path.home() / ".local/share/mikocal/calendar.db"


def format_clock(now):
    if COMPACT.exists():
        light = "light.css" in (Path(__file__).resolve().parents[1] / "style.css").read_text()
        accent = "#A94516" if light else ACCENT
        colon = f'<span foreground="{accent}">:</span>'
        return f'<span size="129%">{now:%H}{colon}{now:%M}</span>'
    day = f"{WEEKDAYS[now.weekday()]} {now.day:02d} {MONTHS[now.month - 1]}"
    separator = f' <span foreground="{ACCENT}">·</span> '
    return separator.join((f"<b>{now:%H:%M}</b>", day, f"WEEK {now.isocalendar().week:02d}"))


def month_grid(today):
    lines = [
        f"<b>{MONTHS[today.month - 1]} {today.year}</b>",
        " ".join(day[:2] for day in WEEKDAYS),
    ]
    for week in calendar.Calendar().monthdayscalendar(today.year, today.month):
        cells = []
        for day in week:
            cell = f"{day:2d}" if day else "  "
            if day == today.day:
                cell = (
                    f'<span foreground="{PARCHMENT}" background="{ACCENT}"><b>{cell}</b></span>'
                )
            cells.append(cell)
        lines.append(" ".join(cells))
    return "\n".join(lines)


def agenda(db, now):
    today = now.date()
    end = today + timedelta(days=AGENDA_DAYS)
    until = datetime.combine(end, time.min).timestamp()
    # The read transaction keeps recurrence coverage and events on the same snapshot.
    db.execute("BEGIN")
    has_series, first_cached, end_cached = db.execute(
        """
        SELECT EXISTS(SELECT 1 FROM recurring_series), recurrence_from, recurrence_until
        FROM (SELECT 'primary' AS calendar_id) AS calendar
        LEFT JOIN sync_metadata USING (calendar_id)
        """
    ).fetchone()
    rows = db.execute(
        """
        SELECT title, event_date, start_utc
        FROM events
        WHERE deleted = 0
          AND ((event_date < :end AND end_date > :today)
               OR (start_utc < :until AND end_utc > :now))
        """,
        {"today": today.isoformat(), "end": end.isoformat(),
         "now": now.timestamp(), "until": until},
    )

    upcoming = []
    for title, event_date, start_utc in rows:
        if event_date is not None:
            event_day = max(today, date.fromisoformat(event_date))
            starts = datetime.combine(event_day, time.min).timestamp()
            when = "all day"
        else:
            local_start = datetime.fromtimestamp(start_utc)
            event_day = max(today, local_start.date())
            starts = start_utc
            when = "in progress" if starts <= now.timestamp() else f"{local_start:%H:%M}"

        # Keep each event on one line and escape the database text for Pango.
        title = " ".join(title.split())
        title = "".join(char for char in title if ord(char) >= 32)
        if len(title) > 64:
            title = title[:61] + "..."
        label = f"{WEEKDAYS[event_day.weekday()]} {event_day.day:02d} {MONTHS[event_day.month - 1]}"
        line = f"{label} · {when} · {escape(title)}"
        upcoming.append((event_day, event_date is None, starts, line))

    lines = [event[3] for event in sorted(upcoming)[:AGENDA_LIMIT]]
    if len(upcoming) > AGENDA_LIMIT:
        lines.append(f"+{len(upcoming) - AGENDA_LIMIT} more")

    if has_series and (
        not first_cached or not end_cached
        or first_cached > today.isoformat() or end_cached < end.isoformat()
    ):
        lines.append("Recurring event coverage is incomplete")
    return "\n".join(lines) if lines else "No upcoming events"


def format_agenda(database, now):
    try:
        # Read committed WAL data when mikocal has the database open.
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=0.2)) as db:
            return agenda(db, now)
    except (OSError, sqlite3.Error, ValueError, OverflowError):
        return "Agenda unavailable"


def format_uptime():
    try:
        seconds = int(float(Path("/proc/uptime").read_text().split()[0]))
    except (OSError, IndexError, ValueError, OverflowError):
        return "Uptime unavailable"
    days, minutes = divmod(seconds // 60, 24 * 60)
    hours, minutes = divmod(minutes, 60)
    elapsed = f"{hours}h {minutes:02d}m"
    return f"Uptime · {days}d {elapsed}" if days else f"Uptime · {elapsed}"


def main():
    if sys.argv[1:] == ["toggle"]:
        if COMPACT.exists():
            COMPACT.unlink()
        else:
            COMPACT.touch()
        return
    now = datetime.now().astimezone()
    tooltip = "\n\n".join((
        month_grid(now.date()),
        f"<b>Upcoming events · next {AGENDA_DAYS} days</b>\n{format_agenda(DATABASE, now)}",
        format_uptime(),
    ))
    print(json.dumps({"text": format_clock(now), "tooltip": tooltip,
                      "class": "compact" if COMPACT.exists() else "full"}), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["watch"]:
        from watch import watch_files
        watch_files([COMPACT, COMPACT.parent.parent / "style.css"], main, minute=True)
    else:
        main()
