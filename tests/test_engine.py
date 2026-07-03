from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from neobank_webhook_normalizer import WebhookNormalizer


NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


class WebhookNormalizerTests(unittest.TestCase):
    def test_accepts_payment_processor_event_as_canonical_event(self):
        result = WebhookNormalizer().process(
            "payment_processor",
            {
                "id": "evt-1",
                "created_at": NOW,
                "data": {
                    "payment_id": "pay-1",
                    "amount": "25.50",
                    "currency": "usd",
                    "status": "settled",
                },
            },
        )

        self.assertEqual(result.status, "accepted")
        self.assertEqual(result.event.event_type, "payment.settled")
        self.assertEqual(result.event.amount, Decimal("25.50"))
        self.assertEqual(result.event.currency, "USD")

    def test_duplicate_provider_event_is_not_reprocessed(self):
        normalizer = WebhookNormalizer()
        payload = {
            "id": "evt-1",
            "created_at": NOW,
            "data": {"payment_id": "pay-1", "amount": "1", "currency": "USD", "status": "settled"},
        }

        normalizer.process("payment_processor", payload)
        result = normalizer.process("payment_processor", payload)

        self.assertEqual(result.status, "duplicate")
        self.assertEqual(result.reasons, ("idempotency-key-seen",))

    def test_quarantines_malformed_payment_payload(self):
        normalizer = WebhookNormalizer()

        result = normalizer.process(
            "payment_processor",
            {"id": "evt-2", "created_at": NOW, "data": {"payment_id": "pay-2", "amount": "-1", "currency": "USD", "status": "settled"}},
        )

        self.assertEqual(result.status, "quarantined")
        self.assertEqual(len(normalizer.quarantine), 1)
        self.assertIn("payment amount must be positive", result.reasons[0])

    def test_normalizes_kyc_provider_event(self):
        result = WebhookNormalizer().process(
            "kyc_provider",
            {
                "id": "kyc-evt-1",
                "created_at": NOW,
                "data": {"applicant_id": "app-1", "status": "manual_review"},
            },
        )

        self.assertEqual(result.status, "accepted")
        self.assertEqual(result.event.event_type, "kyc.manual_review")
        self.assertEqual(result.event.aggregate_id, "app-1")

    def test_unsupported_provider_is_quarantined(self):
        normalizer = WebhookNormalizer()

        result = normalizer.process("unknown", {"id": "evt-1"})

        self.assertEqual(result.status, "quarantined")
        self.assertIn("unsupported provider unknown", result.reasons[0])


if __name__ == "__main__":
    unittest.main()
