"""Rules that clean silver's rows before they are written.

They fix what TBA sends in the wrong form, drop what is not data, and leave real oddities,
such as ties with a winner. Corrections to single records are in `overrides`.
"""

import html
import json
import logging
import re
import string
from collections import Counter, defaultdict
from collections.abc import Callable, Hashable, Iterable
from datetime import UTC, date, datetime, timedelta
from statistics import median
from typing import Any
from zoneinfo import ZoneInfo

from . import overrides, places
from .tables import Row

logger = logging.getLogger(__name__)

type Tables = dict[str, list[Row]]  # by name, without `silver.`

_DAY = timedelta(days=1)
_HOUR = timedelta(hours=1)


# Text

_INVISIBLE = re.compile("[\u200b\u200e\u200f\u2060\ufeff]")
_PLACEHOLDERS = {"n/a", "na", "none", "null", "tba", "tbd", "unknown", "\\n"}


def _text(value: str | None) -> str | None:
    """Without extra spaces, invisible characters or HTML escapes. Null if empty."""
    if value is None:
        return None
    value = _INVISIBLE.sub("", html.unescape(value))
    return " ".join(value.split()) or None


def _name(value: str | None) -> str | None:
    """Text, or null if it only stands in for a name."""
    value = _text(value)
    if value is None or value.lower() in _PLACEHOLDERS:
        return None
    return None if all(char in string.punctuation for char in value) else value


_URL = re.compile(
    r"https?://(?:[\w-]+\.)+[^\W\d]{2,}(?::\d+)?(?:[/?#]\S*)?", re.IGNORECASE
)


def _website(value: str | None) -> str | None:
    """The first URL in `value`, repaired, or null if there is none."""
    if (value := _text(value)) is None:
        return None
    value = re.sub(r"(https?):/{2,}\s*", r"\1://", value, flags=re.IGNORECASE)
    value = re.sub(r"^(?:https?://)+(?=https?://)", "", value, flags=re.IGNORECASE)
    if "://" not in value:
        value = f"http://{value}"
    url = value.split()[0].rstrip(",;")
    return url if _URL.fullmatch(url) else None


def _postal_code(value: str | None, country: str | None) -> str | None:
    value = _name(value)
    if value is None or "missing" in value or re.fullmatch(r"0+|9{5,}", value):
        return None
    if country == "Canada":
        code = re.sub(r"[^0-9A-Z]", "", value.upper())
        if re.fullmatch(r"(?:[A-Z]\d){3}", code):
            return f"{code[:3]} {code[3:]}"
        if re.fullmatch(r"\d{5}", code):  # a US zip code
            return None
    return value


def _city(value: str | None) -> str | None:
    value = _text(value)
    return value and (value.rstrip(" ,") or None)


def _address(value: str | None, venue: str | None, country: str | None) -> str | None:
    """The address's lines, without the venue, which comes first in most."""
    lines = [line for part in (value or "").splitlines() if (line := _text(part))]
    lines = [
        line
        for line in lines
        if "missing)" not in line and not re.match(r"https?://\S*map", line)
    ]
    while venue and lines and lines[0].casefold() == venue.casefold():
        lines.pop(0)
    return "\n".join(lines) if lines and lines != [country] else None


# Keys


def _team_key(value: str | None) -> str | None:
    """`frc0121`, `frc58 /` and `frc3606*` as `frc121`, `frc58` and `frc3606`."""
    match = re.fullmatch(r"frc0*([1-9]\d*)([A-Za-z]?)[^0-9A-Za-z]*", value or "")
    return f"frc{match[1]}{match[2].upper()}" if match else None


def base_team_key(team_key: str | None) -> str | None:
    """The team that enters a robot: `frc254` for its second robot, `frc254B`."""
    return team_key and team_key.rstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ")


_VIDEO = re.compile(
    r"(?:https?://(?:www\.)?(?:youtu\.be/|youtube\.com/(?:watch\?v=|live/)))?"
    # A YouTube ID encodes 64 bits, so only some characters can be last.
    r"([\w-]{10}[AEIMQUYcgkosw048])(?:[?&](.*))?",
    re.ASCII,
)
_START = re.compile(r"(?:^|&)t=(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?(?:&|$)")


