"""ICS 日历文件生成：将宣讲会导出为 .ics。"""
from __future__ import annotations

from datetime import datetime, timedelta

from backend.models.event import Event


def _fmt(dt: datetime | None) -> str:
    if dt is None:
        return ""
    return dt.strftime("%Y%m%dT%H%M%S")


def event_to_ics(event: Event) -> str:
    """单个宣讲会转为 ICS 内容。"""
    start = event.start_time
    end = event.end_time or (start + timedelta(hours=2) if start else start)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//JobRadar//Event//CN",
        "BEGIN:VEVENT",
        f"UID:jobradar-event-{event.id}@jobradar.local",
        f"DTSTAMP:{_fmt(datetime.now())}",
    ]
    if start:
        lines.append(f"DTSTART:{_fmt(start)}")
    if end:
        lines.append(f"DTEND:{_fmt(end)}")
    lines.extend(
        [
            f"SUMMARY:{event.title}",
            f"LOCATION:{event.location}",
            f"DESCRIPTION:{event.description or ''}",
            "END:VEVENT",
            "END:VCALENDAR",
        ]
    )
    return "\r\n".join(lines)


def events_to_ics(events: list[Event]) -> str:
    """多个宣讲会合并为一个 ICS 文件。"""
    header = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//JobRadar//Events//CN",
        "CALSCALE:GREGORIAN",
    ]
    body: list[str] = []
    for event in events:
        start = event.start_time
        end = event.end_time or (start + timedelta(hours=2) if start else start)
        body.extend(
            [
                "BEGIN:VEVENT",
                f"UID:jobradar-event-{event.id}@jobradar.local",
                f"DTSTAMP:{_fmt(datetime.now())}",
            ]
        )
        if start:
            body.append(f"DTSTART:{_fmt(start)}")
        if end:
            body.append(f"DTEND:{_fmt(end)}")
        body.extend(
            [
                f"SUMMARY:{event.title}",
                f"LOCATION:{event.location}",
                f"DESCRIPTION:{event.description or ''}",
                "END:VEVENT",
            ]
        )
    return "\r\n".join(header + body + ["END:VCALENDAR"])
