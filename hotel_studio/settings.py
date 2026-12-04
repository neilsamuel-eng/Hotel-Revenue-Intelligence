"""Read and validate settings at application entry points."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict


class SyntheticBooking(TypedDict):
    lead_time: int
    nights: int
    adults: int
    children: int


class ConferenceSettings(TypedDict):
    capacity: int
    existing_rates: list[float]
    synthetic_bookings: list[SyntheticBooking]
    commission: float
    relocation_cost: float
    elasticity: float
    reference_rate: float
    min_rate: float
    max_rate: float
    max_extra_inventory: int
    max_displacement_probability: float
    cancellation_shock: float
    competitor_rate: float


class KnowledgeSettings(TypedDict):
    dimensions: int
    top_k: int
    max_characters: int


@dataclass(frozen=True)
class Settings:
    seed: int
    flexible_cancellation_hours: int
    conference_hotel_id: str
    hotels: dict[str, str]
    default_currency: str
    conference: ConferenceSettings
    knowledge: KnowledgeSettings


def load_settings(path: Path = Path("config/studio.json")) -> Settings:
    data = Settings(**json.loads(path.read_text(encoding="utf-8")))
    if (
        not data.hotels
        or len(data.hotels) != len(set(data.hotels.values()))
        or not all(identifier.isidentifier() for identifier in data.hotels.values())
        or len(data.default_currency) != 3
        or not data.default_currency.isascii()
        or not data.default_currency.isupper()
        or data.conference_hotel_id not in data.hotels.values()
        or data.flexible_cancellation_hours <= 0
    ):
        raise ValueError("Invalid hotels, currency or cancellation terms")
    conference = data.conference
    if (
        not conference["synthetic_bookings"]
        or len(conference["existing_rates"]) != len(conference["synthetic_bookings"])
        or not 0 <= conference["cancellation_shock"] <= 1
        or not conference["min_rate"]
        <= conference["competitor_rate"]
        <= conference["max_rate"]
    ):
        raise ValueError("Invalid synthetic conference inputs")
    knowledge = data.knowledge
    if not (
        knowledge["dimensions"] > 0
        and 1 <= knowledge["top_k"] <= 20
        and 1 <= knowledge["max_characters"] <= 40_000
    ):
        raise ValueError("Invalid knowledge index limits")
    return data
