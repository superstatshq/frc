"""Silver for TBA: the current responses in `bronze.tba`, reshaped into typed tables."""

import json
import logging
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import dataframely as dy
import polars as pl

from data import lake
from data.pipeline.bronze import tba as bronze
from data.sources.tba import Endpoint

logger = logging.getLogger(__name__)

type Row = dict[str, Any]


class Teams(dy.Schema):
    team_key = dy.String(primary_key=True)
    team_number = dy.Int32(nullable=False)
    nickname = dy.String(nullable=True)
    name = dy.String(nullable=True)  # sponsors and school, `&` separated
    school_name = dy.String(nullable=True)
    city = dy.String(nullable=True)
    state_prov = dy.String(nullable=True)
    country = dy.String(nullable=True)
    postal_code = dy.String(nullable=True)
    rookie_year = dy.Int16(nullable=True)
    website = dy.String(nullable=True)


class Districts(dy.Schema):
    season = dy.Int16(nullable=False)
    district_key = dy.String(primary_key=True)
    abbreviation = dy.String(nullable=False)
    name = dy.String(nullable=False)
    dcmp_advancement_count = dy.Int16(nullable=True)
    cmp_advancement_count = dy.Int16(nullable=True)


class Events(dy.Schema):
    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    event_code = dy.String(nullable=False)
    first_event_code = dy.String(nullable=True)  # in FIRST's own API
    name = dy.String(nullable=False)
    short_name = dy.String(nullable=True)
    event_type = dy.Int16(nullable=False)
    event_type_name = dy.String(nullable=False)
    week = dy.Int16(nullable=True)  # counts from 0
    start_date = dy.Date(nullable=False)
    end_date = dy.Date(nullable=False)
    timezone = dy.String(nullable=True)
    district_key = dy.String(nullable=True)
    parent_event_key = dy.String(nullable=True)  # set for divisions
    playoff_type = dy.Int16(nullable=True)
    playoff_type_name = dy.String(nullable=True)
    venue = dy.String(nullable=True)
    address = dy.String(nullable=True)
    city = dy.String(nullable=True)
    state_prov = dy.String(nullable=True)
    country = dy.String(nullable=True)
    postal_code = dy.String(nullable=True)
    website = dy.String(nullable=True)


class EventWebcasts(dy.Schema):
    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    position = dy.Int16(primary_key=True)
    type = dy.String(nullable=False)  # twitch, youtube, ...
    channel = dy.String(nullable=False)
    file = dy.String(nullable=True)
    date = dy.String(nullable=True)  # text, as some are not dates


class EventTeams(dy.Schema):
    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    team_key = dy.String(primary_key=True)


class Matches(dy.Schema):
    season = dy.Int16(nullable=False)
    match_key = dy.String(primary_key=True)
    event_key = dy.String(nullable=False)
    comp_level = dy.String(nullable=False)  # qm, ef, qf, sf or f
    set_number = dy.Int16(nullable=False)
    match_number = dy.Int16(nullable=False)
    scheduled_at = dy.Datetime(nullable=True, time_zone="UTC", time_unit="us")
    predicted_at = dy.Datetime(nullable=True, time_zone="UTC", time_unit="us")
    started_at = dy.Datetime(nullable=True, time_zone="UTC", time_unit="us")
    posted_at = dy.Datetime(nullable=True, time_zone="UTC", time_unit="us")
    # Not always the higher score: ties can have a winner, and most 2015 matches have none.
    winning_alliance = dy.String(nullable=True)


class MatchAlliances(dy.Schema):
    season = dy.Int16(nullable=False)
    match_key = dy.String(primary_key=True)
    alliance = dy.String(primary_key=True)  # red or blue
    event_key = dy.String(nullable=False)
    score = dy.Int32(nullable=False)  # -1 if unplayed
    score_breakdown = dy.String(nullable=True)  # JSON; its fields change every season


class MatchAllianceTeams(dy.Schema):
    season = dy.Int16(nullable=False)
    match_key = dy.String(primary_key=True)
    alliance = dy.String(primary_key=True)
    position = dy.Int16(primary_key=True)  # from 1, like `Robot1` in score breakdowns
    event_key = dy.String(nullable=False)
    team_key = dy.String(nullable=False)
    is_surrogate = dy.Bool(nullable=False)
    is_disqualified = dy.Bool(nullable=False)


