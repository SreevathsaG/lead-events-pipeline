"""
services/snowflake_service.py
------------------------------
Encapsulates all Snowflake connectivity and data operations.
Uses the Context Manager pattern to guarantee connection cleanup.
Applies the Repository pattern: callers work with domain objects,
not raw SQL or cursors.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Generator, List

import snowflake.connector
from snowflake.connector import DictCursor

from src.config.settings import SnowflakeConfig
from src.models.lead import Lead, LeadEvent

logger = logging.getLogger(__name__)


class SnowflakeService:
    """
    Manages a single Snowflake connection session.
    Use as a context manager to ensure the connection is always closed:

        with SnowflakeService(config) as svc:
            leads = svc.fetch_all_leads("LEADS")
    """

    def __init__(self, config: SnowflakeConfig) -> None:
        self._config = config
        self._connection: snowflake.connector.SnowflakeConnection | None = None

    # ------------------------------------------------------------------
    # Context manager protocol
    # ------------------------------------------------------------------

    def __enter__(self) -> SnowflakeService:
        self._connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self._disconnect()

    # ------------------------------------------------------------------
    # Connection management (private)
    # ------------------------------------------------------------------

    def _connect(self) -> None:
        """Open a Snowflake connection using settings from config."""
        logger.info("Connecting to Snowflake account: %s", self._config.account)
        try:
            self._connection = snowflake.connector.connect(
                account=self._config.account,
                user=self._config.user,
                password=self._config.password,
                warehouse=self._config.warehouse,
                database=self._config.database,
                schema=self._config.schema,
                role=self._config.role,
                session_parameters={
                    "QUERY_TAG": "LeadEventsPipeline",
                    "TIMEZONE": "UTC",
                },
            )
            logger.info("Snowflake connection established successfully.")
        except Exception as exc:
            logger.error("Failed to connect to Snowflake: %s", exc)
            raise

    def _disconnect(self) -> None:
        """Safely close the Snowflake connection."""
        if self._connection and not self._connection.is_closed():
            self._connection.close()
            logger.info("Snowflake connection closed.")

    @contextmanager
    def _cursor(self) -> Generator[DictCursor, None, None]:
        """Yield a DictCursor and auto-close it after use."""
        if self._connection is None or self._connection.is_closed():
            raise RuntimeError("SnowflakeService is not connected. Use it as a context manager.")
        cursor = self._connection.cursor(DictCursor)
        try:
            yield cursor
        finally:
            cursor.close()

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def fetch_all_leads(self, table_name: str) -> List[Lead]:
        """
        Fetch all rows from the given Leads table and return
        a list of Lead domain objects.
        """
        query = f"""
            SELECT
                ID,
                STATE,
                CREATED_DATE_UTC,
                CANCELLATION_REQUEST_DATE_UTC,
                CANCELLATION_DATE_UTC,
                CANCELLATION_REJECTION_DATE_UTC,
                SOLD_EMPLOYEE,
                CANCELLED_EMPLOYEE,
                UPDATED_DATE_UTC
            FROM {table_name}
            ORDER BY UPDATED_DATE_UTC ASC
        """
        logger.info("Fetching leads from table: %s", table_name)
        try:
            with self._cursor() as cur:
                cur.execute(query)
                rows = cur.fetchall()
            leads = [Lead.from_row(row) for row in rows]
            logger.info("Fetched %d lead records.", len(leads))
            return leads
        except Exception as exc:
            logger.error("Error fetching leads: %s", exc)
            raise

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def upsert_lead_events(self, events: List[LeadEvent], target_table: str) -> int:
        """
        Bulk-upsert a list of LeadEvent records into the target table.
        Uses a TEMP table + MERGE to make the operation idempotent.
        Returns the number of rows inserted/updated.
        """
        if not events:
            logger.info("No events to upsert; skipping.")
            return 0

        logger.info("Upserting %d events into %s", len(events), target_table)

        temp_table = f"{target_table}_STAGING"

        try:
            with self._cursor() as cur:
                # Create a temporary staging table with the same shape
                cur.execute(f"""
                    CREATE TEMPORARY TABLE IF NOT EXISTS {temp_table} (
                        ID              VARCHAR(36),
                        EVENT_TYPE      VARCHAR(100),
                        EVENT_EMPLOYEE  VARCHAR(255),
                        EVENT_DATE      TIMESTAMP_NTZ(9),
                        LEAD_ID         VARCHAR(36),
                        UPDATED_DATE_UTC TIMESTAMP_NTZ(9)
                    )
                """)

                # Truncate staging so it's clean before insert
                cur.execute(f"TRUNCATE TABLE {temp_table}")

                # Bulk insert all events into staging
                tuples = [e.to_tuple() for e in events]
                cur.executemany(
                    f"""
                    INSERT INTO {temp_table}
                        (ID, EVENT_TYPE, EVENT_EMPLOYEE, EVENT_DATE, LEAD_ID, UPDATED_DATE_UTC)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    tuples,
                )
                logger.debug("Staged %d rows in %s.", len(tuples), temp_table)

                # MERGE staging into the real target table
                cur.execute(f"""
                    MERGE INTO {target_table} AS target
                    USING {temp_table} AS source
                        ON target.LEAD_ID = source.LEAD_ID
                        AND target.EVENT_TYPE = source.EVENT_TYPE
                    WHEN MATCHED THEN
                        UPDATE SET
                            target.EVENT_EMPLOYEE   = source.EVENT_EMPLOYEE,
                            target.EVENT_DATE       = source.EVENT_DATE,
                            target.UPDATED_DATE_UTC = source.UPDATED_DATE_UTC
                    WHEN NOT MATCHED THEN
                        INSERT (ID, EVENT_TYPE, EVENT_EMPLOYEE, EVENT_DATE, LEAD_ID, UPDATED_DATE_UTC)
                        VALUES (source.ID, source.EVENT_TYPE, source.EVENT_EMPLOYEE,
                                source.EVENT_DATE, source.LEAD_ID, source.UPDATED_DATE_UTC)
                """)

                # Capture merge statistics
                result = cur.fetchone()
                rows_affected = result.get("number of rows inserted", 0) + result.get("number of rows updated", 0) if result else len(events)

            logger.info("Upsert complete. Rows affected: %d", rows_affected)
            return rows_affected

        except Exception as exc:
            logger.error("Error upserting lead events: %s", exc)
            raise
