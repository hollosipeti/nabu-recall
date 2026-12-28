"""Deterministic development providers. No devices, external requests or jobs."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Protocol


class PositionProvider(Protocol):
    def position(self, person_entity: str) -> str | None: ...


class TravelTimeProvider(Protocol):
    def minutes(self, origin: str, destination: str) -> int | None: ...


@dataclass(frozen=True)
class SimulatedPositions:
    locations: dict[str, str]

    def position(self, person_entity):
        return self.locations.get(person_entity)


@dataclass(frozen=True)
class SimulatedTravelTimes:
    routes: dict[tuple[str, str], int]

    def minutes(self, origin, destination):
        return self.routes.get((origin, destination))


@dataclass(frozen=True)
class DepartureSimulator:
    positions: PositionProvider
    travel_times: TravelTimeProvider

    def estimate(self, *, starts_at, person_entity, origin, destination, buffer_minutes):
        if not isinstance(starts_at, datetime):
            return {"status": "needs_time"}
        if destination is None:
            return {"status": "needs_destination"}
        if origin is None and person_entity is not None:
            origin = self.positions.position(person_entity)
        if origin is None:
            return {"status": "needs_origin"}
        minutes = self.travel_times.minutes(origin, destination)
        if minutes is None:
            return {"status": "route_unavailable"}
        departure = (starts_at.astimezone(timezone.utc)
                     - timedelta(minutes=minutes + buffer_minutes))
        return {"status": "simulated", "departure_at": departure.isoformat(),
                "travel_minutes": minutes, "buffer_minutes": buffer_minutes}
