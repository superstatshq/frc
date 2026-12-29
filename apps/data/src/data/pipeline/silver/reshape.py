"""Turns TBA's responses into the rows of each table, before cleaning."""

import json
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from data import lake
from data.sources.tba import Endpoint

from .tables import (
    DISTRICT_RANKING_EVENTS,
    DISTRICT_RANKINGS,
    DISTRICTS,
    EVENT_ALLIANCE_TEAMS,
    EVENT_ALLIANCES,
    EVENT_AWARDS,
    EVENT_RANKING_STATS,
    EVENT_RANKINGS,
    EVENT_TEAMS,
    EVENT_WEBCASTS,
    EVENTS,
    MATCH_ALLIANCE_TEAMS,
    MATCH_ALLIANCES,
    MATCH_VIDEOS,
    MATCHES,
    Row,
)


@dataclass(frozen=True)
class Season:
    """A season's listed events and districts by key, and its response bodies by path."""

    year: int
    events: dict[str, Any]
    districts: dict[str, Any]
    bodies: dict[str, str]

    def each_event(self, endpoint: Endpoint) -> Iterator[tuple[str, Any]]:
        """Each listed event's key and response, skipping empty ones."""
        return self._each(endpoint, "event_key", self.events)

    def each_district(self, endpoint: Endpoint) -> Iterator[tuple[str, Any]]:
        """Each listed district's key and response, skipping empty ones."""
        return self._each(endpoint, "district_key", self.districts)

    def _each(
        self, endpoint: Endpoint, param: str, keys: Iterable[str]
    ) -> Iterator[tuple[str, Any]]:
        for key in keys:
            body = self.bodies.get(endpoint.path(**{param: key}))
            if body is not None and (data := json.loads(body)):
                yield key, data


def teams(bodies: Iterable[str]) -> Iterator[Row]:
    for body in bodies:
        for team in json.loads(body):
            yield {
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


def _timestamp(seconds: int | None) -> datetime | None:
    return None if seconds is None else datetime.fromtimestamp(seconds, UTC)


def _districts(season: Season) -> Iterator[Row]:
    for key, district in season.districts.items():
        counts = district["official_advancement_counts"] or {}
        yield {
            "district_key": key,
            "abbreviation": district["abbreviation"],
            "name": district["display_name"],
            "dcmp_advancement_count": counts.get("dcmp"),
            "cmp_advancement_count": counts.get("cmp"),
        }


def _district_rankings(season: Season) -> Iterator[Row]:
    for district_key, rankings in season.each_district(Endpoint.DISTRICT_RANKINGS):
        for ranking in rankings:
            yield {
                "district_key": district_key,
                "team_key": ranking["team_key"],
                "rank": ranking["rank"],
                "point_total": ranking["point_total"],
                "rookie_bonus": ranking["rookie_bonus"],
                "other_bonus": ranking.get("other_bonus"),
                "adjustments": ranking["adjustments"],
            }


def _district_ranking_events(season: Season) -> Iterator[Row]:
    for district_key, rankings in season.each_district(Endpoint.DISTRICT_RANKINGS):
        for ranking in rankings:
            for event in ranking["event_points"]:
                yield {
                    "district_key": district_key,
                    "team_key": ranking["team_key"],
                    "event_key": event["event_key"],
                    "is_district_cmp": event["district_cmp"],
                    "qual_points": event["qual_points"],
                    "alliance_points": event["alliance_points"],
                    "elim_points": event["elim_points"],
                    "award_points": event["award_points"],
                    "total_points": event["total"],
                }


def _events(season: Season) -> Iterator[Row]:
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


def _event_webcasts(season: Season) -> Iterator[Row]:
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


def _event_teams(season: Season) -> Iterator[Row]:
    for event_key, team_keys in season.each_event(Endpoint.EVENT_TEAMS):
        # TBA renames teams, e.g. `frc9971` to `frc971B`, in every response but this one.
        renamed = season.events[event_key]["remap_teams"] or {}
        for team_key in sorted({renamed.get(key, key) for key in team_keys}):
            yield {"event_key": event_key, "team_key": team_key}


def _matches(season: Season) -> Iterator[Row]:
    for event_key, matches in season.each_event(Endpoint.EVENT_MATCHES):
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


def _match_alliances(season: Season) -> Iterator[Row]:
    for event_key, matches in season.each_event(Endpoint.EVENT_MATCHES):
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


def _match_alliance_teams(season: Season) -> Iterator[Row]:
    for event_key, matches in season.each_event(Endpoint.EVENT_MATCHES):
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


def _match_videos(season: Season) -> Iterator[Row]:
    for event_key, matches in season.each_event(Endpoint.EVENT_MATCHES):
        for match in matches:
            for position, video in enumerate(match["videos"], start=1):
                yield {
                    "match_key": match["key"],
                    "position": position,
                    "event_key": event_key,
                    "type": video["type"],
                    "video_key": video["key"],
                }


def _event_rankings(season: Season) -> Iterator[Row]:
    for event_key, response in season.each_event(Endpoint.EVENT_RANKINGS):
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


def _event_ranking_stats(season: Season) -> Iterator[Row]:
    for event_key, response in season.each_event(Endpoint.EVENT_RANKINGS):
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


def _event_alliances(season: Season) -> Iterator[Row]:
    for event_key, alliances in season.each_event(Endpoint.EVENT_ALLIANCES):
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


def _event_alliance_teams(season: Season) -> Iterator[Row]:
    for event_key, alliances in season.each_event(Endpoint.EVENT_ALLIANCES):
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


def _event_awards(season: Season) -> Iterator[Row]:
    for event_key, awards in season.each_event(Endpoint.EVENT_AWARDS):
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


SEASON_TABLES: dict[lake.Table, Callable[[Season], Iterator[Row]]] = {
    DISTRICTS: _districts,
    DISTRICT_RANKINGS: _district_rankings,
    DISTRICT_RANKING_EVENTS: _district_ranking_events,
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
