import queue
import unittest
from pathlib import Path

import ytdl


class DownloadOptionsTests(unittest.TestCase):
    def build_options(self, playlist):
        return ytdl.build_options(
            "mp4",
            "Best (up to 1080p)",
            Path("."),
            playlist,
            queue.Queue(),
        )

    def test_playlist_download_ignores_individual_entry_errors(self):
        options = self.build_options(playlist=True)

        self.assertTrue(options["ignoreerrors"])

    def test_single_video_download_keeps_strict_error_handling(self):
        options = self.build_options(playlist=False)

        self.assertNotIn("ignoreerrors", options)


if __name__ == "__main__":
    unittest.main()
