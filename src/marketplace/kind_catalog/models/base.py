from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, Self

from marketplace.consts.authoring import DEFAULT_AUTHOR, DEFAULT_VERSION
from marketplace.kind_catalog.kinds import Kind, KindConfig
from marketplace.kind_catalog.registry import get_kind

COMMON_METADATA_FIELDS = frozenset({"name", "description", "tags", "author", "version", "origin"})


@dataclass
class CatalogItem(ABC):
    id: str
    name: str
    description: str
    tags: list[str] = field(default_factory=list)
    author: str = DEFAULT_AUTHOR
    version: str = DEFAULT_VERSION
    origin: str = ""
    content: str = ""
    path: Path | None = None

    kind: ClassVar[Kind]
    # Every metadata.yaml field from_metadata() reads; `validate` flags anything else.
    metadata_fields: ClassVar[frozenset[str]] = COMMON_METADATA_FIELDS

    @property
    def config(self) -> KindConfig:
        return get_kind(self.kind)

    @property
    def label(self) -> str:
        return f"{self.config.icon} {self.name}"

    @classmethod
    def _common_fields(
        cls, item_id: str, metadata: dict[str, Any], content: str, path: Path
    ) -> dict[str, Any]:
        return {
            "id": item_id,
            "name": str(metadata.get("name", item_id)),
            "description": str(metadata.get("description", "")),
            "tags": list(metadata.get("tags") or []),
            "author": str(metadata.get("author", DEFAULT_AUTHOR)),
            "version": str(metadata.get("version", DEFAULT_VERSION)),
            "origin": str(metadata.get("origin", "")),
            "content": content,
            "path": path,
        }

    @classmethod
    @abstractmethod
    def from_metadata(
        cls, item_id: str, metadata: dict[str, Any], content: str, path: Path
    ) -> Self:
        """Build an instance of this kind from parsed metadata and body content."""
