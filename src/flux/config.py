"""12-factor configuration via pydantic-settings (env prefix ``FLUX_``)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="FLUX_", extra="ignore")

    service_name: str = "flux-order-engine"
    log_level: str = "INFO"

    # Write side (system of record) — Postgres holds orders + the transactional outbox.
    pg_dsn: str = "postgresql+asyncpg://postgres:pass@localhost:5432/flux"
    # Event log — Kafka/Redpanda carries durable, replayable facts.
    kafka: str = "localhost:9092"
    # Task transport — RabbitMQ provides retry/TTL/DLQ semantics.
    rabbit: str = "amqp://guest:guest@localhost:5672/"
    # Read side (CQRS) — Mongo holds the denormalized order projection.
    mongo: str = "mongodb://localhost:27017"

    # Outbox relay poll interval, seconds.
    relay_poll_seconds: float = 0.5


@lru_cache
def get_settings() -> Settings:
    return Settings()
