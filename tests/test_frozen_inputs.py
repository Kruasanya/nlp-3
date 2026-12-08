import hashlib
import tempfile
import unittest
from pathlib import Path
from evaluation.frozen_inputs import resolve_frozen


class FrozenInputTests(unittest.TestCase):
    def test_changed_current_data_requires_exact_snapshot_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);relative='data/processed/chunks.jsonl'
            current=root/relative;current.parent.mkdir(parents=True);current.write_text('expanded')
            snapshot=root/'data/snapshots/corpus_20261202'/relative
            snapshot.parent.mkdir(parents=True);snapshot.write_text('old')
            digest=hashlib.sha256(b'old').hexdigest()
            self.assertEqual(resolve_frozen(root,relative,digest),snapshot)
            snapshot.write_text('corrupt')
            with self.assertRaises(ValueError):resolve_frozen(root,relative,digest)
