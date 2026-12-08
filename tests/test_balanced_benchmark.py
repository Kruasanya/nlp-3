"""Regressions for the second benchmark and explicit evaluator profile selection."""
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from bmw_qa.config import ROOT
from evaluation.runner import benchmark_directory, execute, load_rows, sha


def load_script(name):
    sys.path.insert(0, str(ROOT / 'scripts'))
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BalancedTests(unittest.TestCase):
    def test_full_dataset_and_source_validation(self):
        report = load_script('validate_balanced_benchmark').validate()
        self.assertEqual([r['check'] for r in report['checks'] if not r['passed']], [])

    def test_shared_publication_with_different_target_attributes_is_allowed(self):
        rows = [dict(id='A', split='dev', gold_page_ids=['doc:p1'], fact_keys=['model|edition|power'], source_families=['same']),
                dict(id='B', split='test', gold_page_ids=['doc:p2'], fact_keys=['model|edition|boot'], source_families=['same'])]
        self.assertEqual(load_script('validate_balanced_benchmark').split_errors(rows, {'A'}), [])

    def test_same_target_fact_in_other_units_or_source_card_is_rejected(self):
        rows = [dict(id='A', split='dev', gold_page_ids=['spec:p1'], fact_keys=['model|edition|engine_power'], evidence_ids=['kw']),
                dict(id='B', split='test', gold_page_ids=['presskit:p8'], fact_keys=['model|edition|engine_power'], evidence_ids=['hp'])]
        self.assertTrue(load_script('validate_balanced_benchmark').split_errors(rows, {'A'}))

    def test_explicit_balanced_dry_run_uses_the_new_test_without_models(self):
        script = load_script('run_evaluation')
        stream = io.StringIO()
        with patch.object(script, 'make_assistant', side_effect=AssertionError('No model calls')), \
                patch.object(sys, 'argv', ['run_evaluation.py', '--benchmark', 'balanced_v1', '--split', 'test', '--dry-run']), \
                redirect_stdout(stream):
            script.main()
        plan = json.loads(stream.getvalue())
        self.assertEqual(plan['benchmark'], 'balanced_v1')
        self.assertEqual(len(plan['selected_ids']), 50)
        self.assertTrue(all('-B' in key for key in plan['selected_ids']))
        self.assertEqual(plan['models'], 'not_queried')

    def test_review_packets_use_the_profile_stored_in_the_run(self):
        script = load_script('score_evaluation')
        rows, _ = load_rows(ROOT, 'dev', 'balanced_v1')
        row = rows[0]
        plan = dict(system_id='offline_fixture', benchmark='balanced_v1', split='dev', selected_ids=[row['id']],
                    benchmark_manifest_sha256=sha(ROOT / 'benchmark/balanced_v1/manifest.json'),
                    protocol_sha256=sha(ROOT / 'benchmark/balanced_v1/protocol.json'))

        class Fake:
            def ask(self, question):
                return {'action': 'answer', 'answer': 'Synthetic offline fixture', 'retrieval': [], 'context_chunk_ids': []}

        with tempfile.TemporaryDirectory(prefix='balanced_offline_', dir=ROOT / 'results') as directory:
            execute([row], Fake(), directory, plan)
            with patch.object(sys, 'argv', ['score_evaluation.py', '--run', directory, '--init-reviews']), redirect_stdout(io.StringIO()):
                script.main()
            packet = json.loads((Path(directory) / 'review_packets' / (row['id'] + '.json')).read_text())
            summary = json.loads((Path(directory) / 'summary.json').read_text())
            self.assertIn('benchmark/balanced_v1/EVALUATION.md', packet['instruction'])
            self.assertEqual(summary['benchmark'], 'balanced_v1')
            self.assertIsNone(summary['results']['factual']['fully_correct_rate'])
            altered = dict(plan, benchmark='v2')
            (Path(directory) / 'manifest.json').write_text(json.dumps(altered))
            with patch.object(sys, 'argv', ['score_evaluation.py', '--run', directory]):
                with self.assertRaises(ValueError):
                    script.main()

    def test_unknown_profile_cannot_escape_the_benchmark_directory(self):
        with self.assertRaises(ValueError):
            benchmark_directory(ROOT, '../data')

    def test_i5_ordinary_and_sport_power_are_not_collapsed(self):
        rows, _ = load_rows(ROOT, 'test', 'balanced_v1')
        row = next(r for r in rows if r['id'] == 'FAC-B009')
        self.assertEqual(row['expected_values']['system_power_kw'], 230)
        self.assertEqual(row['expected_values']['sport_power_kw'], 250)

    def test_inherited_metric_rules_are_hash_checked(self):
        actual = sha

        def changed(path):
            if Path(path) == ROOT / 'benchmark/v2/EVALUATION.md':
                return 'changed'
            return actual(path)

        with patch('evaluation.runner.sha', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'Inherited evaluation protocol changed'):
                load_rows(ROOT, 'test', 'balanced_v1')


if __name__ == '__main__':
    unittest.main()
