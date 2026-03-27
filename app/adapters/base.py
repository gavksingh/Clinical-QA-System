"""Abstract base adapter for external data sources."""

from abc import ABC, abstractmethod

import httpx

from app.models.schemas import ParsedQuery, SourceResult


class BaseAdapter(ABC):
    """Base class for external API adapters.

    All adapters accept a shared httpx.AsyncClient for testability
    and connection pooling.
    """

    def __init__(self, http_client: httpx.AsyncClient):
        self.http_client = http_client

    @abstractmethod
    async def search(self, query: ParsedQuery, max_results: int = 20) -> list[SourceResult]:
        """Search the external source and return structured results."""
        ...

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Name identifier for this source."""
        ...