def _video(value: str) -> tuple[str, int | None] | None:
    """The ID and start, in seconds, from a YouTube key or URL. None if it has no ID."""
    match = _VIDEO.fullmatch(value.strip())
    if match is None:
        return None
    start = _START.search(match[2] or "")
    if start is None or not any(start.groups()):
        return match[1], None
    hours, minutes, seconds = (int(part or 0) for part in start.groups())
    return match[1], hours * 3600 + minutes * 60 + seconds


# Rows


def _override(row: Row, key: Hashable, changes: dict[Any, dict[str, Any]]) -> None:
    for column, (wrong, right) in changes.get(key, {}).items():
        if row[column] == wrong:
            row[column] = right
        else:
            _outdated(f"{key} {column}")


def _outdated(what: str) -> None:
    logger.warning("override no longer matches TBA, so not applied: %s", what)


def _place(row: Row) -> None:
    row["country"] = places.country(row["country"])
    row["state_prov"] = places.state(row["state_prov"], row["country"], row["city"])
    row["postal_code"] = _postal_code(row["postal_code"], row["country"])
    country, state = row["country"], row["state_prov"]
    if (country and not places.is_known_country(country)) or (
        state and places.is_code(state)
    ):
        logger.warning(
            "%s: new country or state, so check if `places` needs it: %r, %r",
            row.get("event_key") or row["team_key"],
            country,
            state,
        )


def _unique(rows: Iterable[Row], key: Callable[[Row], Hashable]) -> list[Row]:
    """The first row with each key."""
    first: dict[Hashable, Row] = {}
    for row in rows:
        first.setdefault(key(row), row)
    return list(first.values())


def _group(rows: Iterable[Row], *columns: str) -> dict[Any, list[Row]]:
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[column] for column in columns)].append(row)
    return groups


def clean_team(row: Row) -> Row:
    for column in ("nickname", "name", "school_name"):
        row[column] = _name(row[column])
    row["city"] = _city(row["city"])
    for column in ("state_prov", "country"):
        row[column] = _text(row[column])
    _override(row, row["team_key"], overrides.TEAMS)
    _place(row)
    # Some teams gave a street address, but 100 Mile House is a town.
    if row["city"] and row["city"][0].isdigit() and row["city"] != "100 Mile House":
        row["city"] = None
    website = _website(row["website"])
    # TBA's default is FIRST's own site.
    if re.fullmatch(
        r"https?://(www\.)?firstinspires\.org/?", website or "", re.IGNORECASE
    ):
        website = None
    row["website"] = website
    row["is_placeholder"] = 9970 <= row["team_number"] <= 9999
    return row


# All but offseason (99), preseason (100) and unlabeled (-1).
_OFFICIAL_EVENT_TYPES = {0, 1, 2, 3, 4, 5, 6, 7}


def _clean_events(tables: Tables) -> None:
    events = [
        row
        for row in tables["events"]
        if row["event_key"] not in overrides.DROPPED_EVENTS
    ]
    for row in events:
        name = _text(row["name"]) or row["event_key"]
        row["is_official"] = row["event_type"] in _OFFICIAL_EVENT_TYPES
        row["is_cancelled"] = name.endswith("(Cancelled)")
        short_name = _text(row["short_name"])
        if row["is_cancelled"]:
            name = name.removeprefix("* ").removesuffix("(Cancelled)").strip()
            short_name = _text(
                (short_name or "").lstrip("*").replace("(Cancelled)", "")
            )
            # A cancelled district event keeps only its district, e.g. `* NE`.
            if short_name and re.fullmatch(r"[A-Z]{2,4}", short_name):
                short_name = None
        row["name"], row["short_name"] = name, short_name
        for column in ("venue", "state_prov", "country"):
            row[column] = _text(row[column])
        row["city"] = _city(row["city"])
        row["address"] = _address(row["address"], row["venue"], row["country"])
        code = _text(row["first_event_code"])
        row["first_event_code"] = code and code.lower()
        _override(row, row["event_key"], overrides.EVENTS)
        _place(row)
        row["website"] = _website(row["website"])
        if (row["country"], row["state_prov"]) == ("USA", "Arizona"):
            row["timezone"] = "America/Phoenix"  # often given as Denver's
        if row["playoff_type"] == 0:  # the only type that TBA does not name
            row["playoff_type_name"] = "Elimination Bracket (8 Alliances)"
    tables["events"] = events


