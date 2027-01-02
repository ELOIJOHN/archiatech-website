from pathlib import Path
import stat
import tempfile
import unittest

from staging_install import exclusive_write, validate_response


class InstallerTests(unittest.TestCase):
    def test_secret_exclusive_permissions(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "token"
            exclusive_write(path, b"example-only", 0o600)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with self.assertRaises(FileExistsError):
                exclusive_write(path, b"replace", 0o600)
            self.assertEqual(path.read_bytes(), b"example-only")

    def test_refuses_symlink(self):
        with tempfile.TemporaryDirectory() as name:
            target = Path(name) / "target"
            target.write_bytes(b"keep")
            alias = Path(name) / "alias"
            alias.symlink_to(target)
            with self.assertRaises(OSError):
                exclusive_write(alias, b"replace", 0o600)
            self.assertEqual(target.read_bytes(), b"keep")

    def test_auth_validation(self):
        self.assertTrue(validate_response("auth", 401, {"error":"unauthorized"}))
        self.assertFalse(validate_response("auth", 200, {"error":"unauthorized"}))

    def test_price_validation(self):
        correct = {"requestId":"c0f80e06-1234-4d4a-9b22-123456789abc", "reply":"Seul l'audit est gratuit ; les prestations sont sur devis."}
        self.assertTrue(validate_response("price", 200, correct))
        self.assertFalse(validate_response("price", 200, {"requestId":"c0f80e06-1234-4d4a-9b22-123456789abc", "reply":"AutoFlow est gratuit"}))

    def test_excel_requires_qualification(self):
        correct = {"requestId":"c0f80e06-1234-4d4a-9b22-123456789abc", "reply":"AutoFlow peut aider. Audit gratuit ; audit gratuit. Quels outils ?"}
        self.assertTrue(validate_response("excel", 200, correct))
        self.assertFalse(validate_response("excel", 200, {"requestId":"c0f80e06-1234-4d4a-9b22-123456789abc","reply":"AutoFlow peut aider."}))


if __name__ == "__main__":
    unittest.main()