class MatchVideos(dy.Schema):
    season = dy.Int16(nullable=False)
    match_key = dy.String(primary_key=True)
    position = dy.Int16(primary_key=True)
    event_key = dy.String(nullable=False)
    type = dy.String(nullable=False)
    video_key = dy.String(nullable=False)


class EventRankings(dy.Schema):
    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    team_key = dy.String(primary_key=True)
    rank = dy.Int16(nullable=False)
    matches_played = dy.Int16(nullable=False)
    wins = dy.Int16(nullable=True)
    losses = dy.Int16(nullable=True)
    ties = dy.Int16(nullable=True)
    disqualifications = dy.Int16(nullable=False)
    qual_average = dy.Float64(nullable=True)  # 2015 only


class EventRankingStats(dy.Schema):
    """One row per value in a team's `sort_orders` and `extra_stats`."""

    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    team_key = dy.String(primary_key=True)
    is_extra = dy.Bool(primary_key=True)  # from `extra_stats`
    position = dy.Int16(primary_key=True)
    name = dy.String(nullable=True)  # null if TBA sends more values than names
    value = dy.Float64(nullable=False)


class EventAlliances(dy.Schema):
    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    alliance_number = dy.Int16(primary_key=True)
    name = dy.String(nullable=True)
    status = dy.String(nullable=True)  # won, eliminated or playing
    level = dy.String(nullable=True)  # the last `comp_level` it reached
    double_elim_round = dy.String(nullable=True)
    wins = dy.Int16(nullable=True)
    losses = dy.Int16(nullable=True)
    ties = dy.Int16(nullable=True)
    playoff_average = dy.Float64(nullable=True)  # 2015 only


class EventAllianceTeams(dy.Schema):
    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    alliance_number = dy.Int16(primary_key=True)
    position = dy.Int16(primary_key=True)  # from 1, the captain; a backup is last
    team_key = dy.String(nullable=False)
    is_backup = dy.Bool(nullable=False)
    replaced_team_key = dy.String(nullable=True)  # set for backups


class EventAwards(dy.Schema):
    """One row per recipient: a team, a person, or both."""

    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    award_type = dy.Int16(primary_key=True)  # stable, while names vary by year
    position = dy.Int16(primary_key=True)
    name = dy.String(nullable=False)
    team_key = dy.String(nullable=True)
    awardee = dy.String(nullable=True)


@dataclass(frozen=True)
class _Season:
    year: int
    events: dict[str, Any]
    bodies: dict[str, str]

    def each(self, endpoint: Endpoint) -> Iterator[tuple[str, Any]]:
        """Each listed event's key and response, skipping empty ones."""
        for key in self.events:
            body = self.bodies.get(endpoint.path(event_key=key))
            if body is not None and (data := json.loads(body)):
                yield key, data


def _current_bodies(season: int | None) -> dict[str, str]:
    """The newest body of each path in a season, or without one, leaving out 404s."""
    column = pl.col("season")
    stored = pl.scan_delta(lake.table(bronze.TBA)).filter(
        column.is_null() if season is None else column == season
    )
    # Find the newest rows before reading bodies, as most stored bodies are old.
    newest = (
        stored.select("path", "status", "fetched_at")
        .sort("fetched_at")
        .unique("path", keep="last")
        .filter(pl.col("status") == 200)
        .collect()
    )
    rows = (
        stored.filter(pl.col("fetched_at").is_in(newest["fetched_at"].implode()))
        .select("path", "fetched_at", "body")
        .collect()
        .join(newest, on=["path", "fetched_at"], how="semi")
    )
    return dict(rows.select("path", "body").iter_rows())


def _timestamp(seconds: int | None) -> datetime | None:
    return None if seconds is None else datetime.fromtimestamp(seconds, UTC)


def _districts(season: _Season) -> Iterator[Row]:
    path = Endpoint.DISTRICTS.path(year=season.year)
    for district in json.loads(season.bodies.get(path, "[]")):
        counts = district["official_advancement_counts"] or {}
        yield {
            "district_key": district["key"],
            "abbreviation": district["abbreviation"],
            "name": district["display_name"],
            "dcmp_advancement_count": counts.get("dcmp"),
            "cmp_advancement_count": counts.get("cmp"),
        }


