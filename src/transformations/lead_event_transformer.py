"""
transformations/lead_event_transformer.py
------------------------------------------
Pure transformation logic: converts a list of Lead objects
into a list of LeadEvent objects.

Design:
  - Stateless: no DB calls, no side effects
  - Fully unit-testable without any infrastructure
  - Single Responsibility: one class, one job
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import List, Optional

from src.models.lead import EventType, Lead, LeadEvent, LeadState

logger = logging.getLogger(__name__)

# Sentinel value for events where employee is unknown by design
UNKNOWN_EMPLOYEE = "Unknown"


class LeadEventTransformer:
    """
    Transforms raw Lead records into LeadEvent records.

    Business rules encoded here:
    ─────────────────────────────────────────────────────────────────
    State │ EventType                    │ EventEmployee      │ EventDate
    ──────┼──────────────────────────────┼────────────────────┼──────────────────────────────
      0   │ LeadSold                     │ SoldEmployee       │ CreatedDateUtc
      1   │ LeadCancellationRequested    │ "Unknown"          │ CancellationRequestDateUtc
      2   │ LeadCancelled                │ CancelledEmployee  │ CancellationDateUtc
      3   │ LeadCancellationRejected     │ CancelledEmployee  │ CancellationRejectionDateUtc
    ─────────────────────────────────────────────────────────────────
    """

    def transform(self, leads: List[Lead]) -> List[LeadEvent]:
        """
        Transform all leads into events.
        Skips invalid leads with a warning rather than failing the whole batch.
        Returns a list of LeadEvent objects ready for insertion.
        """
        events: List[LeadEvent] = []
        processed = 0
        skipped = 0

        for lead in leads:
            try:
                event = self._transform_single(lead)
                events.append(event)
                processed += 1
            except (ValueError, KeyError) as exc:
                logger.warning(
                    "Skipping lead ID=%s (state=%s): %s",
                    lead.id, lead.state, exc
                )
                skipped += 1

        logger.info(
            "Transformation complete — processed: %d, skipped: %d, total events: %d",
            processed, skipped, len(events)
        )
        return events

    def _transform_single(self, lead: Lead) -> LeadEvent:
        """
        Map a single Lead to a LeadEvent.
        Raises ValueError if the lead is in an unrecognised state
        or if required date fields are missing.
        """
        state = lead.state
        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)  # Store as naive UTC

        if state == LeadState.SOLD:
            return LeadEvent(
                event_type=EventType.LEAD_SOLD,
                event_employee=self._resolve_employee(lead.sold_employee, required=True, lead_id=lead.id),
                event_date=self._require_date(lead.created_date_utc, "CreatedDateUtc", lead.id),
                lead_id=lead.id,
                updated_date_utc=now_utc,
            )

        elif state == LeadState.CANCELLATION_REQUESTED:
            return LeadEvent(
                event_type=EventType.LEAD_CANCELLATION_REQUESTED,
                event_employee=UNKNOWN_EMPLOYEE,  # Business rule: always Unknown
                event_date=self._require_date(lead.cancellation_request_date_utc, "CancellationRequestDateUtc", lead.id),
                lead_id=lead.id,
                updated_date_utc=now_utc,
            )

        elif state == LeadState.CANCELLATION_CONFIRMED:
            return LeadEvent(
                event_type=EventType.LEAD_CANCELLED,
                event_employee=self._resolve_employee(lead.cancelled_employee, required=True, lead_id=lead.id),
                event_date=self._require_date(lead.cancellation_date_utc, "CancellationDateUtc", lead.id),
                lead_id=lead.id,
                updated_date_utc=now_utc,
            )

        elif state == LeadState.CANCELLATION_REJECTED:
            return LeadEvent(
                event_type=EventType.LEAD_CANCELLATION_REJECTED,
                #event_employee=UNKNOWN_EMPLOYEE,  # Business rule: always Unknown
                event_employee=self._resolve_employee(lead.cancelled_employee, required=True, lead_id=lead.id),                
                event_date=self._require_date(lead.cancellation_rejection_date_utc, "CancellationRejectionDateUtc", lead.id),
                lead_id=lead.id,
                updated_date_utc=now_utc,
            )

        else:
            raise ValueError(f"Unrecognised lead state '{state}' for lead ID={lead.id}")

    @staticmethod
    def _require_date(value: Optional[datetime], field_name: str, lead_id: str) -> datetime:
        """
        Validate that a required date field is present.
        Raises ValueError with a descriptive message if it is None.
        """
        if value is None:
            raise ValueError(
                f"Required date field '{field_name}' is NULL for lead ID={lead_id}. "
                f"Data quality issue in source system."
            )
        return value

    @staticmethod
    def _resolve_employee(value: Optional[str], required: bool, lead_id: str) -> str:
        """
        Resolve an employee email.
        - If present: return as-is.
        - If None and not required: return UNKNOWN_EMPLOYEE.
        - If None and required: log a warning and return UNKNOWN_EMPLOYEE
          (graceful degradation rather than hard failure).
        """
        if value:
            return value
        if required:
            logger.warning(
                "Expected employee email is NULL for lead ID=%s. Defaulting to '%s'.",
                lead_id, UNKNOWN_EMPLOYEE
            )
        return UNKNOWN_EMPLOYEE
