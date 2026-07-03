# Neobank Webhook Event Normalizer

Provider-agnostic webhook normalization layer for neobank backends.

Neobank products often ingest events from card processors, payment rails, KYC vendors, fraud tools, and ledger services. This component turns provider-shaped payloads into canonical events, applies idempotency, and quarantines malformed data before downstream systems mutate money or customer state.

## Product use cases

- Normalize payment, card, and KYC webhooks into one internal event contract.
- Deduplicate provider retries by deterministic idempotency key.
- Quarantine malformed payloads before they reach ledger or onboarding workflows.
- Emit canonical events to EventBridge, Kafka, SQS, or internal workers.

## Principal-engineer signals

- Canonical schema is explicit at the boundary.
- Provider retry behavior is modeled as idempotent processing.
- Bad payloads are quarantined with reasons, not silently dropped.
- Tests cover accepted, duplicate, unsupported, and malformed events.

## Run

```bash
PYTHONPATH=src python -m unittest discover -s tests
```

## Author

Dambert Munoz

Email: [dmsantillana2705@gmail.com](mailto:dmsantillana2705@gmail.com)

## License

MIT
