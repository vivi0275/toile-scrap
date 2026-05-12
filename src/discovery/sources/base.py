from abc import ABC, abstractmethod
from typing import AsyncIterator
from pydantic import BaseModel


class RawBusiness(BaseModel):
    source: str
    source_id: str | None = None
    business_name: str
    category: str | None = None
    address_raw: str | None = None
    lat: float | None = None
    lng: float | None = None
    phone: str | None = None
    declared_website: str | None = None
    extra: dict = {}


class DiscoveryQuery(BaseModel):
    city: str
    category: str
    bbox: tuple[float, float, float, float] | None = None  # (south, west, north, east)
    country_code: str = "FR"


class DiscoverySource(ABC):
    name: str
    daily_limit: int

    @abstractmethod
    async def discover(self, query: DiscoveryQuery) -> AsyncIterator[RawBusiness]:
        """Yield RawBusiness objects for the given query."""
        ...
