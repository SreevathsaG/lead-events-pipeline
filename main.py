"""
main.py
-------
Entry point for the Lead Events transformation pipeline.

Execution flow:
  1. Load configuration from environment variables
  2. Connect to Snowflake
  3. Read all Leads from the source table
  4. Transform each Lead into a LeadEvent (pure business logic)
  5. Upsert the LeadEvents into the target table
  6. Log summary and exit

Run:
    python main.py

Environment:
    Set variables in .env (dev) or inject via CI/CD secrets (prod).
    See .env.example for required keys.
"""

import logging
import sys

from src.config.settings import load_config
from src.services.snowflake_service import SnowflakeService
from src.transformations.lead_event_transformer import LeadEventTransformer
from src.utils.logger import setup_logging


def run_pipeline() -> None:
    """
    Orchestrates the end-to-end lead event transformation pipeline.
    Raises exceptions on unrecoverable errors so the calling process
    receives a non-zero exit code.
    """
    logger = logging.getLogger(__name__)
    logger.info("=== Lead Events Pipeline — Starting ===")

    # ------------------------------------------------------------------
    # 1. Load configuration (raises EnvironmentError if secrets missing)
    # ------------------------------------------------------------------
    config = load_config()
    logger.info(
        "Configuration loaded — source: %s, target: %s",
        config.source_table, config.target_table
    )

    # ------------------------------------------------------------------
    # 2-5. Connect, read, transform, write — all within a managed session
    # ------------------------------------------------------------------
    transformer = LeadEventTransformer()

    with SnowflakeService(config.snowflake) as snowflake:

        # Step 2: Read raw leads from Snowflake
        leads = snowflake.fetch_all_leads(config.source_table)

        if not leads:
            logger.warning("No leads found in '%s'. Nothing to transform.", config.source_table)
            return

        logger.info("Read %d lead records from '%s'.", len(leads), config.source_table)

        # Step 3: Transform leads → events (pure, no DB calls)
        events = transformer.transform(leads)

        if not events:
            logger.warning("Transformation produced 0 events. Check data quality.")
            return

        # Step 4: Upsert events into target table
        rows_affected = snowflake.upsert_lead_events(events, config.target_table)

        logger.info(
            "Pipeline complete — %d events upserted into '%s'.",
            rows_affected, config.target_table
        )

    logger.info("=== Lead Events Pipeline — Finished Successfully ===")


if __name__ == "__main__":
    # Load logging first so all subsequent messages are formatted
    _config = load_config()
    setup_logging(_config.log_level)

    try:
        run_pipeline()
        sys.exit(0)
    except EnvironmentError as env_err:
        logging.getLogger(__name__).critical(
            "Configuration error: %s", env_err
        )
        sys.exit(2)
    except Exception as err:
        logging.getLogger(__name__).critical(
            "Unhandled exception — pipeline aborted: %s", err, exc_info=True
        )
        sys.exit(1)
