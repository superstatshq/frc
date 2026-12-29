"""Rebuilds silver's tables: reads bronze, reshapes, cleans and writes."""

import json
import logging
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime

import polars as pl

from data import lake
from data.pipeline.bronze import tba as bronze
from data.sources.tba import Endpoint

from . import clean, reshape
from .reshape import SEASON_TABLES, Season
from .tables import TEAMS, Row

logger = logging.getLogger(__name__)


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


@dataclass(frozen=True)
class Written:
    """The result of a write."""

    rows: int
    dropped: int
    changed: bool


def _validate(
    table: lake.Table, rows: list[Row], season: int | None = None
) -> pl.DataFrame:
    """Rows as a sorted frame, dropping repeated keys and invalid rows."""
    schema = table.schema
    frame = pl.DataFrame(rows, infer_schema_length=None)
    if frame.is_empty():
        valid = schema.create_empty()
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
    return valid.sort(schema.primary_key())


def _write(
    table: lake.Table, valid: pl.DataFrame, fetched: int, season: int | None = None
) -> Written:
    """Replace a table or season, unless its data is the same.

    `fetched` is the number of rows before cleaning.
    """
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
    return Written(rows=valid.height, dropped=fetched - valid.height, changed=changed)


def build_teams() -> Written:
    """Rebuild `silver.teams`."""
    bodies = _current_bodies(None).values()
    rows = [clean.clean_team(row) for row in reshape.teams(bodies)]
    return _write(TEAMS, _validate(TEAMS, rows), len(rows))


def build_season(year: int) -> Iterator[tuple[lake.Table, Written]]:
    """Rebuild a season of each table in `SEASON_TABLES`."""
    bodies = _current_bodies(year)
    events = json.loads(bodies.get(Endpoint.EVENTS.path(year=year), "[]"))
    districts = json.loads(bodies.get(Endpoint.DISTRICTS.path(year=year), "[]"))
    season = Season(
        year,
        events={event["key"]: event for event in events},
        districts={district["key"]: district for district in districts},
        bodies=bodies,
    )
    # Clean the tables together, as some rules for one need another.
    rows = {
        table.name.removeprefix("silver."): list(reshape(season))
        for table, reshape in SEASON_TABLES.items()
    }
    fetched = {name: len(table_rows) for name, table_rows in rows.items()}
    cleaned = clean.clean_season(year, rows, datetime.now(UTC).date())
    # Validate every table before writing any, so that an error leaves all unchanged.
    frames = {
        table: _validate(table, cleaned[table.name.removeprefix("silver.")], year)
        for table in SEASON_TABLES
    }
    for table, frame in frames.items():
        name = table.name.removeprefix("silver.")
        yield table, _write(table, frame, fetched[name], year)
