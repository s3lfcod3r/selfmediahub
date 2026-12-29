"""Tests fuer externe Schluesseldateien in einem frischen Testordner."""
import tempfile
import unittest
from pathlib import Path

from cryptography.fernet import Fernet

from app import config, db
from app.services import keystore


class KeyStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_data = config.DATA_DIR
        self.old_db = config.DB_PATH
        config.DATA_DIR = self.temp.name
        config.DB_PATH = str(Path(self.temp.name) / "test.db")
        db.init_db()

    def tearDown(self):
        config.DATA_DIR = self.old_data
        config.DB_PATH = self.old_db
        self.temp.cleanup()

    def test_fresh_keys_are_external_and_not_in_db(self):
        keystore.ensure_external_keys()
        self.assertIsNone(db.get_meta("sources_crypto_key"))
        self.assertIsNone(db.get_meta("session_secret"))
        self.assertTrue((Path(self.temp.name) / "keys/sources.key").exists())
        self.assertTrue((Path(self.temp.name) / "keys/sessions.key").exists())

    def test_legacy_values_move_to_files(self):
        source = Fernet.generate_key().decode("ascii")
        session = "a" * 64
        db.set_meta("sources_crypto_key", source)
        db.set_meta("session_secret", session)
        keystore.ensure_external_keys()
        self.assertEqual(keystore.sources_key(), source)
        self.assertEqual(keystore.session_key(), session.encode("ascii"))
        self.assertIsNone(db.get_meta("sources_crypto_key"))
        self.assertIsNone(db.get_meta("session_secret"))


if __name__ == "__main__":
    unittest.main()
