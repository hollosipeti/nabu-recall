"""Real SQLCipher tests for the dev-only vector cache."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"qa"))
sys.path.insert(0,str(ROOT/"nabu_recall"))
from embedding_cache import EmbeddingCache, TABLE
from store import Store


class EmbeddingCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/"test.sqlite3"
        self.store = Store(self.path)
        self.cache = EmbeddingCache(self.store,"synthetic:model-a:v1",3)
        self.now = 2000000000

    def tearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    def add_memory(self, fact="A tesztláda a polcon van."):
        self.store.apply([{"action":"add","fact":fact}])
        return next(r["id"] for r in self.store.memory_list() if r["fact"]==fact)

    def fill(self):
        for snapshot in self.cache.pending(now=self.now):
            self.assertTrue(self.cache.put(snapshot,[1,2,3],now=self.now))

    def test_persistent_encrypted_index_and_missing_coverage(self):
        ident = self.add_memory()
        turn = self.store.add_turn("teszt kérdés","teszt válasz",created=self.now)
        self.assertIsNone(self.cache.complete_vectors(now=self.now))
        self.fill()
        expected = self.cache.complete_vectors(now=self.now)
        self.assertEqual(set(expected),{("memory",ident),("turn",turn)})
        self.store.db.close()
        self.assertNotEqual(self.path.read_bytes()[:16],b"SQLite format 3\x00")
        self.store = Store(self.path)
        self.cache = EmbeddingCache(self.store,"synthetic:model-a:v1",3)
        self.assertEqual(self.cache.complete_vectors(now=self.now),expected)
        self.assertEqual(self.cache.pending(now=self.now),[])

    def test_stale_background_write_after_update(self):
        ident = self.add_memory()
        old = self.cache.pending(now=self.now)[0]
        self.fill()
        self.store.apply([{"action":"update","id":ident,"fact":"Új helyen van."}])
        self.assertEqual(self.store.db.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0],0)
        self.assertFalse(self.cache.put(old,[1,2,3],now=self.now))
        self.assertIsNone(self.cache.complete_vectors(now=self.now))
        self.fill()
        self.assertIsNotNone(self.cache.complete_vectors(now=self.now))

    def test_delete_and_reused_id(self):
        ident = self.add_memory()
        old = self.cache.pending(now=self.now)[0]
        self.fill()
        self.store.remove_memory(ident)
        new = self.add_memory("Másik emlék.")
        self.assertEqual(new,ident)
        self.assertFalse(self.cache.put(old,[1,2,3],now=self.now))
        self.assertIsNone(self.cache.complete_vectors(now=self.now))

    def test_journal_purge_and_expiry(self):
        turn = self.store.add_turn("teszt","válasz",created=self.now)
        old = self.cache.pending(now=self.now)[0]
        self.fill()
        later = self.now+46*86400
        self.assertEqual(self.cache.complete_vectors(now=later),{})
        self.assertFalse(self.cache.put(old,[1,2,3],now=later))
        self.store.purge(later)
        self.assertEqual(self.store.db.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0],0)
        self.assertEqual(self.cache.pending(now=later),[])

    def test_model_change_and_invalid_vectors(self):
        self.add_memory()
        self.fill()
        other = EmbeddingCache(self.store,"synthetic:model-b:v1",3)
        self.assertIsNone(other.complete_vectors(now=self.now))
        snap = other.pending(now=self.now)[0]
        for vector in ([0,0,0],[1,2],[float("nan"),1,2]):
            with self.assertRaises(ValueError):
                other.put(snap,vector,now=self.now)
        self.assertTrue(other.put(snap,[1,2,3],now=self.now))
        self.assertIsNone(self.cache.complete_vectors(now=self.now))
        self.assertIsNotNone(other.complete_vectors(now=self.now))

    def test_corruption_and_transaction_boundary(self):
        self.add_memory()
        self.fill()
        with self.store.db:
            self.store.db.execute(f"UPDATE {TABLE} SET vector=?", (b"bad",))
        self.assertIsNone(self.cache.complete_vectors(now=self.now))
        self.store.db.execute("BEGIN")
        try:
            with self.assertRaises(RuntimeError):
                self.cache.pending(now=self.now)
        finally:
            self.store.db.rollback()

    def test_journal_edit_invalidates_but_processed_flag_does_not(self):
        ident = self.store.add_turn("teszt","válasz",created=self.now)
        self.fill()
        old = self.cache.complete_vectors(now=self.now)
        self.store.processed([ident])
        self.assertEqual(self.cache.complete_vectors(now=self.now),old)
        with self.store.db:
            self.store.db.execute("UPDATE turns SET assistant_text=? WHERE id=?",("javítva",ident))
        self.assertIsNone(self.cache.complete_vectors(now=self.now))

    def test_batch_and_complete_source_cap(self):
        self.add_memory()
        self.store.add_turn("teszt","válasz",created=self.now)
        self.assertEqual(len(self.cache.pending(limit=1,now=self.now)),1)
        self.fill()
        self.assertIsNone(self.cache.complete_vectors(now=self.now,max_sources=1))

    def test_repair_only_derived_rows_and_keyset(self):
        self.add_memory("Első")
        self.add_memory("Második")
        self.fill()
        before = self.store.memory_list()
        with self.store.db:
            self.store.db.execute(f"UPDATE {TABLE} SET vector=?", (b"bad",))
        cursor, removed = self.cache.repair_page(limit=1,now=self.now)
        self.assertEqual(removed,1)
        self.assertIsNotNone(cursor)
        cursor, removed = self.cache.repair_page(after=cursor,limit=1,now=self.now)
        self.assertEqual(removed,1)
        self.assertEqual(self.store.memory_list(),before)
        self.assertIsNone(self.cache.complete_vectors(now=self.now))
        self.fill()
        self.assertIsNotNone(self.cache.complete_vectors(now=self.now))
