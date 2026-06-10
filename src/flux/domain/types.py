"""Small shared type aliases for the JSON-shaped data that crosses boundaries."""

from typing import Any

# A decoded JSON event payload.
JsonDict = dict[str, Any]
# Kafka message headers as delivered by aiokafka.
Headers = dict[bytes, bytes]
