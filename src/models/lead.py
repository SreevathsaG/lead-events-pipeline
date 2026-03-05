"""
models/lead.py
--------------
Data models representing the Lead and LeadEvent entities.
Using dataclasses for clean, typed, immutable value objects.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum
from typing import Optional


class LeadState(IntEnum):
    """Numeric lead states as defined in the source system."""
    SOLD = 0
    CANCELLATION_REQUESTED = 1
    CANCELLATION_CONFIRMED = 2
    CANCELLATION_REJECTED = 3


class EventType:
    """String constants for lead event types (avoids magic strings)."""
    LEAD_SOLD = "LeadSold"
    LEAD_CANCELLATION_REQUESTED = "LeadCancellationRequested"
    LEAD_CANCELLED = "LeadCancelled"
    LEAD_CANCELLATION_REJECTED = "LeadCancellationRejected"

    # Map from LeadState to EventType string
    STATE_TO_EVENT: dict[int, str] = {
        LeadState.SOLD: LEAD_SOLD,
        LeadState.CANCELLATION_REQUESTED: LEAD_CANCELLATION_REQUESTED,
        LeadState.CANCELLATION_CONFIRMED: LEAD_CANCELLED,
        LeadState.CANCELLATION_REJECTED: LEAD_CANCELLATION_REJECTED,
    }


@dataclass
class Lead:
    """
    Represents a single row from the LEADS table.
    Mirrors the SQL/Snowflake schema exactly.
    """
    id: str
    state: int
    created_date_utc: Optional[datetime]
    cancellation_request_date_utc: Optional[datetime]
    cancellation_date_utc: Optional[datetime]
    cancellation_rejection_date_utc: Optional[datetime]
    sold_employee: Optional[str]
    cancelled_employee: Optional[str]
    updated_date_utc: datetime

    @classmethod
    def from_row(cls, row: dict) -> Lead:
        """
        Factory method: construct a Lead from a Snowflake result row dict.
        Column names are Snowflake uppercase conventions.
        """
        return cls(
            id=str(row["ID"]),
            state=int(row["STATE"]),
            created_date_utc=row.get("CREATED_DATE_UTC"),
            cancellation_request_date_utc=row.get("CANCELLATION_REQUEST_DATE_UTC"),
            cancellation_date_utc=row.get("CANCELLATION_DATE_UTC"),
            cancellation_rejection_date_utc=row.get("CANCELLATION_REJECTION_DATE_UTC"),
            sold_employee=row.get("SOLD_EMPLOYEE"),
            cancelled_employee=row.get("CANCELLED_EMPLOYEE"),
            updated_date_utc=row["UPDATED_DATE_UTC"],
        )


@dataclass
class LeadEvent:
    """
    Represents a single row in the LEAD_EVENTS (transformed) table.
    Each Lead produces exactly one LeadEvent based on its current state.
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str = ""
    event_employee: str = ""
    event_date: Optional[datetime] = None
    lead_id: str = ""
    updated_date_utc: datetime = field(default_factory=datetime.utcnow)

    def to_tuple(self) -> tuple:
        """
        Return a tuple for bulk insertion into Snowflake.
        Order matches: (ID, EVENT_TYPE, EVENT_EMPLOYEE, EVENT_DATE, LEAD_ID, UPDATED_DATE_UTC)
        """
        return (
            self.id,
            self.event_type,
            self.event_employee,
            self.event_date,
            self.lead_id,
            self.updated_date_utc,
        )
