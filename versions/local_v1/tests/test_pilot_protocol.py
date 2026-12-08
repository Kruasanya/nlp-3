"""Guard the diagnostic protocol against test leakage and accidental model calls."""
import importlib.util
import json
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from bmw_qa.config import ROOT, Config
from bmw_qa.ollama_client import OllamaClient


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PilotProtocolTests(unittest.TestCase):
    def test_document_closure_and_prior_smoke_are_dev(self):
        lock = json.loads((ROOT / 'benchmark/dev_lock.json').read_text())
        rows = [json.loads(line) for path in (ROOT / 'benchmark').glob('*.jsonl')
                for line in path.read_text().splitlines()]
        dev = set(lock['dev_ids'])
        dev_docs = {p.split(':p')[0] for r in rows if r['id'] in dev for p in r['gold_page_ids']}
        other_docs = {p.split(':p')[0] for r in rows if r['id'] not in dev for p in r['gold_page_ids']}
        self.assertFalse(dev_docs & other_docs)
        self.assertIn('FAC-015', dev)
        self.assertTrue(set(lock['pilot_ids']) <= dev)
        self.assertEqual(lock['test_ids'], [])
        self.assertEqual(set(lock['unassigned_ids']) | dev, {r['id'] for r in rows})

    def test_pilot_covers_five_tasks_and_four_behaviors(self):
        rows = [json.loads(line) for line in
                (ROOT / 'experiments/pilot_vector_v1/selection.jsonl').read_text().splitlines()]
        self.assertEqual(set(Counter(r['dataset'] for r in rows).values()), {2})
        self.assertEqual(len({r['dataset'] for r in rows}), 5)
        self.assertEqual({r['expected_behavior'] for r in rows},
                         {'answer', 'abstain', 'correct_premise', 'clarify'})

    def test_frozen_selection_rebuilds_without_changes(self):
        prepare = load_script('prepare_pilot')
        saved = {}
        with patch.object(Path, 'write_text', lambda path, text: saved.update({str(path): text})), \
                patch('builtins.print'):
            prepare.main()
        for path, content in saved.items():
            self.assertEqual(Path(path).read_text(), content)

    def test_http_trace_preserves_success_and_failure(self):
        runner = load_script('run_pilot')
        client = runner.RecordingClient(Config())
        payload = {'input': ['question only']}
        with patch.object(OllamaClient, 'request', return_value={'embeddings': [[1.0]]}):
            self.assertEqual(client.request('/api/embed', payload), {'embeddings': [[1.0]]})
        with patch.object(OllamaClient, 'request', side_effect=RuntimeError('offline')):
            with self.assertRaises(RuntimeError):
                client.request('/api/chat', {})
        self.assertEqual(client.calls[0]['payload'], payload)
        self.assertIn('response', client.calls[0])
        self.assertEqual(client.calls[1]['error'], 'offline')

    def test_retrieval_counts_unique_pages_and_context_separately(self):
        summary = load_script('summarize_pilot')
        result = {'retrieval': [{'chunk': {'page_id': page}} for page in
                               ['doc:p1', 'doc:p1', 'doc:p2', 'doc:p3']],
                  'context_chunk_ids': ['doc:p1:c0']}
        metrics = summary.retrieval_metrics(result, {'doc:p2'})
        self.assertEqual(metrics['hit@1'], 0)
        self.assertEqual(metrics['hit@3'], 1)
        self.assertEqual(metrics['mrr@5'], 0.5)
        self.assertEqual(metrics['context_hit'], 0)


if __name__ == '__main__':
    unittest.main()
