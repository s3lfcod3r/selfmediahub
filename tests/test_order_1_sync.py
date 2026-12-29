"""Eine fehlerhafte Quelle wird übersprungen, ohne vorhandene Medien zu löschen."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import config, db
from app.services import sync


class _Connector:
    kind = "emby"
    source_ref = 1
    source_name = "Test"

    def __init__(self, items=None, error=None, source_ref=1, source_name="Test"):
        self.items = items or []
        self.error = error
        self.source_ref = source_ref
        self.source_name = source_name

    def fetch_items(self):
        if self.error:
            raise self.error
        return self.items


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_data = config.DATA_DIR
        self.old_db = config.DB_PATH
        config.DATA_DIR = self.temp.name
        config.DB_PATH = str(Path(self.temp.name) / "test.db")
        db.init_db()
        db.execute("INSERT INTO sources(id,kind,name,base_url,enabled) VALUES(1,'emby','Test','http://example.com',1)")
        db.execute("INSERT INTO sources(id,kind,name,base_url,enabled) VALUES(2,'emby','Zweit','http://example.org',1)")
        db.execute("INSERT INTO media_items(id,source_kind,source_id,source_ref,item_type,name) VALUES(1,'emby','alt',1,'Film','Vorhanden')")

    def tearDown(self):
        config.DATA_DIR = self.old_data
        config.DB_PATH = self.old_db
        self.temp.cleanup()

    def _run(self, connectors):
        with patch("app.services.sync.build_connectors", return_value=connectors), \
             patch("app.services.sync._enrich_one"), \
             patch("app.services.sync.episode_order.recompute"), \
             patch("app.services.sync.completeness.recompute"), \
             patch("app.services.sync.seasons.recompute"), \
             patch("app.services.sync.coverage.recompute"), \
             patch("app.services.sync.rules.apply_all", return_value={}), \
             patch("app.services.sync.notify.send"):
            return sync.run_sync()

    def test_empty_source_is_skipped_without_deleting(self):
        result = self._run([_Connector(items=[])])
        self.assertEqual(result["sources"], [
            {"kind": "emby", "name": "Test", "ok": False,
             "error": "Quelle Test lieferte leere Liste trotz vorhandenen Medien; Sync abgebrochen."},
        ])
        self.assertEqual(db.query("SELECT COUNT(*) FROM media_items WHERE source_ref=1")[0][0], 1)

    def test_runtime_error_skips_only_that_source(self):
        good = _Connector(source_ref=2, items=[{"source_id": "neu", "item_type": "Film", "name": "Neu"}])
        bad = _Connector(source_ref=1, error=RuntimeError("Kein Admin gefunden"))
        result = self._run([bad, good])
        self.assertEqual(result["sources"][0], {
            "kind": "emby", "name": "Test", "ok": False, "error": "Kein Admin gefunden",
        })
        self.assertEqual(result["sources"][1]["ok"], True)
        self.assertEqual(result["sources"][1]["new"], 1)
        self.assertEqual(db.query("SELECT COUNT(*) FROM media_items WHERE source_ref=1")[0][0], 1)
        self.assertEqual(db.query("SELECT COUNT(*) FROM media_items WHERE source_ref=2")[0][0], 1)


if __name__ == "__main__":
    unittest.main()
