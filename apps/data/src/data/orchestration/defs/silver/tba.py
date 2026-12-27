from collections.abc import Iterator

import dagster as dg

from data import lake
from data.pipeline.silver import tba as silver

from ...partitions import seasons
from ..bronze.tba import tba_season, tba_teams


def _key(table: lake.Table) -> dg.AssetKey:
    return dg.AssetKey(table.name.split("."))


@dg.asset(
    key=_key(silver.TEAMS),
    group_name="silver",
    kinds={"deltalake"},
    deps=[tba_teams],
)
def teams() -> dg.MaterializeResult:
    """Every team, past and present."""
    written = silver.build_teams()
    return dg.MaterializeResult(
        metadata={
            "dagster/row_count": written.rows,
            "dropped": written.dropped,
            "changed": written.changed,
        }
    )


@dg.multi_asset(
    name="silver__tba__season",
    specs=[
        dg.AssetSpec(
            _key(table), group_name="silver", kinds={"deltalake"}, deps=[tba_season]
        )
        for table in silver.SEASON_TABLES
    ],
    partitions_def=seasons,
    # Two syncs of the same season can conflict when they write.
    retry_policy=dg.RetryPolicy(max_retries=2, delay=10),
)
def tba_season_tables(
    context: dg.AssetExecutionContext,
) -> Iterator[dg.MaterializeResult]:
    """One op for all of a season's tables, so it reads and starts up only once."""
    for table, written in silver.build_season(int(context.partition_key)):
        yield dg.MaterializeResult(
            asset_key=_key(table),
            metadata={
                "dagster/partition_row_count": written.rows,
                "dropped": written.dropped,
                "changed": written.changed,
            },
        )
