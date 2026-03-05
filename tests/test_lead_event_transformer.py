"""
tests/test_lead_event_transformer.py
--------------------------------------
Unit tests for the LeadEventTransformer.
No database or network calls — pure logic testing.
"""

import unittest
from datetime import datetime

from src.models.lead import EventType, Lead, LeadState
from src.transformations.lead_event_transformer import (
    UNKNOWN_EMPLOYEE,
    LeadEventTransformer,
)


def _make_lead(**kwargs) -> Lead:
    """Helper: build a Lead with sensible defaults; override via kwargs."""
    defaults = {
        "id": "test-lead-id-001",
        "state": LeadState.SOLD,
        "created_date_utc": datetime(2024, 1, 5, 9, 0, 0),
        "cancellation_request_date_utc": None,
        "cancellation_date_utc": None,
        "cancellation_rejection_date_utc": None,
        "sold_employee": "alice@company.com",
        "cancelled_employee": None,
        "updated_date_utc": datetime(2024, 1, 5, 9, 0, 0),
    }
    defaults.update(kwargs)
    return Lead(**defaults)


class TestLeadEventTransformer(unittest.TestCase):

    def setUp(self):
        self.transformer = LeadEventTransformer()

    # ------------------------------------------------------------------
    # State 0: LeadSold
    # ------------------------------------------------------------------

    def test_sold_produces_lead_sold_event(self):
        lead = _make_lead(state=LeadState.SOLD)
        events = self.transformer.transform([lead])
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, EventType.LEAD_SOLD)

    def test_sold_uses_sold_employee(self):
        lead = _make_lead(state=LeadState.SOLD, sold_employee="bob@company.com")
        events = self.transformer.transform([lead])
        self.assertEqual(events[0].event_employee, "bob@company.com")

    def test_sold_uses_created_date(self):
        dt = datetime(2024, 3, 15, 10, 30, 0)
        lead = _make_lead(state=LeadState.SOLD, created_date_utc=dt)
        events = self.transformer.transform([lead])
        self.assertEqual(events[0].event_date, dt)

    def test_sold_missing_date_skips_lead(self):
        lead = _make_lead(state=LeadState.SOLD, created_date_utc=None)
        events = self.transformer.transform([lead])
        self.assertEqual(len(events), 0)  # Skipped due to validation error

    # ------------------------------------------------------------------
    # State 1: LeadCancellationRequested
    # ------------------------------------------------------------------

    def test_cancellation_requested_event_type(self):
        lead = _make_lead(
            state=LeadState.CANCELLATION_REQUESTED,
            cancellation_request_date_utc=datetime(2024, 2, 1, 9, 0),
        )
        events = self.transformer.transform([lead])
        self.assertEqual(events[0].event_type, EventType.LEAD_CANCELLATION_REQUESTED)

    def test_cancellation_requested_employee_is_unknown(self):
        lead = _make_lead(
            state=LeadState.CANCELLATION_REQUESTED,
            cancellation_request_date_utc=datetime(2024, 2, 1, 9, 0),
            sold_employee="carol@company.com",
            cancelled_employee="mgr@company.com",
        )
        events = self.transformer.transform([lead])
        # Must always be Unknown regardless of employee values
        self.assertEqual(events[0].event_employee, UNKNOWN_EMPLOYEE)

    def test_cancellation_requested_uses_request_date(self):
        dt = datetime(2024, 2, 5, 11, 0, 0)
        lead = _make_lead(
            state=LeadState.CANCELLATION_REQUESTED,
            cancellation_request_date_utc=dt,
        )
        events = self.transformer.transform([lead])
        self.assertEqual(events[0].event_date, dt)

    # ------------------------------------------------------------------
    # State 2: LeadCancelled
    # ------------------------------------------------------------------

    def test_cancellation_confirmed_event_type(self):
        lead = _make_lead(
            state=LeadState.CANCELLATION_CONFIRMED,
            cancellation_date_utc=datetime(2024, 3, 5, 11, 0),
            cancelled_employee="mgr1@company.com",
        )
        events = self.transformer.transform([lead])
        self.assertEqual(events[0].event_type, EventType.LEAD_CANCELLED)

    def test_cancellation_confirmed_uses_cancelled_employee(self):
        lead = _make_lead(
            state=LeadState.CANCELLATION_CONFIRMED,
            cancellation_date_utc=datetime(2024, 3, 5, 11, 0),
            cancelled_employee="mgr2@company.com",
        )
        events = self.transformer.transform([lead])
        self.assertEqual(events[0].event_employee, "mgr2@company.com")

    def test_cancellation_confirmed_uses_cancellation_date(self):
        dt = datetime(2024, 3, 10, 15, 0, 0)
        lead = _make_lead(
            state=LeadState.CANCELLATION_CONFIRMED,
            cancellation_date_utc=dt,
            cancelled_employee="mgr1@company.com",
        )
        events = self.transformer.transform([lead])
        self.assertEqual(events[0].event_date, dt)

    # ------------------------------------------------------------------
    # State 3: LeadCancellationRejected
    # ------------------------------------------------------------------

    def test_cancellation_rejected_event_type(self):
        lead = _make_lead(
            state=LeadState.CANCELLATION_REJECTED,
            cancellation_rejection_date_utc=datetime(2024, 4, 5, 11, 0),
        )
        events = self.transformer.transform([lead])
        self.assertEqual(events[0].event_type, EventType.LEAD_CANCELLATION_REJECTED)

    def test_cancellation_rejected_uses_cancelled_employee(self):
        lead = _make_lead(
            state=LeadState.CANCELLATION_REJECTED,
            cancellation_rejection_date_utc=datetime(2024, 4, 5, 11, 0),
            cancelled_employee="mgr1@company.com",
        )
        events = self.transformer.transform([lead])
        self.assertEqual(events[0].event_employee, "mgr1@company.com")        

    def test_cancellation_rejected_uses_rejection_date(self):
        dt = datetime(2024, 4, 10, 12, 0, 0)
        lead = _make_lead(
            state=LeadState.CANCELLATION_REJECTED,
            cancellation_rejection_date_utc=dt,
        )
        events = self.transformer.transform([lead])
        self.assertEqual(events[0].event_date, dt)

    # ------------------------------------------------------------------
    # Bulk / edge cases
    # ------------------------------------------------------------------

    def test_transform_multiple_leads(self):
        leads = [
            _make_lead(id="lead-001", state=LeadState.SOLD),
            _make_lead(
                id="lead-002",
                state=LeadState.CANCELLATION_REQUESTED,
                cancellation_request_date_utc=datetime(2024, 2, 1, 9, 0),
            ),
            _make_lead(
                id="lead-003",
                state=LeadState.CANCELLATION_CONFIRMED,
                cancellation_date_utc=datetime(2024, 3, 5, 11, 0),
                cancelled_employee="mgr@company.com",
            ),
        ]
        events = self.transformer.transform(leads)
        self.assertEqual(len(events), 3)

    def test_transform_empty_list(self):
        events = self.transformer.transform([])
        self.assertEqual(events, [])

    def test_invalid_state_is_skipped(self):
        lead = _make_lead(state=99)  # Invalid state
        events = self.transformer.transform([lead])
        self.assertEqual(len(events), 0)

    def test_lead_id_propagated_to_event(self):
        lead = _make_lead(id="specific-lead-uuid")
        events = self.transformer.transform([lead])
        self.assertEqual(events[0].lead_id, "specific-lead-uuid")

    def test_each_event_has_unique_id(self):
        leads = [_make_lead(id=f"lead-{i:03}") for i in range(5)]
        events = self.transformer.transform(leads)
        ids = [e.id for e in events]
        self.assertEqual(len(set(ids)), 5)


if __name__ == "__main__":
    unittest.main()