def _events(season: _Season) -> Iterator[Row]:
    for key, event in season.events.items():
        yield {
            "event_key": key,
            "event_code": event["event_code"],
            "first_event_code": event["first_event_code"],
            "name": event["name"],
            "short_name": event["short_name"],
            "event_type": event["event_type"],
            "event_type_name": event["event_type_string"],
            "week": event["week"],
            "start_date": date.fromisoformat(event["start_date"]),
            "end_date": date.fromisoformat(event["end_date"]),
            "timezone": event["timezone"],
            "district_key": (event["district"] or {}).get("key"),
            "parent_event_key": event["parent_event_key"],
            "playoff_type": event["playoff_type"],
            "playoff_type_name": event["playoff_type_string"],
            "venue": event["location_name"],
            "address": event["address"],
            "city": event["city"],
            "state_prov": event["state_prov"],
            "country": event["country"],
            "postal_code": event["postal_code"],
            "website": event["website"],
        }


def _event_webcasts(season: _Season) -> Iterator[Row]:
    for event_key, event in season.events.items():
        for position, webcast in enumerate(event["webcasts"], start=1):
            yield {
                "event_key": event_key,
                "position": position,
                "type": webcast["type"],
                "channel": webcast["channel"],
                "file": webcast.get("file"),
                "date": webcast.get("date"),
            }


def _event_teams(season: _Season) -> Iterator[Row]:
    for event_key, team_keys in season.each(Endpoint.EVENT_TEAMS):
        # TBA renames teams, e.g. `frc9971` to `frc971B`, in every response but this one.
        renamed = season.events[event_key]["remap_teams"] or {}
        for team_key in sorted({renamed.get(key, key) for key in team_keys}):
            yield {"event_key": event_key, "team_key": team_key}


def _matches(season: _Season) -> Iterator[Row]:
    for event_key, matches in season.each(Endpoint.EVENT_MATCHES):
        for match in matches:
            yield {
                "match_key": match["key"],
                "event_key": event_key,
                "comp_level": match["comp_level"],
                "set_number": match["set_number"],
                "match_number": match["match_number"],
                "scheduled_at": _timestamp(match["time"]),
                "predicted_at": _timestamp(match["predicted_time"]),
                "started_at": _timestamp(match["actual_time"]),
                "posted_at": _timestamp(match["post_result_time"]),
                "winning_alliance": match["winning_alliance"],
            }


def _match_alliances(season: _Season) -> Iterator[Row]:
    for event_key, matches in season.each(Endpoint.EVENT_MATCHES):
        for match in matches:
            breakdown = match["score_breakdown"] or {}
            # 2015 has coopertition beside the alliances, as it counts for both.
            shared = {k: v for k, v in breakdown.items() if k not in match["alliances"]}
            for color, alliance in match["alliances"].items():
                own = breakdown.get(color)
                yield {
                    "match_key": match["key"],
                    "alliance": color,
                    "event_key": event_key,
                    "score": alliance["score"],
                    "score_breakdown": None
                    if own is None
                    else json.dumps(own | shared),
                }


def _match_alliance_teams(season: _Season) -> Iterator[Row]:
    for event_key, matches in season.each(Endpoint.EVENT_MATCHES):
        for match in matches:
            for color, alliance in match["alliances"].items():
                for position, team_key in enumerate(alliance["team_keys"], start=1):
                    yield {
                        "match_key": match["key"],
                        "alliance": color,
                        "position": position,
                        "event_key": event_key,
                        "team_key": team_key,
                        "is_surrogate": team_key in alliance["surrogate_team_keys"],
                        "is_disqualified": team_key in alliance["dq_team_keys"],
                    }


def _match_videos(season: _Season) -> Iterator[Row]:
    for event_key, matches in season.each(Endpoint.EVENT_MATCHES):
        for match in matches:
            for position, video in enumerate(match["videos"], start=1):
                yield {
                    "match_key": match["key"],
                    "position": position,
                    "event_key": event_key,
                    "type": video["type"],
                    "video_key": video["key"],
                }