def _clean_districts(tables: Tables) -> None:
    for row in tables["districts"]:
        counts = ("dcmp_advancement_count", "cmp_advancement_count")
        if not any(row[column] for column in counts):  # not announced yet
            row.update(dict.fromkeys(counts))
    # Until a district's first event, TBA ranks its teams by their rookie bonus alone.
    started = {row["district_key"] for row in tables["district_ranking_events"]}
    tables["district_rankings"] = [
        row for row in tables["district_rankings"] if row["district_key"] in started
    ]
    _fix_district_points(tables)


def _fix_district_points(tables: Tables) -> None:
    """Correct points at events, then the totals and ranks that they change."""
    events = {
        (row["event_key"], row["team_key"]): row
        for row in tables["district_ranking_events"]
    }
    event_keys = {event_key for event_key, _ in events}
    dropped = set()
    changes: dict[tuple[str, str], int] = defaultdict(int)  # by district and team
    for key, (wrong, right) in overrides.DISTRICT_POINTS.items():
        if key[0] not in event_keys:
            continue
        row = events.get(key)
        if row is None or any(row[column] != wrong[column] for column in wrong):
            _outdated(f"{' '.join(key)} district points")
            continue
        before = row["total_points"]
        if right is None:
            dropped.add(key)
            after = 0
        else:
            row.update(right)
            after = row["total_points"] = sum(
                row[f"{kind}_points"] for kind in ("qual", "alliance", "elim", "award")
            )
        changes[row["district_key"], row["team_key"]] += after - before
    if not changes:
        return

    tables["district_ranking_events"] = [
        row
        for row in tables["district_ranking_events"]
        if (row["event_key"], row["team_key"]) not in dropped
    ]
    changed = {district_key for district_key, _ in changes}
    for (district_key,), rows in _group(
        tables["district_rankings"], "district_key"
    ).items():
        if district_key not in changed:
            continue
        for row in rows:
            row["point_total"] += changes.get((district_key, row["team_key"]), 0)
        # Ties stay in TBA's order, as its tiebreakers are not in the rankings.
        rows.sort(key=lambda row: (-row["point_total"], row["rank"]))
        for rank, row in enumerate(rows, start=1):
            row["rank"] = rank


def _webcast_date(value: str, event: Row) -> str | None:
    """Zero-padded, and in the event's year if only that puts it at the event.

    TBA has these as text, so null if it is not a date.
    """
    try:
        at = datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None
    leap_day = (at.month, at.day) == (2, 29)  # not in every year
    if abs(at - event["start_date"]) > 20 * _DAY and not leap_day:
        same_year = at.replace(year=event["start_date"].year)
        if event["start_date"] - _DAY <= same_year <= event["end_date"] + _DAY:
            at = same_year
    return at.isoformat()


def _clean_webcasts(tables: Tables) -> None:
    events = {row["event_key"]: row for row in tables["events"]}
    webcasts = []
    for row in tables["event_webcasts"]:
        if row["event_key"] not in events:
            continue
        channel, file = row["channel"].strip(), row["file"]
        if not channel and file and file.startswith("<iframe"):
            channel, file = file, None
        if not channel:
            continue
        if row["type"] == "twitch":
            channel = channel.lower()
        elif "youtu" in channel and (video := _video(channel)):
            row["type"], channel = "youtube", video[0]
        if row["date"]:
            row["date"] = _webcast_date(row["date"], events[row["event_key"]])
        key = (row["event_key"], row["type"], channel, file)
        row["type"], row["channel"], row["file"] = overrides.WEBCASTS.get(key, key[1:])
        webcasts.append(row)
    tables["event_webcasts"] = _unique(
        webcasts,
        lambda row: tuple(
            row[column] for column in ("event_key", "type", "channel", "file", "date")
        ),
    )


# Matches


def _median(delays: Iterable[timedelta]) -> timedelta:
    return timedelta(seconds=median(delay.total_seconds() for delay in delays))


def _utc_as_local(at: datetime, timezone: str) -> datetime:
    """The time that `at` should be, if it is a local time stored as UTC."""
    return at.replace(tzinfo=ZoneInfo(timezone)).astimezone(UTC)


