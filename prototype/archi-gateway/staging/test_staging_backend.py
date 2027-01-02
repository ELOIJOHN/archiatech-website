import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from staging_backend import secure_directory, remove_stale_socket


class SocketFilesystemTests(unittest.TestCase):
    def test_create_private_directory(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root) / "socket"
            secure_directory(directory)
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)

    def test_refuse_world_accessible_directory(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root) / "socket"
            directory.mkdir()
            directory.chmod(0o755)
            with self.assertRaises(RuntimeError):
                secure_directory(directory)

    def test_refuse_symlink_directory(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / "target"
            target.mkdir(mode=0o700)
            directory = Path(root) / "socket"
            directory.symlink_to(target)
            with self.assertRaises(RuntimeError):
                secure_directory(directory)

    def test_refuse_regular_file_at_socket(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "gateway.sock"
            path.write_text("keep")
            with self.assertRaises(RuntimeError):
                remove_stale_socket(path)
            self.assertEqual(path.read_text(), "keep")

    def test_remove_owned_stale_socket(self):
        path = Mock()
        path.lstat.return_value = SimpleNamespace(st_mode=stat.S_IFSOCK | 0o600, st_uid=os.getuid())
        remove_stale_socket(path)
        path.unlink.assert_called_once()

    def test_refuse_foreign_socket(self):
        path = Mock()
        path.lstat.return_value = SimpleNamespace(st_mode=stat.S_IFSOCK | 0o600, st_uid=os.getuid()+1)
        with self.assertRaises(RuntimeError):
            remove_stale_socket(path)
        path.unlink.assert_not_called()


if __name__ == "__main__":
    unittest.main()
