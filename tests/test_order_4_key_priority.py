"""Punkt 4: ENV und Schluesseldatei haben Vorrang vor der Dateia blage."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.fernet import Fernet

from app import config, db
from app.services import keystore


class KeyPriorityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_data = config.DATA_DIR
        self.old_db = config.DB_PATH
        self.old_env = config.SECRET_KEY_ENV
        self.old_file = config.SECRET_KEY_FILE
        config.DATA_DIR = self.temp.name
        config.DB_PATH = str(Path(self.temp.name) / "test.db")
        config.SECRET_KEY_ENV = ""
        config.SECRET_KEY_FILE = ""
        db.init_db()

    def tearDown(self):
        config.DATA_DIR = self.old_data
        config.DB_PATH = self.old_db
        config.SECRET_KEY_ENV = self.old_env
        config.SECRET_KEY_FILE = self.old_file
        self.temp.cleanup()

    def test_env_has_priority_over_existing_key_file(self):
        env_key = Fernet.generate_key().decode("ascii")
        config.SECRET_KEY_ENV = env_key
        db.set_meta("sources_crypto_key", Fernet.generate_key().decode("ascii"))
        keystore.ensure_external_keys()
        self.assertEqual(keystore.sources_key(), env_key)

    def test_file_has_priority_over_env(self):
        file_key = Fernet.generate_key().decode("ascii")
        env_key = Fernet.generate_key().decode("ascii")
        path = Path(self.temp.name) / "external.key"
        path.write_text(file_key + "\n")
        config.SECRET_KEY_FILE = str(path)
        config.SECRET_KEY_ENV = env_key
        keystore.ensure_external_keys()
        self.assertEqual(keystore.sources_key(), file_key)


if __name__ == "__main__":
    unittest.main()