def _clean_schedules(tables: Tables, events: dict[str, Row], today: date) -> None:
    for (event_key,), matches in _group(tables["matches"], "event_key").items():
        event = events[event_key]
        scheduled = [row for row in matches if row["scheduled_at"]]
        if days := overrides.EARLY_SCHEDULES.get(event_key):
            early = [
                row
                for row in scheduled
                if row["comp_level"] == "qm"
                and row["scheduled_at"].date() < event["start_date"] - _DAY
            ]
            if not early:
                _outdated(f"{event_key} schedule")
            for row in early:
                row["scheduled_at"] += days * _DAY
        if event_key in overrides.LOCAL_SCHEDULES:
            for row in scheduled:
                row["scheduled_at"] = _utc_as_local(
                    row["scheduled_at"], event["timezone"]
                )
        for row in scheduled:
            day = row["scheduled_at"].date()
            if (
                not event["start_date"] - 3 * _DAY
                <= day
                <= event["end_date"] + 3 * _DAY
            ):
                row["scheduled_at"] = None
        if event["timezone"] and _finished(event, today):
            _fix_day_early(matches, ZoneInfo(event["timezone"]))


def _fix_day_early(matches: list[Row], timezone: ZoneInfo) -> None:
    """Move days of an event that started a day after their schedule."""
    days = defaultdict(list)
    for row in matches:
        if row["scheduled_at"] and row["started_at"]:
            day = row["scheduled_at"].astimezone(timezone).date()
            days[day, row["comp_level"] == "qm"].append(row)
    for rows in days.values():
        delay = _median(row["started_at"] - row["scheduled_at"] for row in rows)
        if 22 * _HOUR <= delay <= 27 * _HOUR:
            for row in rows:
                row["scheduled_at"] += _DAY


def _runs(matches: list[Row]) -> Iterable[list[Row]]:
    """Matches in order, split where the starts go back or stop for two hours."""
    run: list[Row] = []
    for row in sorted(
        matches,
        key=lambda row: (
            row["comp_level"] != "qm",
            row["match_number"] if row["comp_level"] == "qm" else 0,
            row["scheduled_at"],
        ),
    ):
        if run and not (
            timedelta() <= row["started_at"] - run[-1]["started_at"] <= 2 * _HOUR
        ):
            yield run
            run = []
        run.append(row)
    if run:
        yield run


def _fix_clocks(matches: list[Row], timezone: str) -> None:
    """Fix starts stored as UTC when they are local times, so hours early.

    Until 2023, TBA had them in some matches of an event and not others. The local time
    is the event's or, in some events, US Eastern.
    """
    local = ZoneInfo(timezone)

    def at_night(at: datetime) -> bool:
        return not 7 <= at.astimezone(local).hour < 22

    # Whether a whole run is early, as a late event can hide it in some of its matches.
    early: list[tuple[Row, bool]] = []
    for run in _runs([m for m in matches if m["scheduled_at"] and m["started_at"]]):
        night = any(row["started_at"].astimezone(local).hour < 7 for row in run)
        ahead = [
            row for row in run if row["started_at"] - row["scheduled_at"] < -2 * _HOUR
        ]
        if night or len(ahead) * 2 >= len(run):
            early += [(row, night) for row in run]
    if not early:
        return

    def delay(row: Row, zone: str) -> timedelta:
        return _utc_as_local(row["started_at"], zone) - row["scheduled_at"]

    def fit(zone: str) -> tuple[int, timedelta]:
        """Matches can be late, but not early."""
        delays = [delay(row, zone) for row, _ in early]
        on_time = sum(-_HOUR / 2 <= d <= 1.5 * _HOUR for d in delays)
        too_early = sum(d < -_HOUR / 2 for d in delays)
        middle = _median(delays)
        # A little early is as unlikely as much too late.
        return on_time - 2 * too_early, -middle if middle >= timedelta() else -_DAY

    zone = max((timezone, "America/New_York"), key=fit)
    # With some matches proven to be shifted, others can be shifted and late.
    proven = any(-_HOUR / 2 <= delay(row, zone) <= 1.5 * _HOUR for row, _ in early)
    for row, night in early:
        if -_HOUR / 2 <= row["started_at"] - row["scheduled_at"] <= 1.5 * _HOUR:
            continue  # on time, so it is other matches in the run that are wrong
        fixed = _utc_as_local(row["started_at"], zone)
        if proven and -_HOUR / 2 <= delay(row, zone) <= _DAY and not at_night(fixed):
            for column in ("started_at", "posted_at"):
                if row[column]:
                    row[column] = _utc_as_local(row[column], zone)
        elif night or not at_night(row["scheduled_at"]):
            row["started_at"] = row["posted_at"] = None
        # Otherwise the schedule is what is wrong, so keep the start.

    # With an Eastern clock, the starts that were not stored as UTC are hours late.
    if not proven or zone == timezone:
        return
    fixed_keys = {row["match_key"] for row, _ in early}
    for row in matches:
        if (
            row["match_key"] in fixed_keys
            or not row["started_at"]
            or not row["scheduled_at"]
        ):
            continue
        at = row["started_at"]
        eastern = at.astimezone(local).replace(tzinfo=ZoneInfo(zone)).astimezone(UTC)
        behind = at - eastern
        if (
            behind >= 2 * _HOUR
            and -_HOUR / 2 <= eastern - row["scheduled_at"] <= 1.5 * _HOUR
        ):
            row["started_at"] = eastern
            if row["posted_at"]:
                row["posted_at"] -= behind


