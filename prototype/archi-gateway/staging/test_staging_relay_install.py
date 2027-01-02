import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from staging_relay_install import issue_certificates, common, mount, RELAY, write_new


class RelayPreparationTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("openssl"), "OpenSSL unavailable")
    def test_certificate_identity_expiry_and_permissions(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name) / "tls"
            # Local development isn't root; only ownership calls are simulated.
            with patch("staging_relay_install.os.chown"):
                issue_certificates(root, os.getgid())
            self.assertEqual(stat.S_IMODE((root / "ca.key").stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE((root / "relay" / "server.key").stat().st_mode), 0o640)
            self.assertFalse((root / "relay" / "ca.key").exists())
            cert = root / "relay" / "server.crt"
            args = ["openssl", "verify", "-CAfile", str(root / "ca.crt"), "-verify_hostname"]
            self.assertEqual(subprocess.run(args + [RELAY, str(cert)], capture_output=True).returncode, 0)
            self.assertNotEqual(subprocess.run(args + ["wrong.invalid", str(cert)], capture_output=True).returncode, 0)
            self.assertEqual(subprocess.run(["openssl", "x509", "-checkend", "604800",
                                           "-noout", "-in", str(cert)], capture_output=True).returncode, 0)

    def test_relay_container_restrictions(self):
        args = common(1001, 1002)
        for expected in ("--pull=never", "--cap-drop=ALL", "--read-only",
                         "--security-opt=no-new-privileges", "1001:1002", "node"):
            self.assertIn(expected, args)
        self.assertNotIn("--privileged", args)
        self.assertNotIn("--publish", args)
        self.assertTrue(mount(Path("/example"), "/relay")[-1].endswith(",readonly"))

    def test_refuse_existing_file(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "key"
            write_new(path, b"example")
            with self.assertRaises(FileExistsError):
                write_new(path, b"replace")
            self.assertEqual(path.read_bytes(), b"example")


if __name__ == "__main__":
    unittest.main()
