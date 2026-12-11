import hashlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import update_manager


class VersionTests(unittest.TestCase):
    def test_comparison_normalizes_v_prefix_and_missing_components(self):
        self.assertTrue(update_manager.is_newer_version("v1.2.1", "1.2"))
        self.assertFalse(update_manager.is_newer_version("1.2.0", "v1.2"))

    def test_invalid_versions_are_rejected(self):
        with self.assertRaises(update_manager.UpdateError):
            update_manager.is_newer_version("latest", "1.2.0")

    @patch("update_manager._request")
    def test_release_check_returns_latest_version_when_no_update_is_needed(self, request):
        request.return_value = json.dumps({"tag_name": "v1.2.0"}).encode()

        result = update_manager.check_for_release("1.2.0", "example/project")

        self.assertEqual(result.latest_version, "1.2.0")
        self.assertIsNone(result.update)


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

    def test_download_reports_byte_progress_when_content_length_is_available(self):
        payload = b"verified update"
        asset_name = "YouTubeDownloader-Linux-x86_64.AppImage"
        info = update_manager.UpdateInfo(
            "2.0.0", asset_name, "https://github.com/example/app",
            "https://github.com/example/checksums", "https://github.com/example/release",
            "linux_appimage",
        )
        checksum = f"{hashlib.sha256(payload).hexdigest()}  {asset_name}\n".encode()
        response = io.BytesIO(payload)
        response.headers = {"Content-Length": str(len(payload))}
        progress = []

        with patch("update_manager.urllib.request.urlopen", return_value=response), \
                patch("update_manager._request", return_value=checksum):
            artifact = update_manager.download_verified(
                info,
                progress=lambda downloaded, total: progress.append((downloaded, total)),
            )
        try:
            self.assertEqual(progress, [(0, len(payload)), (len(payload), len(payload))])
        finally:
            shutil.rmtree(artifact.parent)


class WindowsUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temporary.name)
        self.target = self.workspace / "YouTubeDownloader.exe"
        self.artifact = self.workspace / "update.exe"
        self.target.write_bytes(b"old app")
        self.artifact.write_bytes(b"updated app")
        self.options = {
            "artifact": str(self.artifact),
            "install_type": "windows_portable",
            "target": str(self.target),
            "version": "2.0.0",
            "workspace": str(self.workspace),
        }

    def tearDown(self):
        self.temporary.cleanup()

    @patch("update_manager._launch_updated_app")
    def test_portable_update_replaces_app_and_relaunches_it(self, launch):
        update_manager._install_windows(self.options, lambda _message: None)

        self.assertEqual(self.target.read_bytes(), b"updated app")
        launch.assert_called_once_with(self.target, self.workspace)

    @patch("update_manager._launch_updated_app", side_effect=update_manager.UpdateError("startup failed"))
    def test_portable_update_restores_old_app_when_relaunch_fails(self, _launch):
        with self.assertRaisesRegex(update_manager.UpdateError, "startup failed"):
            update_manager._install_windows(self.options, lambda _message: None)

        self.assertEqual(self.target.read_bytes(), b"old app")

    @patch("update_manager._launch_updated_app")
    @patch("update_manager.subprocess.run", return_value=subprocess.CompletedProcess([], 0))
    def test_installer_update_waits_for_installer_then_relaunches(self, run, launch):
        self.options["install_type"] = "windows_installer"

        update_manager._install_windows(self.options, lambda _message: None)

        self.assertEqual(run.call_args.args[0][1:], ["/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"])
        launch.assert_called_once_with(self.target, self.workspace)

    @patch("update_manager._launch_updated_app")
    @patch("update_manager.subprocess.run", return_value=subprocess.CompletedProcess([], 1))
    def test_failed_installer_restores_and_reopens_previous_app(self, _run, launch):
        self.options["install_type"] = "windows_installer"

        with self.assertRaisesRegex(update_manager.UpdateError, "installer exited with code 1"):
            update_manager._install_windows(self.options, lambda _message: None)

        self.assertEqual(self.target.read_bytes(), b"old app")
        launch.assert_called_once_with(self.target, self.workspace)


class HelperLaunchTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temporary.name) / "helper"
        self.workspace.mkdir()
        self.artifact = Path(self.temporary.name) / "update.exe"
        self.artifact.write_bytes(b"verified update")
        self.helper = self.workspace / "YouTubeDownloader.exe"

    def tearDown(self):
        self.temporary.cleanup()

    @patch("update_manager._copy_helper_runtime")
    @patch("update_manager._launch_helper")
    @patch("update_manager.tempfile.mkdtemp")
    def test_parent_waits_for_visible_helper_before_returning(self, mkdtemp, launch, copy_runtime):
        mkdtemp.return_value = str(self.workspace)
        copy_runtime.return_value = self.helper

        def start_helper(command, **_kwargs):
            options = json.loads(command[2])
            Path(options["ready_file"]).write_text("ready", encoding="utf-8")
            return Mock(poll=Mock(return_value=None))

        launch.side_effect = start_helper
        info = update_manager.UpdateInfo(
            "2.0.0", "YouTubeDownloader-Setup.exe", "asset", "checksum", "release",
            "windows_installer",
        )

        update_manager.start_update(self.artifact, info)

        self.assertEqual(copy_runtime.call_args.args[1], "windows_installer")
        self.assertIn("--update-helper", launch.call_args.args[0])

    @patch("update_manager._copy_helper_runtime")
    @patch("update_manager._launch_helper")
    @patch("update_manager.tempfile.mkdtemp")
    def test_helper_start_failure_is_reported_before_parent_closes(self, mkdtemp, launch, copy_runtime):
        mkdtemp.return_value = str(self.workspace)
        copy_runtime.return_value = self.helper
        process = Mock(poll=Mock(return_value=1))
        launch.return_value = process
        info = update_manager.UpdateInfo(
            "2.0.0", "YouTubeDownloader-Setup.exe", "asset", "checksum", "release",
            "windows_installer",
        )

        with self.assertRaisesRegex(update_manager.UpdateError, "progress window couldn't be opened"):
            update_manager.start_update(self.artifact, info)


class MacUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temporary.name)
        self.target = self.workspace / "YouTube Downloader.app"
        self.target.mkdir()
        (self.target / "version.txt").write_text("old", encoding="utf-8")
        self.artifact = self.workspace / "update.zip"
        self.artifact.write_bytes(b"archive")
        self.options = {
            "artifact": str(self.artifact),
            "install_type": "macos_zip",
            "target": str(self.target),
            "version": "2.0.0",
            "workspace": str(self.workspace),
        }

    def tearDown(self):
        self.temporary.cleanup()

    @patch("update_manager._launch_updated_app")
    @patch("update_manager.subprocess.run")
    def test_update_replaces_bundle_and_relaunches_it(self, run, launch):
        def fake_ditto(command, **_kwargs):
            if command[1:3] == ["-x", "-k"]:
                new_bundle = Path(command[4]) / "YouTube Downloader.app"
                new_bundle.mkdir()
                (new_bundle / "version.txt").write_text("new", encoding="utf-8")
            else:
                shutil.copytree(command[1], command[2])
            return subprocess.CompletedProcess(command, 0)

        run.side_effect = fake_ditto
        update_manager._install_macos(self.options, lambda _message: None)

        self.assertEqual((self.target / "version.txt").read_text(encoding="utf-8"), "new")
        launch.assert_called_once_with(
            self.target / "Contents" / "MacOS" / "YouTubeDownloader",
            self.workspace,
        )

    @patch("update_manager._launch_updated_app", side_effect=update_manager.UpdateError("startup failed"))
    @patch("update_manager.subprocess.run")
    def test_failed_bundle_restart_restores_and_reopens_old_bundle(self, run, _launch):
        def fake_ditto(command, **_kwargs):
            if command[1:3] == ["-x", "-k"]:
                new_bundle = Path(command[4]) / "YouTube Downloader.app"
                new_bundle.mkdir()
                (new_bundle / "version.txt").write_text("new", encoding="utf-8")
            else:
                shutil.copytree(command[1], command[2])
            return subprocess.CompletedProcess(command, 0)

        run.side_effect = fake_ditto
        with self.assertRaisesRegex(update_manager.UpdateError, "startup failed"):
            update_manager._install_macos(self.options, lambda _message: None)

        self.assertEqual((self.target / "version.txt").read_text(encoding="utf-8"), "old")


class LinuxAppImageUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temporary.name)
        self.target = self.workspace / "YouTubeDownloader.AppImage"
        self.artifact = self.workspace / "update.AppImage"
        self.target.write_bytes(b"old app")
        self.artifact.write_bytes(b"updated app")
        self.options = {
            "artifact": str(self.artifact),
            "install_type": "linux_appimage",
            "target": str(self.target),
            "version": "2.0.0",
            "workspace": str(self.workspace),
        }

    def tearDown(self):
        self.temporary.cleanup()

    @patch("update_manager._launch_updated_app")
    def test_update_replaces_image_and_relaunches_it(self, launch):
        update_manager._install_linux_appimage(self.options, lambda _message: None)

        self.assertEqual(self.target.read_bytes(), b"updated app")
        self.assertTrue(self.target.stat().st_mode & 0o111)
        launch.assert_called_once_with(self.target, self.workspace)

    @patch("update_manager._launch_updated_app", side_effect=update_manager.UpdateError("startup failed"))
    def test_failed_image_restart_restores_old_image(self, _launch):
        with self.assertRaisesRegex(update_manager.UpdateError, "startup failed"):
            update_manager._install_linux_appimage(self.options, lambda _message: None)

        self.assertEqual(self.target.read_bytes(), b"old app")


if __name__ == "__main__":
    unittest.main()
