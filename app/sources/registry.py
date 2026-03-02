"""Auto-discovery registry for data source adapters.

Recursively scans all sub-packages under ``app.sources`` and instantiates
every concrete :class:`BaseSource` subclass it finds.  Adding a new country
or agency only requires dropping a module into the appropriate sub-directory.
"""

from __future__ import annotations

import importlib
import inspect
import logging
import pkgutil
from typing import Optional

import app.sources as _sources_pkg
from app.sources.base import BaseSource

logger = logging.getLogger(__name__)

_SKIP_MODULES = {"base", "registry"}


def discover_source_classes() -> list[type[BaseSource]]:
    """Return all concrete BaseSource subclasses found under ``app.sources``."""
    discovered: dict[str, type[BaseSource]] = {}

    for module_info in pkgutil.walk_packages(
        _sources_pkg.__path__,
        prefix=f"{_sources_pkg.__name__}.",
    ):
        leaf = module_info.name.rsplit(".", 1)[-1]
        if leaf in _SKIP_MODULES or leaf.startswith("_"):
            continue

        try:
            module = importlib.import_module(module_info.name)
        except Exception:
            logger.exception("Failed to import source module: %s", module_info.name)
            continue

        for _attr_name, cls in inspect.getmembers(module, inspect.isclass):
            if cls is BaseSource or not issubclass(cls, BaseSource):
                continue
            if inspect.isabstract(cls):
                continue
            # Only register classes defined in this module (not re-exports).
            if cls.__module__ != module.__name__:
                continue

            source_name = getattr(cls, "name", "")
            if not source_name or source_name == "base":
                logger.warning(
                    "Skipping %s.%s: invalid source name '%s'",
                    cls.__module__, cls.__name__, source_name,
                )
                continue

            if source_name in discovered and discovered[source_name] is not cls:
                other = discovered[source_name]
                raise ValueError(
                    f"Duplicate source name '{source_name}': "
                    f"{other.__module__}.{other.__name__} vs "
                    f"{cls.__module__}.{cls.__name__}"
                )
            discovered[source_name] = cls

    return [discovered[k] for k in sorted(discovered)]


def build_sources(country: Optional[str] = None) -> list[BaseSource]:
    """Instantiate discovered sources, optionally filtered by country code."""
    instances: list[BaseSource] = []
    for cls in discover_source_classes():
        src = cls()
        if country and src.country != country:
            continue
        instances.append(src)

    if not instances and not country:
        logger.warning("No source adapters discovered under app.sources")
    return instances
