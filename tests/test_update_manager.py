import hashlib
import io
import json
import shutil
import unittest
from unittest.mock import patch

import update_manager


class VersionTests(unittest.TestCase):
    def test_comparison_normalizes_v_prefix_and_missing_components(self):
        self.assertTrue(update_manager.is_newer_version("v1.2.1", "1.2"))
        self.assertFalse(update_manager.is_newer_version("1.2.0", "v1.2"))

    def test_invalid_versions_are_rejected(self):
        with self.assertRaises(update_manager.UpdateError):
            update_manager.is_newer_version("latest", "1.2.0")


class AssetSelectionTests(unittest.TestCase):
    def test_assets_match_supported_platform_and_install_format(self):
        self.assertEqual(
            update_manager.select_asset_name("windows_installer", "x86_64"),
            "YouTubeDownloader-Setup.exe",
        )
        self.assertEqual(
            update_manager.select_asset_name("windows_portable", "x86_64"),
            "YouTubeDownloader-Windows-portable.exe",
        )
        self.assertEqual(
            update_manager.select_asset_name("macos_zip", "arm64"),
            "YouTubeDownloader-macOS-arm64.zip",
        )
        self.assertEqual(
            update_manager.select_asset_name("linux_appimage", "aarch64"),
            "YouTubeDownloader-Linux-aarch64.AppImage",
        )
        self.assertEqual(
            update_manager.select_asset_name("linux_deb", "x86_64"),
            "YouTubeDownloader-Linux-x86_64.deb",
        )

    def test_macos_architecture_matches_release_asset_names(self):
        self.assertEqual(
            update_manager.detect_install_type(
                system="darwin",
                machine="x86_64",
                executable="/Applications/YouTube Downloader.app/Contents/MacOS/YouTubeDownloader",
                frozen=True,
            ),
            ("macos_zip", "intel"),
        )

    def test_unbundled_source_run_uses_manual_update(self):
        self.assertEqual(
            update_manager.detect_install_type(
                system="linux",
                machine="x86_64",
                environ={},
                frozen=False,
            ),
            ("manual", "x86_64"),
        )

    def test_checksum_reader_matches_asset_name(self):
        checksum = "a" * 64
        self.assertEqual(
            update_manager._expected_checksum(f"{checksum}  appimage.AppImage\n", "appimage.AppImage"),
            checksum,
        )
        with self.assertRaises(update_manager.UpdateError):
            update_manager._expected_checksum(f"{checksum}  other.AppImage\n", "appimage.AppImage")

    @patch("update_manager.detect_install_type", return_value=("linux_appimage", "x86_64"))
    @patch("update_manager._request")
    def test_release_lookup_selects_matching_asset_and_checksums(self, request, _detect):
        release = {
            "tag_name": "v2.0.0",
            "html_url": "https://github.com/example/project/releases/tag/v2.0.0",
            "assets": [
                {"name": "YouTubeDownloader-Linux-x86_64.AppImage",
                 "browser_download_url": "https://github.com/example/app.AppImage"},
                {"name": "SHA256SUMS", "browser_download_url": "https://github.com/example/SHA256SUMS"},
            ],
        }
        request.return_value = json.dumps(release).encode()

        info = update_manager.check_for_update("1.0.0", "example/project")

        self.assertEqual(info.version, "2.0.0")
        self.assertEqual(info.asset_name, "YouTubeDownloader-Linux-x86_64.AppImage")
        self.assertEqual(info.checksum_url, "https://github.com/example/SHA256SUMS")

    @patch("update_manager.detect_install_type", return_value=("macos_zip", "intel"))
    @patch("update_manager._request", return_value=json.dumps({"tag_name": "v2.0.0", "assets": []}).encode())
    def test_legacy_intel_build_without_new_release_asset_falls_back_to_release_page(
        self, _request, _detect
    ):
        info = update_manager.check_for_update("1.0.0", "example/project")

        self.assertTrue(info.manual)
        self.assertEqual(info.install_type, "macos_zip")
        self.assertEqual(info.release_url, "https://github.com/example/project/releases/latest")

    def test_download_is_accepted_only_when_checksum_matches(self):
        payload = b"verified update"
        asset_name = "YouTubeDownloader-Linux-x86_64.AppImage"
        info = update_manager.UpdateInfo(
            "2.0.0", asset_name, "https://github.com/example/app",
            "https://github.com/example/checksums", "https://github.com/example/release",
            "linux_appimage",
        )
        checksum = f"{hashlib.sha256(payload).hexdigest()}  {asset_name}\n".encode()

        with patch("update_manager.urllib.request.urlopen", return_value=io.BytesIO(payload)), \
                patch("update_manager._request", return_value=checksum):
            artifact = update_manager.download_verified(info)
        try:
            self.assertEqual(artifact.read_bytes(), payload)
        finally:
            shutil.rmtree(artifact.parent)

        with patch("update_manager.urllib.request.urlopen", return_value=io.BytesIO(payload)), \
                patch("update_manager._request", return_value=b"0" * 64 + b"  " + asset_name.encode()):
            with self.assertRaises(update_manager.UpdateError):
                update_manager.download_verified(info)


if __name__ == "__main__":
    unittest.main()
