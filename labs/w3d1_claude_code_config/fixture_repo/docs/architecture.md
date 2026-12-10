# Architecture overview

- Dispatch publishes `LoadAssigned` events to the `dispatch.events` Kafka topic.
- Billing consumes `LoadDelivered` events and creates invoices.
- The legacy routing engine exposes a SOAP endpoint that dispatch calls through
  `services/dispatch/app/routing_client.py`. Don't call it from billing.

Terms used across the codebase are defined in @glossary.md.