def _fix_posted_early(matches: list[Row]) -> None:
    """Clear the wrong time of a match with a result from before its start.

    It is the result's if that is also before the last match started, or else the start.
    """
    last_start: dict[str, datetime] = {}  # by event
    for row in sorted(
        (row for row in matches if row["started_at"]),
        # Only qualification matches are played in the order of their numbers.
        key=lambda row: (row["comp_level"] != "qm", row["match_number"]),
    ):
        started, posted = row["started_at"], row["posted_at"]
        last = last_start.get(row["event_key"]) if row["comp_level"] == "qm" else None
        if posted and posted < started:
            if last and posted < last:
                row["posted_at"] = None
            else:
                row["started_at"] = None
                continue
        last_start[row["event_key"]] = started


def _finished(event: Row, today: date) -> bool:
    """Whether its results are final, as TBA can get some of them days later."""
    return event["end_date"] + 3 * _DAY < today


def _clean_matches(tables: Tables, year: int, today: date) -> None:
    for row in tables["match_alliances"]:
        if row["score"] is None:  # TBA documents both for unplayed matches
            row["score"] = -1
    events = {row["event_key"]: row for row in tables["events"]}
    _clean_schedules(tables, events, today)
    if year <= 2023:
        for (key,), matches in _group(tables["matches"], "event_key").items():
            if events[key]["timezone"] and key not in overrides.UNCHECKED_CLOCKS:
                _fix_clocks(matches, events[key]["timezone"])
    played = {
        row["match_key"]
        for row in tables["match_alliances"]
        if row["score"] > 0
        or (row["score"] == 0 and row["match_key"] not in overrides.ZERO_SCORES)
    }
    _fix_posted_early(tables["matches"])
    for row in tables["matches"]:
        row["winning_alliance"] = row["winning_alliance"] or None
        started = row["started_at"]
        # TBA's last prediction. One made after the match is from a wrong clock.
        over = _finished(events[row["event_key"]], today)
        if (over and row["match_key"] not in played) or (
            started
            and row["predicted_at"]
            and row["predicted_at"] - started > 3 * _HOUR
        ):
            row["predicted_at"] = None

    copies = _copied_matches(tables)
    _move_videos(tables, copies)
    dropped = copies.keys() | _unplayed_playoffs(tables, events, played, today)
    for name, rows in tables.items():
        if rows and "match_key" in rows[0]:
            tables[name] = [row for row in rows if row["match_key"] not in dropped]


def _copied_matches(tables: Tables) -> dict[str, str]:
    """Matches stored twice, such as a quarterfinal that is also an octofinal.

    Returns the key of the match to keep, by the key of its copy.
    """
    scores = defaultdict(dict)
    for row in tables["match_alliances"]:
        scores[row["match_key"]][row["alliance"]] = row["score"]
    lineups = defaultdict(set)
    for row in tables["match_alliance_teams"]:
        lineups[row["match_key"]].add((row["alliance"], row["team_key"]))

    def result(key: str) -> tuple[Hashable, Hashable]:
        return frozenset(scores[key].items()), frozenset(lineups[key])

    copies = {}
    played = [
        row
        for row in tables["matches"]
        if row["comp_level"] != "qm" and row["started_at"] and lineups[row["match_key"]]
    ]
    # Keep the highest level, as the lower ones are what TBA filled in.
    played.sort(
        key=lambda row: (
            ("f", "sf", "qf", "ef").index(row["comp_level"]),
            row["set_number"],
            row["match_number"],
        )
    )
    kept: dict[Hashable, str] = {}
    for row in played:
        same = (row["event_key"], row["started_at"], result(row["match_key"]))
        if same in kept:
            copies[row["match_key"]] = kept[same]
        else:
            kept[same] = row["match_key"]

    matches = {row["match_key"]: row for row in tables["matches"]}
    for copy, original in overrides.COPIED_MATCHES.items():
        if copy not in matches:
            continue
        if result(copy) != result(original):
            _outdated(copy)
            continue
        copies[copy] = original
        for column in ("scheduled_at", "predicted_at", "started_at", "posted_at"):
            matches[original][column] = (
                matches[copy][column] or matches[original][column]
            )
    return copies


