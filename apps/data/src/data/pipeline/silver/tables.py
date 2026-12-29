"""The schemas and tables of silver."""

from typing import Any

import dataframely as dy

from data import lake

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
    is_placeholder = dy.Bool(nullable=False)  # stands in for any team at offseasons


class Districts(dy.Schema):
    season = dy.Int16(nullable=False)
    district_key = dy.String(primary_key=True)
    abbreviation = dy.String(nullable=False)
    name = dy.String(nullable=False)
    dcmp_advancement_count = dy.Int16(nullable=True)
    cmp_advancement_count = dy.Int16(nullable=True)


class DistrictRankings(dy.Schema):
    """Left out for seasons without district points: 2021, and any yet to start."""

    season = dy.Int16(nullable=False)
    district_key = dy.String(primary_key=True)
    team_key = dy.String(primary_key=True)
    base_team_key = dy.String(nullable=False)
    rank = dy.Int16(nullable=False)
    point_total = dy.Int16(nullable=False)  # of its events, bonuses and adjustments
    rookie_bonus = dy.Int16(nullable=False)
    other_bonus = dy.Int16(nullable=True)  # 2022 only
    adjustments = dy.Int16(nullable=False)  # can be negative


class DistrictRankingEvents(dy.Schema):
    """One row per event that counts toward a team's `point_total`."""

    season = dy.Int16(nullable=False)
    district_key = dy.String(primary_key=True)
    team_key = dy.String(primary_key=True)
    event_key = dy.String(primary_key=True)
    base_team_key = dy.String(nullable=False)
    is_district_cmp = dy.Bool(nullable=False)  # or one of its divisions
    qual_points = dy.Int16(nullable=False)
    alliance_points = dy.Int16(nullable=False)
    elim_points = dy.Int16(nullable=False)
    award_points = dy.Int16(nullable=False)
    total_points = dy.Int16(nullable=False)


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
    is_official = dy.Bool(nullable=False)  # not an offseason or preseason event
    is_cancelled = dy.Bool(nullable=False)


class EventWebcasts(dy.Schema):
    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    position = dy.Int16(primary_key=True)
    type = dy.String(nullable=False)  # twitch, youtube, ...
    channel = dy.String(nullable=False)
    file = dy.String(nullable=True)
    date = dy.String(nullable=True)  # as `2025-03-01`


class EventTeams(dy.Schema):
    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    team_key = dy.String(primary_key=True)  # `frc254B` is a second robot of `frc254`
    base_team_key = dy.String(nullable=False)  # `frc254` for both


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
    # Null for ties and unplayed matches, and for most of 2015, which had no winners. Not
    # always the higher score, as a tie can have a winner in playoffs.
    winning_alliance = dy.String(nullable=True)


class MatchAlliances(dy.Schema):
    season = dy.Int16(nullable=False)
    match_key = dy.String(primary_key=True)
    alliance = dy.String(primary_key=True)  # red or blue
    event_key = dy.String(nullable=False)
    score = dy.Int32(nullable=True)  # null if unplayed
    score_breakdown = dy.String(nullable=True)  # JSON; its fields change every season


class MatchAllianceTeams(dy.Schema):
    season = dy.Int16(nullable=False)
    match_key = dy.String(primary_key=True)
    alliance = dy.String(primary_key=True)
    position = dy.Int16(primary_key=True)  # from 1, like `Robot1` in score breakdowns
    event_key = dy.String(nullable=False)
    team_key = dy.String(nullable=True)  # null if TBA does not know the team
    base_team_key = dy.String(nullable=True)
    is_surrogate = dy.Bool(nullable=False)
    is_disqualified = dy.Bool(nullable=False)


class MatchVideos(dy.Schema):
    season = dy.Int16(nullable=False)
    match_key = dy.String(primary_key=True)
    position = dy.Int16(primary_key=True)
    event_key = dy.String(nullable=False)
    type = dy.String(nullable=False)
    video_key = dy.String(nullable=False)
    start_seconds = dy.Int32(nullable=True)  # where the match starts, in a long video


class EventRankings(dy.Schema):
    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    team_key = dy.String(primary_key=True)
    base_team_key = dy.String(nullable=False)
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
    base_team_key = dy.String(nullable=False)
    is_backup = dy.Bool(nullable=False)
    replaced_team_key = dy.String(nullable=True)  # for backups, until 2022


class EventAwards(dy.Schema):
    """One row per recipient: a team, a person, or both."""

    season = dy.Int16(nullable=False)
    event_key = dy.String(primary_key=True)
    award_type = dy.Int16(primary_key=True)  # stable, while names vary by year
    position = dy.Int16(primary_key=True)
    name = dy.String(nullable=False)
    team_key = dy.String(nullable=True)
    base_team_key = dy.String(nullable=True)
    awardee = dy.String(nullable=True)


TEAMS = lake.Table("silver.teams", Teams)
DISTRICTS = lake.Table(
    "silver.districts", Districts, partition_by=Districts.season.name
)
DISTRICT_RANKINGS = lake.Table(
    "silver.district_rankings",
    DistrictRankings,
    partition_by=DistrictRankings.season.name,
)
DISTRICT_RANKING_EVENTS = lake.Table(
    "silver.district_ranking_events",
    DistrictRankingEvents,
    partition_by=DistrictRankingEvents.season.name,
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
