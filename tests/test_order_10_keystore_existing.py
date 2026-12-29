"""Punkt 4: Externe Schluessel gelten auch bei vorhandener sources.key."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.fernet import Fernet

from app import config, db
from app.services import keystore


class ExistingKeyStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old = (config.DATA_DIR, config.DB_PATH, config.SECRET_KEY_ENV, config.SECRET_KEY_FILE)
        config.DATA_DIR = self.temp.name
        config.DB_PATH = str(Path(self.temp.name) / "test.db")
        config.SECRET_KEY_ENV = ""
        config.SECRET_KEY_FILE = ""
        db.init_db()
        self.path = Path(self.temp.name) / "keys/sources.key"
        self.path.parent.mkdir(parents=True)
        self.old_key = Fernet.generate_key().decode("ascii")
        self.path.write_text(self.old_key + "\n", encoding="ascii")

    def tearDown(self):
        config.DATA_DIR, config.DB_PATH, config.SECRET_KEY_ENV, config.SECRET_KEY_FILE = self.old
        self.temp.cleanup()

    def test_existing_key_remains_without_external_values(self):
        self.assertEqual(keystore.sources_key(), self.old_key)

    def test_secret_key_env_is_used_with_existing_sources_key(self):
        external = Fernet.generate_key().decode("ascii")
        config.SECRET_KEY_ENV = external
        with patch("app.services.keystore._read", side_effect=lambda path: self.old_key if path == self.path else None):
            result = keystore.sources_key()
            print(f"ANZEIGE: ENV_vorrang={result == external}")
            self.assertEqual(result, external)

    def test_fresh_install_still_creates_a_key(self):
        self.path.unlink()
        keystore.ensure_external_keys()
        first = keystore.sources_key()
        keystore.ensure_external_keys()
        second = keystore.sources_key()
        self.assertEqual(first, second)
        Fernet(first.encode("ascii"))

    def test_missing_secret_file_and_env_stay_consistent_on_fresh_install(self):
        self.path.unlink()
        config.SECRET_KEY_FILE = str(Path(self.temp.name) / "fehlt.key")
        config.SECRET_KEY_ENV = Fernet.generate_key().decode("ascii")
        keystore.ensure_external_keys()
        self.assertEqual(keystore.sources_key(), keystore._read(self.path))

    def test_external_key_does_not_change_existing_key_file(self):
        config.SECRET_KEY_ENV = Fernet.generate_key().decode("ascii")
        keystore.ensure_external_keys()
        self.assertEqual(self.path.read_text(encoding="ascii").strip(), self.old_key)
        self.assertEqual(keystore.sources_key(), config.SECRET_KEY_ENV)
        config.SECRET_KEY_ENV = ""
        self.assertEqual(keystore.sources_key(), self.old_key)

    def test_secret_key_file_is_used_with_existing_sources_key(self):
        external = Fernet.generate_key().decode("ascii")
        external_path = Path(self.temp.name) / "external.key"
        external_path.write_text(external + "\n", encoding="ascii")
        config.SECRET_KEY_FILE = str(external_path)
        with patch("app.services.keystore._read", side_effect=lambda path: self.old_key if path == self.path else external):
            result = keystore.sources_key()
            print(f"ANZEIGE: DATEI_vorrang={result == external}")
            self.assertEqual(result, external)


if __name__ == "__main__":
    unittest.main()