def _move_videos(tables: Tables, copies: dict[str, str]) -> None:
    """Give a copied match's videos to the match that is kept, unless it has them."""
    videos = _group(tables["match_videos"], "match_key")
    for copy, original in copies.items():
        kept = videos[(original,)]
        for row in videos.get((copy,), []):
            if row["video_key"] not in {video["video_key"] for video in kept}:
                row["match_key"] = original
                row["position"] = 1 + max((v["position"] for v in kept), default=0)
                kept.append(row)


def _unplayed_playoffs(
    tables: Tables, events: dict[str, Row], played: set[str], today: date
) -> set[str]:
    """Playoff matches that a finished event did not need, such as a third match."""
    needed = played | {row["match_key"] for row in tables["match_videos"]}
    return {
        row["match_key"]
        for row in tables["matches"]
        if row["comp_level"] != "qm"
        and row["match_key"] not in needed
        and _finished(events[row["event_key"]], today)
    }


# Counts that TBA got below zero. Points can be negative, from adjustments.
_NEGATIVE_COUNT = re.compile(
    r'("(?:\w*(?:Count|Cargo|Fuel(?!Points))\w*|\w+_count_\w+|trough|uncounted)": )-\d+'
)


def _breakdown(value: str | None, row: Row, year: int) -> str | None:
    """Repair a breakdown, stored as JSON text, for one season's quirks."""
    if value is None or value == "{}":
        return None
    value = _NEGATIVE_COUNT.sub(r"\1null", value)
    match year:
        case 2016:  # as other events have it
            value = re.sub(r'("position[2-5]": )""', r'\1"NotSpecified"', value)
        case 2018:
            value = value.replace('"tba_gameData": ""', '"tba_gameData": null')
        case 2023:
            value = value.replace('"links": null', '"links": []')
            # One event has its own word for it, and totals that leave points out.
            value = value.replace('"Parked"', '"Park"')
            if row["event_key"] == "2023auwarp":
                value = re.sub(
                    r'("totalPoints": )-?\d+', rf"\g<1>{row['score']}", value
                )
    # This offseason puts its own ranking score in place of ranking points.
    if year >= 2023 and row["event_key"].endswith("orbb"):
        value = re.sub(r'("rp": )-?[\d.]+', r"\1null", value)
    return value


def _clean_scores(tables: Tables, year: int) -> None:
    """After `_clean_matches`, which needs TBA's -1 for matches without a score."""
    for (key,), rows in _group(tables["match_alliances"], "match_key").items():
        unplayed = any(row["score"] < 0 for row in rows)
        if key in overrides.ZERO_SCORES:
            if any(row["score"] for row in rows):
                _outdated(f"{key} score")
            else:
                unplayed = True
        for row in rows:
            breakdown = row["score_breakdown"]
            if key in overrides.STUB_BREAKDOWNS and breakdown:
                if json.loads(breakdown)["totalPoints"] == row["score"]:
                    _outdated(f"{key} score_breakdown")
                else:
                    breakdown = None
            row["score_breakdown"] = (
                None if unplayed else _breakdown(breakdown, row, year)
            )
            if unplayed:
                row["score"] = None


def _clean_videos(tables: Tables) -> None:
    videos = []
    for row in tables["match_videos"]:
        if video := _video(row["video_key"]):
            row["video_key"], row["start_seconds"] = video
            videos.append(row)
    # The same video can be there with and without a start.
    videos.sort(key=lambda row: row["start_seconds"] is None)
    tables["match_videos"] = _unique(
        videos, lambda row: (row["match_key"], row["video_key"])
    )


