from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal


@dataclass(frozen=True)
class CanonicalEvent:
    event_id: str
    idempotency_key: str
    provider: str
    event_type: str
    aggregate_id: str
    amount: Decimal | None
    currency: str | None
    status: str
    occurred_at: datetime


@dataclass(frozen=True)
class ProcessResult:
    status: str
    event: CanonicalEvent | None
    reasons: tuple[str, ...]


class WebhookNormalizer:
    def __init__(self):
        self.processed_keys: set[str] = set()
        self.quarantine: list[dict[str, object]] = []

    def process(self, provider: str, payload: dict[str, object]) -> ProcessResult:
        try:
            event = self._normalize(provider, payload)
        except (KeyError, TypeError, ValueError) as exc:
            self.quarantine.append({"provider": provider, "payload": payload, "reason": str(exc)})
            return ProcessResult("quarantined", None, (str(exc),))

        if event.idempotency_key in self.processed_keys:
            return ProcessResult("duplicate", event, ("idempotency-key-seen",))

        self.processed_keys.add(event.idempotency_key)
        return ProcessResult("accepted", event, ("canonical-event-emitted",))

    def _normalize(self, provider: str, payload: dict[str, object]) -> CanonicalEvent:
        if provider == "payment_processor":
            return self._payment_processor(payload)
        if provider == "kyc_provider":
            return self._kyc_provider(payload)
        raise ValueError(f"unsupported provider {provider}")

    def _payment_processor(self, payload: dict[str, object]) -> CanonicalEvent:
        data = self._require_dict(payload, "data")
        amount = Decimal(str(data["amount"]))
        if amount <= 0:
            raise ValueError("payment amount must be positive")
        currency = str(data["currency"]).upper()
        if len(currency) != 3:
            raise ValueError("currency must be ISO-like 3 character code")

        provider_event_id = str(payload["id"])
        payment_id = str(data["payment_id"])
        status = str(data["status"])
        return CanonicalEvent(
            event_id=f"payment:{payment_id}:{status}",
            idempotency_key=f"payment_processor:{provider_event_id}",
            provider="payment_processor",
            event_type=f"payment.{status}",
            aggregate_id=payment_id,
            amount=amount,
            currency=currency,
            status=status,
            occurred_at=self._timestamp(payload.get("created_at")),
        )

    def _kyc_provider(self, payload: dict[str, object]) -> CanonicalEvent:
        data = self._require_dict(payload, "data")
        provider_event_id = str(payload["id"])
        applicant_id = str(data["applicant_id"])
        status = str(data["status"])
        if status not in {"approved", "rejected", "manual_review", "provider_error"}:
            raise ValueError(f"unknown kyc status {status}")

        return CanonicalEvent(
            event_id=f"kyc:{applicant_id}:{status}",
            idempotency_key=f"kyc_provider:{provider_event_id}",
            provider="kyc_provider",
            event_type=f"kyc.{status}",
            aggregate_id=applicant_id,
            amount=None,
            currency=None,
            status=status,
            occurred_at=self._timestamp(payload.get("created_at")),
        )

    @staticmethod
    def _require_dict(payload: dict[str, object], key: str) -> dict[str, object]:
        value = payload[key]
        if not isinstance(value, dict):
            raise TypeError(f"{key} must be an object")
        return value

    @staticmethod
    def _timestamp(value: object) -> datetime:
        if isinstance(value, datetime):
            return value
        if isinstance(value, int | float):
            return datetime.fromtimestamp(value, tz=timezone.utc)
        raise TypeError("created_at must be a unix timestamp or datetime")