def _event_rankings(season: _Season) -> Iterator[Row]:
    for event_key, response in season.each(Endpoint.EVENT_RANKINGS):
        for ranking in response["rankings"]:
            record = ranking["record"] or {}
            yield {
                "event_key": event_key,
                "team_key": ranking["team_key"],
                "rank": ranking["rank"],
                "matches_played": ranking["matches_played"],
                "wins": record.get("wins"),
                "losses": record.get("losses"),
                "ties": record.get("ties"),
                "disqualifications": ranking["dq"],
                "qual_average": ranking["qual_average"],
            }


# Where TBA keeps the values and names of ranking stats, for each `is_extra`.
_STATS = {
    False: ("sort_orders", "sort_order_info"),
    True: ("extra_stats", "extra_stats_info"),
}


def _event_ranking_stats(season: _Season) -> Iterator[Row]:
    for event_key, response in season.each(Endpoint.EVENT_RANKINGS):
        for is_extra, (values, info) in _STATS.items():
            names = [stat["name"] for stat in response[info] or []]
            for ranking in response["rankings"]:
                for i, value in enumerate(ranking[values] or []):
                    yield {
                        "event_key": event_key,
                        "team_key": ranking["team_key"],
                        "is_extra": is_extra,
                        "position": i + 1,
                        "name": names[i] if i < len(names) else None,
                        "value": value,
                    }


def _event_alliances(season: _Season) -> Iterator[Row]:
    for event_key, alliances in season.each(Endpoint.EVENT_ALLIANCES):
        for number, alliance in enumerate(alliances, start=1):
            status = alliance.get("status") or {}
            record = status.get("record") or {}
            yield {
                "event_key": event_key,
                "alliance_number": number,
                "name": alliance.get("name"),
                "status": status.get("status"),
                "level": status.get("level"),
                "double_elim_round": status.get("double_elim_round"),
                "wins": record.get("wins"),
                "losses": record.get("losses"),
                "ties": record.get("ties"),
                "playoff_average": status.get("playoff_average"),
            }


def _event_alliance_teams(season: _Season) -> Iterator[Row]:
    for event_key, alliances in season.each(Endpoint.EVENT_ALLIANCES):
        for number, alliance in enumerate(alliances, start=1):
            teams = [(team_key, None) for team_key in alliance["picks"]]
            if backup := alliance.get("backup"):
                teams.append((backup["in"], backup["out"]))
            for position, (team_key, replaced) in enumerate(teams, start=1):
                yield {
                    "event_key": event_key,
                    "alliance_number": number,
                    "position": position,
                    "team_key": team_key,
                    "is_backup": replaced is not None,
                    "replaced_team_key": replaced,
                }


def _event_awards(season: _Season) -> Iterator[Row]:
    for event_key, awards in season.each(Endpoint.EVENT_AWARDS):
        for award in awards:
            for position, recipient in enumerate(award["recipient_list"], start=1):
                yield {
                    "event_key": event_key,
                    "award_type": award["award_type"],
                    "position": position,
                    "name": award["name"],
                    "team_key": recipient["team_key"],
                    "awardee": recipient["awardee"],
                }


TEAMS = lake.Table("silver.teams", Teams)
DISTRICTS = lake.Table(
    "silver.districts", Districts, partition_by=Districts.season.name
)
EVENTS = lake.Table("silver.events", Events, partition_by=Events.season.name)
EVENT_WEBCASTS = lake.Table(
    "silver.event_webcasts", EventWebcasts, partition_by=EventWebcasts.season.name
)
EVENT_TEAMS = lake.Table(
    "silver.event_teams", EventTeams, partition_by=EventTeams.season.name
)
MATCHES = lake.Table("silver.matches", Matches, partition_by=Matches.season.name)
MATCH_ALLIANCES = lake.Table(
    "silver.match_alliances", MatchAlliances, partition_by=MatchAlliances.season.name
)
MATCH_ALLIANCE_TEAMS = lake.Table(
    "silver.match_alliance_teams",
    MatchAllianceTeams,
    partition_by=MatchAllianceTeams.season.name,
)
MATCH_VIDEOS = lake.Table(
    "silver.match_videos", MatchVideos, partition_by=MatchVideos.season.name
)
EVENT_RANKINGS = lake.Table(
    "silver.event_rankings", EventRankings, partition_by=EventRankings.season.name
)
EVENT_RANKING_STATS = lake.Table(
    "silver.event_ranking_stats",
    EventRankingStats,
    partition_by=EventRankingStats.season.name,
)
EVENT_ALLIANCES = lake.Table(
    "silver.event_alliances", EventAlliances, partition_by=EventAlliances.season.name
)
EVENT_ALLIANCE_TEAMS = lake.Table(
    "silver.event_alliance_teams",
    EventAllianceTeams,
    partition_by=EventAllianceTeams.season.name,
)
EVENT_AWARDS = lake.Table(
    "silver.event_awards", EventAwards, partition_by=EventAwards.season.name
)