# Teams in matches and alliances


def _clean_lineups(tables: Tables) -> None:
    rows = [
        row
        for row in tables["match_alliance_teams"]
        if row["team_key"] != "frc0"  # no robot
    ]
    for row in rows:
        row["team_key"] = _team_key(row["team_key"])
    lineups = _group(rows, "match_key", "alliance")

    for event_key, (match_key, team_key) in overrides.SWAPPED_PLAYOFFS.items():
        if not any(row["event_key"] == event_key for row in rows):
            continue
        red = {row["team_key"] for row in lineups.get((match_key, "red"), [])}
        if team_key not in red:
            _outdated(f"{event_key} alliances")
            continue
        for row in rows:
            if row["event_key"] == event_key and "_qm" not in row["match_key"]:
                row["alliance"] = "blue" if row["alliance"] == "red" else "red"
        lineups = _group(rows, "match_key", "alliance")

    match_keys = {row["match_key"] for row in rows}
    for key, (wrong, right) in overrides.LINEUPS.items():
        if key[0] not in match_keys:
            continue
        lineup = sorted(lineups.get(key, []), key=lambda row: row["position"])
        if [row["team_key"] for row in lineup] != [f"frc{n}" for n in wrong.split()]:
            _outdated(" ".join(key))
            continue
        for row, number in zip(lineup, right.split(), strict=True):
            row["team_key"] = f"frc{number}"
    tables["match_alliance_teams"] = rows


def _clean_alliances(tables: Tables, year: int, today: date) -> None:
    filled = {
        (row["event_key"], row["alliance_number"])
        for row in tables["event_alliance_teams"]
    }
    tables["event_alliances"] = [
        row
        for row in tables["event_alliances"]
        if (row["event_key"], row["alliance_number"]) in filled
    ]
    for row in tables["event_alliances"]:
        row["name"] = _name(row["name"])

    event_types = {row["event_key"]: row["event_type"] for row in tables["events"]}
    rows = tables["event_alliance_teams"]
    for row in rows:
        row["team_key"] = _team_key(row["team_key"])
        # TBA stopped marking backups in 2023, and lists them as 4th picks. In other
        # types of event, 4th picks can be part of the alliance.
        if (
            year >= 2023
            and row["position"] == 4
            and event_types[row["event_key"]] in {0, 1, 2, 5}
        ):
            row["is_backup"] = True

    alliances = _group(rows, "event_key", "alliance_number")
    for key, (wrong, right) in overrides.PICKS.items():
        if key[0] not in event_types:
            continue
        picks = [row for row in alliances.get(key, []) if row["team_key"] == wrong]
        if not picks:
            _outdated(f"{key[0]} alliance {key[1]}")
        for row in picks:
            row["team_key"] = right
    _finish_playoffs(tables, today)


def _finish_playoffs(tables: Tables, today: date) -> None:
    """Decide finished events that TBA has with alliances still playing, or many winners.

    Both are at offseasons, mostly with a round robin before the finals.
    """
    events = {row["event_key"]: row for row in tables["events"]}
    picks = defaultdict(set)
    for row in tables["event_alliance_teams"]:
        picks[row["event_key"], row["alliance_number"]].add(row["team_key"])
    finals = {
        row["match_key"]: row["winning_alliance"]
        for row in tables["matches"]
        if row["comp_level"] == "f" and row["winning_alliance"]
    }
    # Who won: the teams that won two finals, or else the winner award's teams.
    awarded, wins = defaultdict(set), defaultdict(Counter)
    for row in tables["event_awards"]:
        if row["award_type"] == 1 and row["team_key"]:
            awarded[row["event_key"]].add(row["team_key"])
    for row in tables["match_alliance_teams"]:
        if finals.get(row["match_key"]) == row["alliance"]:
            wins[row["event_key"]][row["team_key"]] += 1

    for (event_key,), alliances in _group(
        tables["event_alliances"], "event_key"
    ).items():
        statuses = Counter(row["status"] for row in alliances)
        decided = not statuses["playing"] and statuses["won"] <= 1
        if decided or not _finished(events[event_key], today):
            continue
        twice = {team for team, count in wins[event_key].items() if count >= 2}
        winner = None
        for teams in (twice, awarded[event_key]):
            ranked = sorted(
                (
                    (
                        len(picks[event_key, row["alliance_number"]] & teams),
                        row["alliance_number"],
                    )
                    for row in alliances
                ),
                reverse=True,
            )
            if ranked[0][0] >= 2 and (len(ranked) == 1 or ranked[0][0] > ranked[1][0]):
                winner = ranked[0][1]
                break
        for row in alliances:
            if winner is None:
                if row["status"] == "playing":
                    row["status"] = None
            elif row["alliance_number"] == winner:
                row["status"] = "won"
            elif row["status"]:
                row["status"] = "eliminated"


