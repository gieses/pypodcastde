import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from pypodcastde import checkpod, nico
from pypodcastde.blacklist import BLACKLIST_FILE


class BlacklistTests(unittest.TestCase):
    """Verify unavailable episodes are cached until explicitly cleared."""

    @staticmethod
    def episode(*, audio: bool = True) -> dict[str, object]:
        """Build one catalogue episode with or without a usable MP3."""
        return {
            "id": "episode-id",
            "title": "Unavailable",
            "publishDate": "2026-01-01",
            "duration": 1,
            "audios": [{"url": "https://example.org/gone.mp3"}] if audio else [],
        }

    def run_backend(
        self,
        backend: object,
        out: Path,
        **kwargs: bool,
    ) -> int:
        """Run one backend's miner with its source arguments."""
        if backend is checkpod:
            return checkpod.mine(
                checkpod.SHOW_ID,
                checkpod.SHOW_PREFIX,
                out,
                False,
                **kwargs,
            )
        return nico.mine(out, False, **kwargs)

    def test_permanently_missing_audio_is_not_retried(self) -> None:
        """Cache definitive HTTP failures and retry only after an explicit clear."""
        missing = HTTPError("https://example.org/gone.mp3", 404, "Gone", None, None)
        for backend in (checkpod, nico):
            with self.subTest(backend=backend.__name__), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                with (
                    patch.object(backend, "fetch_episodes", return_value=[self.episode()]),
                    patch.object(backend, "download", side_effect=missing) as download,
                ):
                    self.assertEqual(self.run_backend(backend, out), 1)
                    self.assertEqual(download.call_count, 1)
                    self.assertEqual(
                        json.loads((out / BLACKLIST_FILE).read_text(encoding="utf-8")),
                        ["episode-id"],
                    )

                    self.assertEqual(self.run_backend(backend, out), 0)
                    self.assertEqual(download.call_count, 1)

                    self.assertEqual(
                        self.run_backend(backend, out, clear_blacklist=True),
                        1,
                    )
                    self.assertEqual(download.call_count, 2)

    def test_missing_catalogue_audio_is_cached(self) -> None:
        """Remember episodes for which the catalogue has no audio variants."""
        for backend in (checkpod, nico):
            with self.subTest(backend=backend.__name__), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                with patch.object(
                    backend,
                    "fetch_episodes",
                    return_value=[self.episode(audio=False)],
                ):
                    self.assertEqual(self.run_backend(backend, out), 0)
                self.assertEqual(
                    json.loads((out / BLACKLIST_FILE).read_text(encoding="utf-8")),
                    ["episode-id"],
                )

    def test_transient_failure_is_retried(self) -> None:
        """Do not blacklist network errors that may resolve on the next run."""
        for backend in (checkpod, nico):
            with self.subTest(backend=backend.__name__), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                with (
                    patch.object(backend, "fetch_episodes", return_value=[self.episode()]),
                    patch.object(backend, "download", side_effect=OSError("offline")) as download,
                ):
                    self.assertEqual(self.run_backend(backend, out), 1)
                    self.assertFalse((out / BLACKLIST_FILE).exists())
                    self.assertEqual(self.run_backend(backend, out), 1)
                    self.assertEqual(download.call_count, 2)


if __name__ == "__main__":
    unittest.main()
