"""Persist episode IDs that are known to be unavailable."""

import json
from pathlib import Path

from loguru import logger

BLACKLIST_FILE = "blacklist.json"
PERMANENT_HTTP_CODES = {403, 404, 410}


def is_permanently_unavailable(errors: list[BaseException]) -> bool:
    """Return whether every failed media variant had a permanent HTTP status."""
    return bool(errors) and all(
        getattr(error, "code", None) in PERMANENT_HTTP_CODES for error in errors
    )


class Blacklist:
    """Load and update the unavailable-episode cache for one destination."""

    def __init__(self, destination: Path, *, clear: bool = False) -> None:
        """Load the cache, or remove it when an explicit clear was requested."""
        self.path = destination / BLACKLIST_FILE
        self._ids: set[str] = set()
        self._dirty = False
        if clear:
            try:
                self.path.unlink(missing_ok=True)
            except OSError as exc:
                raise RuntimeError(f"Cannot clear blacklist {self.path}: {exc}") from exc
            logger.info("Cleared unavailable-episode blacklist: {}", self.path)
            return
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Cannot read blacklist {}: {}", self.path, exc)
            return
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            logger.warning("Ignoring invalid blacklist format in {}", self.path)
            return
        self._ids = set(value)

    def __contains__(self, episode_id: str) -> bool:
        """Return whether an episode is cached as unavailable."""
        return episode_id in self._ids

    def add(self, episode_id: str) -> None:
        """Mark an episode as unavailable."""
        if episode_id not in self._ids:
            self._ids.add(episode_id)
            self._dirty = True

    def save(self) -> None:
        """Atomically persist additions made during the current run."""
        if not self._dirty:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".json.part")
        temporary.write_text(
            json.dumps(sorted(self._ids), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(self.path)
        self._dirty = False
