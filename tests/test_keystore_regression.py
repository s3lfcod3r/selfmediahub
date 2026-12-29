"""Regressionstests fuer die zwei Schluessel-Fehler (Version 0.7.6).

Nur temporaere Datenordner, keine echten Daten, keine externen Dienste.
"""
import os
import tempfile
import unittest
from pathlib import Path

from cryptography.fernet import Fernet

from app import config, db
from app.services import auth, crypto, keystore

# Fester externer Sitzungs-Schluessel nur fuer Tests (mind. 32 Byte).
ENV_KEY = "fester-test-schluessel-0123456789abcdef"


class KeystoreRegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old = (config.DATA_DIR, config.DB_PATH, config.SECRET_KEY_ENV, config.SECRET_KEY_FILE)
        config.DATA_DIR = self.temp.name
        config.DB_PATH = str(Path(self.temp.name) / "test.db")
        config.SECRET_KEY_ENV = ""
        config.SECRET_KEY_FILE = ""
        self.old_session_env = os.environ.pop("SMH_SESSION_KEY", None)
        db.init_db()

    def tearDown(self):
        config.DATA_DIR, config.DB_PATH, config.SECRET_KEY_ENV, config.SECRET_KEY_FILE = self.old
        if self.old_session_env is not None:
            os.environ["SMH_SESSION_KEY"] = self.old_session_env
        else:
            os.environ.pop("SMH_SESSION_KEY", None)
        self.temp.cleanup()

    @property
    def keys_dir(self):
        return Path(self.temp.name) / "keys"

    # -- Fehler 1: sources_key() ohne vorherigen Anwendungsstart ------------

    def test_generated_source_key_is_persisted_and_reused(self):
        first = keystore.sources_key()
        second = keystore.sources_key()
        self.assertEqual(first, second)
        key_file = self.keys_dir / "sources.key"
        self.assertTrue(key_file.exists())
        self.assertEqual(key_file.read_text(encoding="ascii").strip(), first)
        Fernet(first.encode("ascii"))  # gueltiger Fernet-Schluessel

    def test_crypto_roundtrip_without_lifespan(self):
        token = crypto.encrypt("test-geheimnis")
        self.assertNotEqual(token, "")
        self.assertEqual(crypto.decrypt(token), "test-geheimnis")

    def test_legacy_db_key_keeps_priority(self):
        legacy = Fernet.generate_key().decode("ascii")
        db.set_meta("sources_crypto_key", legacy)
        self.assertEqual(keystore.sources_key(), legacy)

    def test_external_env_keeps_priority_over_generated_file(self):
        file_key = keystore.sources_key()  # erzeugt und legt keys/sources.key an
        external = Fernet.generate_key().decode("ascii")
        config.SECRET_KEY_ENV = external
        self.assertEqual(keystore.sources_key(), external)
        config.SECRET_KEY_ENV = ""
        self.assertEqual(keystore.sources_key(), file_key)

    # -- Fehler 2: session_key() Prioritaet und Rotation --------------------

    def test_env_session_key_beats_existing_key_file(self):
        keystore.ensure_external_keys()
        file_value = keystore._read(self.keys_dir / "sessions.key")
        os.environ["SMH_SESSION_KEY"] = ENV_KEY
        self.assertNotEqual(file_value, ENV_KEY)
        self.assertEqual(keystore.session_key(), ENV_KEY.encode("utf-8"))

    def test_env_session_key_wins_on_fresh_install_after_ensure(self):
        os.environ["SMH_SESSION_KEY"] = ENV_KEY
        keystore.ensure_external_keys()
        self.assertEqual(keystore.session_key(), ENV_KEY.encode("utf-8"))

    def test_generated_session_key_is_persisted_and_reused(self):
        first = keystore.session_key()
        second = keystore.session_key()
        self.assertEqual(first, second)
        self.assertTrue((self.keys_dir / "sessions.key").exists())

    def test_password_change_with_fixed_env_key_ends_old_sessions(self):
        os.environ["SMH_SESSION_KEY"] = ENV_KEY
        keystore.ensure_external_keys()
        auth.create_account("testuser", "altes-passwort")
        old_token = auth.make_session("testuser")
        self.assertTrue(auth.verify_session(old_token))
        # Passwortwechsel-Pfad: darf mit festem ENV-Schluessel keinen Fehler werfen.
        auth.rotate_session_secret()
        self.assertEqual(db.query("SELECT 1 FROM sessions"), [])
        self.assertFalse(auth.verify_session(old_token))
        new_token = auth.make_session("testuser")
        self.assertTrue(auth.verify_session(new_token))

    def test_rotation_without_env_key_still_works(self):
        keystore.ensure_external_keys()
        auth.create_account("testuser", "altes-passwort")
        old_key = keystore.session_key()
        old_token = auth.make_session("testuser")
        self.assertTrue(auth.verify_session(old_token))
        auth.rotate_session_secret()
        self.assertNotEqual(keystore.session_key(), old_key)
        self.assertFalse(auth.verify_session(old_token))
        new_token = auth.make_session("testuser")
        self.assertTrue(auth.verify_session(new_token))

    def test_normal_session_flow_without_rotation(self):
        keystore.ensure_external_keys()
        auth.create_account("testuser", "passwort")
        self.assertEqual(keystore.session_key(), keystore.session_key())
        token = auth.make_session("testuser")
        self.assertTrue(auth.verify_session(token))


if __name__ == "__main__":
    unittest.main()