SEASON_TABLES: dict[lake.Table, Callable[[_Season], Iterator[Row]]] = {
    DISTRICTS: _districts,
    EVENTS: _events,
    EVENT_WEBCASTS: _event_webcasts,
    EVENT_TEAMS: _event_teams,
    MATCHES: _matches,
    MATCH_ALLIANCES: _match_alliances,
    MATCH_ALLIANCE_TEAMS: _match_alliance_teams,
    MATCH_VIDEOS: _match_videos,
    EVENT_RANKINGS: _event_rankings,
    EVENT_RANKING_STATS: _event_ranking_stats,
    EVENT_ALLIANCES: _event_alliances,
    EVENT_ALLIANCE_TEAMS: _event_alliance_teams,
    EVENT_AWARDS: _event_awards,
}


@dataclass(frozen=True)
class Written:
    """The result of a write."""

    rows: int
    dropped: int
    changed: bool


def _write(
    table: lake.Table, rows: Iterable[Row], season: int | None = None
) -> Written:
    """Replace a table or season, dropping repeated keys and invalid rows."""
    schema = table.schema
    frame = pl.DataFrame(list(rows), infer_schema_length=None)
    if frame.is_empty():
        valid, total = schema.create_empty(), 0
    else:
        total = frame.height
        if season is not None:
            frame = frame.with_columns(season=pl.lit(season))
        frame = frame.unique(schema.primary_key(), keep="first", maintain_order=True)
        valid, failures = schema.filter(frame, cast=True)
        if repeated := total - frame.height:
            logger.warning("%s: dropped %d repeated keys", table.name, repeated)
        if counts := failures.counts():
            logger.warning("%s: dropped invalid rows: %s", table.name, counts)
    valid = valid.sort(schema.primary_key())

    delta = lake.table(table)
    stored = pl.scan_delta(delta)
    options = {}
    if season is not None:
        stored = stored.filter(pl.col("season") == season)
        options["predicate"] = f"season = {season}"
    # Skipping equal data keeps frequent syncs from adding a table version each time.
    changed = not stored.select(valid.columns).collect().equals(valid)
    if changed:
        valid.write_delta(delta, mode="overwrite", delta_write_options=options)
    return Written(rows=valid.height, dropped=total - valid.height, changed=changed)


def build_teams() -> Written:
    """Rebuild `silver.teams`."""
    bodies = _current_bodies(None)
    return _write(
        TEAMS,
        (
            {
                "team_key": team["key"],
                "team_number": team["team_number"],
                "nickname": team["nickname"],
                "name": team["name"],
                "school_name": team["school_name"],
                "city": team["city"],
                "state_prov": team["state_prov"],
                "country": team["country"],
                "postal_code": team["postal_code"],
                "rookie_year": team["rookie_year"],
                "website": team["website"],
            }
            for body in bodies.values()
            for team in json.loads(body)
        ),
    )


def build_season(year: int) -> Iterator[tuple[lake.Table, Written]]:
    """Rebuild a season of each table in `SEASON_TABLES`."""
    bodies = _current_bodies(year)
    events = json.loads(bodies.get(Endpoint.EVENTS.path(year=year), "[]"))
    season = _Season(year, {event["key"]: event for event in events}, bodies)
    for table, rows in SEASON_TABLES.items():
        yield table, _write(table, rows(season), year)