# Rankings and awards


def _clean_rankings(tables: Tables, year: int) -> None:
    has_quals = {
        row["event_key"] for row in tables["matches"] if row["comp_level"] == "qm"
    }
    placeholders = set()
    for (event_key,), rows in _group(tables["event_rankings"], "event_key").items():
        # Without matches, one match for every team is not a result.
        if event_key not in has_quals and all(
            row["matches_played"] == 1 for row in rows
        ):
            placeholders.add(event_key)
        records = [(row["wins"], row["losses"], row["ties"]) for row in rows]
        if any(row["matches_played"] for row in rows) and not any(map(any, records)):
            for row in rows:
                row["wins"] = row["losses"] = row["ties"] = None
        elif year == 2016:  # when TBA left some disqualifications out
            for row, record in zip(rows, records, strict=True):
                if not row["disqualifications"] and None not in record:
                    row["disqualifications"] = row["matches_played"] - sum(record)

    stats = tables["event_ranking_stats"]
    for row in stats:
        # The one event with values in a position that has no name.
        if (row["event_key"], row["position"]) == ("2016casj", 6) and not row["name"]:
            row["name"] = "Random Tiebreaker"
    # TBA pads the values with zeros, past the names.
    named = {
        (row["event_key"], row["is_extra"], row["position"])
        for row in stats
        if row["name"] or row["value"]
    }
    tables["event_ranking_stats"] = [
        row
        for row in stats
        if (row["event_key"], row["is_extra"], row["position"]) in named
        and row["value"] != -1  # not recorded
        and not (  # this offseason's own scores, under official names
            year >= 2022
            and row["event_key"].endswith("orbb")
            and row["name"] in {"Ranking Score", "Total Ranking Points"}
        )
        and row["event_key"] not in placeholders
    ]
    tables["event_rankings"] = [
        row for row in tables["event_rankings"] if row["event_key"] not in placeholders
    ]


def _clean_awards(tables: Tables) -> None:
    others: dict[str, int] = defaultdict(int)  # the last position used, by event
    for row in tables["event_awards"]:
        if row["award_type"] == 70:
            others[row["event_key"]] = max(others[row["event_key"]], row["position"])
    for row in tables["event_awards"]:
        row["name"] = _text(row["name"])
        # Numbered from 5, over the types of real awards. 70 is TBA's for other awards.
        if "Skills Challenge" in (row["name"] or "") and row["award_type"] != 70:
            others[row["event_key"]] += 1
            row["award_type"] = 70
            row["position"] = others[row["event_key"]]
        awardee = _text(row["awardee"])
        row["awardee"] = None if awardee == "N/A N/A" else awardee
    tables["event_awards"] = _unique(
        (row for row in tables["event_awards"] if row["team_key"] or row["awardee"]),
        lambda row: tuple(
            row[column]
            for column in ("event_key", "award_type", "name", "team_key", "awardee")
        ),
    )


def clean_season(year: int, tables: Tables, today: date) -> Tables:
    """Clean a season's rows. The order matters: times need the events' timezones."""
    before = Counter({name: len(rows) for name, rows in tables.items()})
    _clean_events(tables)
    _clean_districts(tables)
    _clean_webcasts(tables)
    _clean_videos(tables)
    _clean_lineups(tables)
    _clean_matches(tables, year, today)
    _clean_scores(tables, year)
    _clean_alliances(tables, year, today)
    _clean_rankings(tables, year)
    _clean_awards(tables)
    for name, rows in tables.items():
        for row in rows:
            if "team_key" in row:
                row["base_team_key"] = base_team_key(row["team_key"])
        if dropped := before[name] - len(rows):
            logger.info("%s: cleaning dropped %d rows", name, dropped)
    return tables
