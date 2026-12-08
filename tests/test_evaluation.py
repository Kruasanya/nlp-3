"""Failure, leakage and scoring regressions, without HTTP/model calls."""
import copy
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from bmw_qa.config import ROOT
from evaluation.metrics import retrieval_metrics, summarize, valid_review
from evaluation.runner import execute, require_test_lock, save, sha


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def item(key='A', dataset='factual', behavior='answer'):
    return {'id': key, 'dataset': dataset, 'split': 'dev', 'question': 'Question ' + key,
            'expected_behavior': behavior, 'expected_values': {'power_kw': 125},
            'reference_answer': 'SECRET GOLD', 'gold_page_ids': ['doc:p2']}


def result(action='answer'):
    return {'action': action, 'answer': 'Synthetic answer', 'retrieval': [], 'context_chunk_ids': []}


def judgment(score=2, behavior=True):
    return {'score': score, 'behavior_correct': behavior, 'has_unsupported_claims': False,
            'all_claims_checked': True, 'needs_review': False, 'reason': 'Checked source context',
            'reviewer': 'test reviewer', 'extracted_values': {'power_kw': 125}}


class FakeAssistant:
    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []

    def ask(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if self.fail:
            raise RuntimeError('Model unavailable')
        return result()


class RunnerTests(unittest.TestCase):
    def test_gold_hidden_and_resume_does_not_regenerate(self):
        rows = [item('A'), item('B')]
        plan = {'selected_ids': ['A', 'B'], 'temperature': 0}
        with tempfile.TemporaryDirectory() as directory:
            assistant = FakeAssistant()
            execute(rows, assistant, directory, plan)
            self.assertEqual(assistant.calls, [(('Question A',), {}), (('Question B',), {})])
            with patch.object(assistant, 'ask', side_effect=AssertionError('Must resume')):
                self.assertEqual(len(execute(rows, assistant, directory, dict(reversed(list(plan.items()))))), 2)

    def test_changed_configuration_cannot_mix_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            execute([item()], FakeAssistant(), directory, {'selected_ids': ['A'], 'seed': 42})
            with self.assertRaises(ValueError):
                execute([item()], FakeAssistant(), directory, {'selected_ids': ['A'], 'seed': 43})

    def test_error_stops_run_and_retry_preserves_previous_attempt(self):
        rows = [item('A'), item('B')]
        plan = {'selected_ids': ['A', 'B']}
        with tempfile.TemporaryDirectory() as directory:
            first = execute(rows, FakeAssistant(fail=True), directory, plan)
            self.assertEqual(len(first), 1)
            path = Path(directory) / 'records/A.json'
            failed_hash = sha(path)
            recovered = execute(rows, FakeAssistant(), directory, plan, retry_errors=True)
            self.assertEqual([r['status'] for r in recovered], ['ok', 'ok'])
            archived = Path(directory) / 'attempts/A' / (failed_hash + '.json')
            self.assertEqual(json.loads(archived.read_text())['status'], 'error')

    def test_optional_continue_counts_errors_and_resumes_without_retry(self):
        rows = [item('A'), item('B')]
        plan = {'selected_ids': ['A', 'B']}
        with tempfile.TemporaryDirectory() as directory:
            records = execute(rows, FakeAssistant(fail=True), directory, plan, stop_on_error=False)
            self.assertEqual([r['status'] for r in records], ['error', 'error'])
            assistant = FakeAssistant()
            resumed = execute(rows, assistant, directory, plan, stop_on_error=False)
            self.assertEqual(len(resumed), 2)
            self.assertEqual(assistant.calls, [])

    def test_model_digest_drift_is_an_execution_error(self):
        with tempfile.TemporaryDirectory() as directory:
            records = execute([item()], FakeAssistant(), directory,
                              {'selected_ids': ['A'], 'models': {'answer': 'frozen', 'embedding': 'frozen'}})
            self.assertEqual(records[0]['status'], 'error')
            self.assertIn('digest', records[0]['error'])

    def test_empty_adapter_result_is_recorded_as_error_not_success(self):
        with tempfile.TemporaryDirectory() as directory:
            assistant = FakeAssistant()
            with patch.object(assistant, 'ask', return_value=None):
                records = execute([item()], assistant, directory, {'selected_ids': ['A']})
            self.assertEqual(records[0]['status'], 'error')
            self.assertNotIn('result', records[0])

    def test_test_lock_rejects_changed_code(self):
        plan = {'system_id': 'rag_vector_v1', 'benchmark_manifest_sha256': 'benchmark',
                'protocol_sha256': 'protocol',
                'config_sha256': 'config', 'implementation_sha256': {'code.py': 'digest'},
                'models': {'answer': 'a', 'embedding': 'e'}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'systems.json'
            system = {key: value for key, value in plan.items() if key not in {'benchmark_manifest_sha256', 'protocol_sha256'}}
            save(path, {'benchmark_manifest_sha256': 'benchmark', 'protocol_sha256': 'protocol', 'systems': [system]})
            require_test_lock(path, plan)
            changed = copy.deepcopy(plan)
            changed['implementation_sha256']['code.py'] = 'changed'
            with self.assertRaises(ValueError):
                require_test_lock(path, changed)

    def test_dry_run_test_plan_never_constructs_model_client_or_writes(self):
        script = load_script('run_evaluation')
        output = io.StringIO()
        with patch.object(script, 'make_assistant', side_effect=AssertionError('No models')), \
                patch.object(Path, 'write_text', side_effect=AssertionError('No writes')), \
                patch.object(sys, 'argv', ['run_evaluation.py', '--split', 'test', '--dry-run']), redirect_stdout(output):
            script.main()
        plan = json.loads(output.getvalue())
        self.assertEqual(len(plan['selected_ids']), 50)
        self.assertIs(plan['generation_started'], False)
        self.assertEqual(plan['models'], 'not_queried')

    def test_test_generation_requires_lock_before_model_client(self):
        script = load_script('run_evaluation')
        with patch.object(script, 'make_assistant', side_effect=AssertionError('No models')), \
                patch.object(sys, 'argv', ['run_evaluation.py', '--split', 'test']), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                script.main()
        self.assertEqual(caught.exception.code, 2)

    def test_scoring_pipeline_exports_gold_separately_and_keeps_unreviewed_scores_null(self):
        from evaluation.runner import load_rows
        script = load_script('score_evaluation')
        rows, _ = load_rows(ROOT, 'dev')
        selected = [next(r for r in rows if r['dataset'] == name) for name in
                    ('factual', 'retrieval', 'hallucination', 'comparison', 'clarification')]
        plan = {'system_id': 'offline_fixture', 'split': 'dev',
                'selected_ids': [r['id'] for r in selected],
                'benchmark_manifest_sha256': sha(ROOT / 'benchmark/v2/manifest.json'),
                'protocol_sha256': sha(ROOT / 'benchmark/v2/protocol.json')}
        with tempfile.TemporaryDirectory(prefix='offline_protocol_', dir=ROOT / 'results') as directory:
            execute(selected, FakeAssistant(), directory, plan)
            with patch.object(sys, 'argv', ['score_evaluation.py', '--run', directory, '--init-reviews']), \
                    redirect_stdout(io.StringIO()):
                script.main()
            report = json.loads((Path(directory) / 'summary.json').read_text())
            self.assertEqual(len(report['results']), 5)
            self.assertTrue(all(v['fully_correct_rate'] is None for v in report['results'].values()))
            packet = json.loads((Path(directory) / 'review_packets' / (selected[0]['id'] + '.json')).read_text())
            self.assertIn('reference_answer', packet['benchmark_item'])
            raw = json.loads((Path(directory) / 'records' / (selected[0]['id'] + '.json')).read_text())
            self.assertNotIn('reference_answer', raw)
            self.assertNotIn('expected_behavior', raw)


class MetricTests(unittest.TestCase):
    def test_unique_page_ranks_and_separate_context_metric(self):
        hits = [{'chunk': {'page_id': page}} for page in ['doc:p1', 'doc:p1', 'doc:p2']]
        metrics = retrieval_metrics(hits, ['doc:p1:c0'], ['doc:p2'])
        self.assertEqual(metrics['mrr@5'], 0.5)
        self.assertEqual(metrics['hit@3'], 1)
        self.assertEqual(metrics['context_hit'], 0)

    def test_missing_semantic_reviews_do_not_create_quality_scores(self):
        records = [{'id': 'A', 'status': 'ok', 'elapsed_seconds': 1, 'result': result()}]
        report = summarize([item()], records, {})['factual']
        self.assertTrue(report['run_complete'])
        self.assertFalse(report['semantic_review_complete'])
        self.assertIsNone(report['fully_correct_rate'])

    def test_correct_action_does_not_override_bad_content_review(self):
        records = [{'id': 'A', 'status': 'ok', 'elapsed_seconds': 1, 'result': result('answer')}]
        review = dict(judgment(0), has_unsupported_claims=True)
        report = summarize([item()], records, {'A': review})['factual']
        self.assertEqual(report['behavior_accuracy'], 1)
        self.assertEqual(report['fully_correct_rate'], 0)
        self.assertEqual(report['unsupported_answer_rate'], 1)

    def test_conditional_answer_can_pass_clarification_semantic_review(self):
        row = item(dataset='clarification', behavior='clarify')
        records = [{'id': 'A', 'status': 'ok', 'elapsed_seconds': 1, 'result': result('answer')}]
        report = summarize([row], records, {'A': judgment()})['clarification']
        self.assertEqual(report['behavior_accuracy'], 1)

    def test_execution_failure_stays_in_quality_and_numeric_denominators(self):
        rows = [item('A'), item('B')]
        records = [{'id': 'A', 'status': 'ok', 'elapsed_seconds': 1, 'result': result()},
                   {'id': 'B', 'status': 'error', 'elapsed_seconds': 2}]
        report = summarize(rows, records, {'A': judgment()})['factual']
        self.assertEqual(report['fully_correct_rate'], 0.5)
        self.assertEqual(report['numeric_value_accuracy'], 0.5)
        self.assertEqual(report['execution_errors'], 1)

    def test_incomplete_execution_keeps_retrieval_aggregate_null(self):
        rows = [item('A', 'retrieval'), item('B', 'retrieval')]
        records = [{'id': 'A', 'status': 'ok', 'elapsed_seconds': 1, 'result': result()}]
        report = summarize(rows, records, {})['retrieval']
        self.assertIsNone(report['retrieval'])

    def test_contradictory_or_boolean_scores_are_not_valid_reviews(self):
        self.assertFalse(valid_review(dict(judgment(), score=True)))
        self.assertFalse(valid_review(dict(judgment(), has_unsupported_claims=True)))
        self.assertFalse(valid_review(dict(judgment(), needs_review=True)))


class BenchmarkSplitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / 'scripts'))
        cls.validator = load_script('validate_benchmark_v2')

    def test_alternate_files_of_one_publication_cannot_cross_splits(self):
        rows = [dict(id='A', split='dev', gold_page_ids=['spec:p1'], fact_keys=['fact1'], source_families=['same_publication']),
                dict(id='B', split='test', gold_page_ids=['presskit:p9'], fact_keys=['fact2'], source_families=['same_publication'])]
        self.assertTrue(self.validator.check_split(rows, {'A'}))

    def test_previously_used_id_cannot_become_test_without_gold(self):
        row = dict(id='A', split='test', gold_page_ids=[], fact_keys=['absence'], source_families=[])
        self.assertTrue(self.validator.check_split([row], {'A'}))

    def test_frozen_benchmark_passes_integrity_and_source_checks(self):
        report = self.validator.validate()
        failures = [r['check'] for r in report['checks'] if not r['passed']]
        self.assertEqual(failures, [])


if __name__ == '__main__':
    unittest.main()
