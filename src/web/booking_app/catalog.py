"""Fictional room fixtures, not an authoritative school room inventory."""

from dataclasses import asdict, dataclass
from typing import Literal


@dataclass(frozen=True)
class Room:
    id: str
    name: str
    campus: str
    capacity: int
    booking_mode: Literal["shared_seats", "exclusive_room"]

    def public(self):
        return asdict(self)


ROOMS = (
    Room("demo-library-quiet", "Demo Library Quiet Area", "Demo Campus", 12, "shared_seats"),
    Room("demo-library-study", "Demo Library Study Area", "Demo Campus", 4, "shared_seats"),
    Room("demo-group-small", "Demo Group Room A", "Demo Campus", 4, "exclusive_room"),
    Room("demo-group-large", "Demo Group Room B", "Demo Campus", 8, "exclusive_room"),
)

TIME_SLOTS = tuple(f"{hour:02d}:00" for hour in range(8, 21))

