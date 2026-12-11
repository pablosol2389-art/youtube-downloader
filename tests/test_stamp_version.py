import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class VersionStampTests(unittest.TestCase):
    def test_release_tag_version_is_written_to_app_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            shutil.copy2(ROOT / "ytdl.py", root / "ytdl.py")
            scripts = root / "scripts"
            scripts.mkdir()
            shutil.copy2(ROOT / "scripts" / "stamp_version.py", scripts / "stamp_version.py")

            subprocess.run(
                [
                    sys.executable,
                    str(scripts / "stamp_version.py"),
                    "1.1.3",
                    "pablosol2389-art/youtube-downloader",
                ],
                check=True,
                capture_output=True,
                text=True,
            )

            source = (root / "ytdl.py").read_text(encoding="utf-8")
            self.assertRegex(source, re.compile(r'^APP_VERSION = "1\.1\.3"$', re.MULTILINE))


if __name__ == "__main__":
    unittest.main()
