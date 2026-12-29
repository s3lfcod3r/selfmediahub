"""Punkt 5: Leere Folgenlisten duerfen vorhandene Episoden nicht loeschen."""
import logging
import tempfile
import unittest
from pathlib import Path

from app import config, db
from app.services import sync


class _EmptyConnector:
    kind = "emby"
    source_ref = 1

    def fetch_episodes(self, source_id):
        return []


class _FullConnector(_EmptyConnector):
    def fetch_episodes(self, source_id):
        return [{"season": 2, "episode": 3, "name": "Neu"}]


class RemainingSyncEpisodeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_data = config.DATA_DIR
        self.old_db = config.DB_PATH
        config.DATA_DIR = self.temp.name
        config.DB_PATH = str(Path(self.temp.name) / "test.db")
        db.init_db()
        db.execute(
            "INSERT INTO media_items(id,source_kind,source_id,source_ref,item_type,name) "
            "VALUES(1,'emby','serie',1,'Serie','Testserie')"
        )
        db.replace_episodes(1, [{"season": 1, "episode": 1, "name": "Vorhanden"}])

    def tearDown(self):
        config.DATA_DIR = self.old_data
        config.DB_PATH = self.old_db
        self.temp.cleanup()

    def test_empty_list_keeps_existing_episodes_and_logs_warning(self):
        records = []
        class Capture(logging.Handler):
            def emit(self, record):
                records.append(record.getMessage())
        handler = Capture()
        sync.logger.addHandler(handler)
        try:
            sync._sync_episodes([_EmptyConnector()], "de")
        finally:
            sync.logger.removeHandler(handler)
        count = db.query("SELECT COUNT(*) FROM episodes WHERE item_id=1")[0][0]
        name = db.get_episodes(1)[0]["name"] if count else "GELÖSCHT"
        print(f"ANZEIGE: Folgen={count}; Name={name}; Warnungen={records}")
        self.assertEqual(count, 1)
        self.assertEqual(name, "Vorhanden")
        self.assertTrue(any("leere" in message.lower() for message in records))

    def test_nonempty_list_still_replaces_existing_episodes(self):
        sync._sync_episodes([_FullConnector()], "de")
        self.assertEqual(db.query("SELECT COUNT(*) FROM episodes WHERE item_id=1")[0][0], 1)
        self.assertEqual(db.get_episodes(1)[0]["name"], "Neu")


if __name__ == "__main__":
    unittest.main()
