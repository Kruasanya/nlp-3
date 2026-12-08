#!/usr/bin/env python3
"""Run the frozen BMW final test or score its saved answers with Ultra."""
import argparse
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = ROOT / 'version_2'
sys.path[:0] = [str(ROOT), str(VERSION), str(VERSION / 'scripts')]

from evaluation.metrics import retrieval_metrics
from evaluation.runner import DATASETS, execute, load_rows, save, sha
from evaluate_baselines import Baseline, Client, MODELS
from gigachat_qa.runtime import exclusive_run
from score_dev_ultra import MODEL, PROMPT, ask, compact_payload, size

BENCHMARK = ROOT / 'benchmark/balanced_expanded_v1'
REVIEW = ROOT / 'benchmark/final_test_compatibility.json'
CORPUS = ROOT / 'data/processed/chunks.jsonl'
RAG_CONFIGS = {
    'dense': 'dense.json',
    'hybrid': 'hybrid.json',
    'hierarchical': 'hierarchical.json',
    'rerank': 'rerank_economy.json',
    'decomposition': 'decomposition_economy.json',
}
SYSTEMS = (*RAG_CONFIGS, *MODELS)
CONTEXT_BYTES = 12000
MAX_INPUT_BYTES = 20000
MAX_OUTPUT_TOKENS = 768


def reviewed_rows():
    # The shared loader verifies both split hashes, the frozen corpus and protocol.
    _, manifest = load_rows(ROOT, 'dev', BENCHMARK.name)
    audit = json.loads(REVIEW.read_text())
    if (audit['status'] != 'compatible' or audit['benchmark_manifest_sha256'] != sha(BENCHMARK/'manifest.json')
            or audit['corpus_sha256'] != sha(CORPUS)):
        raise ValueError('Final-test compatibility review does not match the current benchmark/corpus.')
    rows = [json.loads(line) for dataset in DATASETS
            for line in (BENCHMARK/'test'/f'{dataset}.jsonl').read_text().splitlines()]
    if (Counter(r['dataset'] for r in rows) != dict.fromkeys(DATASETS, 10)
            or len({r['id'] for r in rows}) != 50
            or any(r['split'] != 'test' or r['benchmark_version'] != manifest['version'] for r in rows)
            or {page for r in rows for page in r['gold_page_ids']} != set(audit['unchanged_gold_pages'])
            or {r['id'] for r in rows if r['expected_behavior'] == 'abstain'} != audit['negative_evidence'].keys()):
        raise ValueError('Final-test rows differ from the compatibility review.')
    return rows


def system_specs():
    specs = {}
    for name, filename in RAG_CONFIGS.items():
        path = VERSION/'configs'/filename
        cfg = json.loads(path.read_text())
        dev = ('rag_extra/dev131_economy' if name in ('rerank', 'decomposition')
               else 'three_rag_auto/dev131_v9')
        original = json.loads((ROOT/'results'/dev/name/'manifest.json').read_text())
        if cfg != original['config']:
            raise ValueError(f'{name}: config differs from the evaluated dev config.')
        specs[name] = {'config': cfg, 'config_sha256': sha(path), 'models': original['models']}
    for name, model in MODELS.items():
        pin = ROOT/'results/baselines/dev131_v2'/name/'provider_version.json'
        version = json.loads(pin.read_text())['response_model']
        specs[name] = {'model': model, 'provider_version': version}
    return specs


def frozen_lock(rows, specs):
    paths = [Path(__file__), ROOT/'scripts/evaluate_baselines.py', ROOT/'scripts/score_dev_ultra.py',
             ROOT/'scripts/compare_judges.py', ROOT/'scripts/compact_judge_input.py',
             ROOT/'version_2/scripts/evaluate_dev.py', *sorted((ROOT/'evaluation').glob('*.py')),
             *sorted((VERSION/'gigachat_qa').glob('*.py'))]
    return {
        'split': 'test', 'benchmark': BENCHMARK.name,
        'benchmark_manifest_sha256': sha(BENCHMARK/'manifest.json'),
        'compatibility_sha256': sha(REVIEW), 'corpus_sha256': sha(CORPUS),
        'selected_ids': [r['id'] for r in rows], 'systems': specs,
        'judge': {'model': MODEL, 'prompt': PROMPT, 'context_bytes': CONTEXT_BYTES,
                  'input_bytes': MAX_INPUT_BYTES, 'output_tokens': MAX_OUTPUT_TOKENS},
        'implementation_sha256': {str(p.relative_to(ROOT)): sha(p) for p in paths},
    }


def generation_plan(lock, system, lock_sha):
    spec = lock['systems'][system]
    return {'split': 'test', 'benchmark': BENCHMARK.name, 'selected_ids': lock['selected_ids'],
            'system_id': system, 'systems_lock_sha256': lock_sha, **spec}


class StopRun(RuntimeError):
    pass


def progress(run, system):
    def show(key, status):
        print(f'{system} {key}: {status}', flush=True)
        if status != 'error':
            return
        record = json.loads((run/'records'/f'{key}.json').read_text())
        error = record.get('error', '')
        if any(f'HTTP {code}' in error for code in (401, 402, 403, 429)) or 'changed during run' in error or 'version changed' in error:
            raise StopRun(error)
    return show


def generate(rows, lock, lock_sha, output, retry_errors):
    from evaluate_dev import Assistant
    from gigachat_qa.rag import load_index

    # Load all indexes before any model calls and verify the config against the freeze.
    indexed = {name: load_index(lock['systems'][name]['config'])[0] for name in RAG_CONFIGS}
    for system, spec in lock['systems'].items():
        run = output/'generation'/system
        if system in RAG_CONFIGS:
            assistant = Assistant(spec['config'], indexed[system])
        else:
            pin = run/'provider_version.json'
            expected = {'model_requested': spec['model'], 'response_model': spec['provider_version']}
            if pin.exists() and json.loads(pin.read_text()) != expected:
                raise ValueError(f'{system}: generation provider pin differs from the systems lock.')
            if not pin.exists():
                save(pin, expected)
            assistant = Baseline(Client(), spec['model'], run)
        execute(rows, assistant, run, generation_plan(lock, system, lock_sha),
                retry_errors=retry_errors, stop_on_error=False, progress=progress(run, system))


class Ultra:
    def __init__(self, cases, pin):
        self.cases = iter(cases)
        self.pin = pin
        self.client = None
        self.calls = []

    def reset_trace(self):
        self.calls = []

    def trace(self):
        return {'generation_calls': self.calls}

    def ask(self, question):
        row, record, case = next(self.cases)
        if question != row['question']:
            raise ValueError('Judge input order changed.')
        if record['status'] == 'error':
            return {'action': 'answer', 'answer': 'Ошибка генерации', 'content_score': 0,
                    'evidence_score': None, 'uncertain': False, 'generation_error': True}
        if size(case['payload']) + len(PROMPT.encode()) > MAX_INPUT_BYTES:
            raise ValueError('Judge input exceeds its frozen byte budget.')
        if self.client is None:
            self.client = Client()
        attempt = {}
        try:
            verdict = ask(self.client, case, attempt, self.pin, MAX_OUTPUT_TOKENS)
        finally:
            self.calls = attempt.get('calls', [])
        return {**verdict, 'action': 'answer', 'answer': verdict['reason'], 'generation_error': False}


def generation_records(rows, lock, lock_sha, output):
    result = {}
    for system in SYSTEMS:
        run = output/'generation'/system
        manifest = run/'manifest.json'
        missing = [row['id'] for row in rows if not (run/'records'/f"{row['id']}.json").exists()]
        if missing or not manifest.is_file():
            raise ValueError(f'{system}: generation incomplete ({len(missing)} missing answers). Resume generate first.')
        if json.loads(manifest.read_text()) != generation_plan(lock, system, lock_sha):
            raise ValueError(f'{system}: generation manifest does not match the systems lock.')
        manifest_sha = sha(manifest)
        result[system] = []
        for row in rows:
            path = run/'records'/f"{row['id']}.json"
            record = json.loads(path.read_text())
            if (record['run_manifest_sha256'] != manifest_sha or record['split'] != 'test'
                    or record['id'] != row['id'] or record['question'] != row['question']
                    or record['status'] not in ('ok', 'error')):
                raise ValueError(f'{system}: generation record differs from frozen test: {path.name}.')
            result[system].append((row, record, sha(path)))
    return result


def score(rows, lock, lock_sha, output, retry_errors):
    records = generation_records(rows, lock, lock_sha, output)
    pages = defaultdict(list)
    for line in CORPUS.read_text().splitlines():
        chunk = json.loads(line)
        pages[chunk['page_id']].append(chunk)
    try:
        for system, entries in records.items():
            run = output/'scores'/system
            cases = []
            for row, record, _ in entries:
                path = run/'records'/f"{row['id']}.json"
                previous = json.loads(path.read_text()) if path.exists() else None
                if previous and (previous['status'] == 'ok' or not retry_errors):
                    continue
                case = {}
                if record['status'] == 'ok':
                    payload = compact_payload(row, record, pages, system in MODELS, CONTEXT_BYTES)
                    case = {'payload': payload, 'answer_catalog': payload['answer_catalog'],
                            'source_catalog': payload['source_catalog'], 'allow_page_source_ids': True}
                cases.append((row, record, case))
            plan = {'split': 'test', 'selected_ids': lock['selected_ids'], 'system_id': system,
                    'systems_lock_sha256': lock_sha, 'source_records_sha256': {r['id']: h for r, _, h in entries}}
            execute(rows, Ultra(cases, output/'scores/provider_version.json'), run, plan,
                    retry_errors=retry_errors, stop_on_error=False, progress=progress(run, system))
    finally:
        report(rows, records, output)


def report(rows, records, output):
    summary = {}
    columns = ('all', *DATASETS)
    lines = ['# BMW QA — финальный test', '',
             'Средний балл содержания по Ultra /2. Ошибки генерации дают 0, ошибки судьи оставляют итог неполным. Цитаты требуют ручной сверки.', '',
             '| Система | Всего | Фактология | Поиск | Галлюцинации | Сравнение | Уточнение | Ген. / судья | Hit@5 | Context Hit |',
             '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for system, entries in records.items():
        grading = {}
        search = []
        failures = []
        judge_errors = 0
        for row, record, _ in entries:
            path = output/'scores'/system/'records'/f"{row['id']}.json"
            score_record = json.loads(path.read_text()) if path.exists() else {}
            verdict = score_record.get('result', {}) if score_record.get('status') == 'ok' else {}
            grading[row['id']] = 0 if record['status'] == 'error' else verdict.get('content_score')
            if score_record.get('status') == 'error' or verdict.get('uncertain'):
                failures.append(row['id'])
            judge_errors += score_record.get('status') == 'error'
            if system in RAG_CONFIGS and row['dataset'] == 'retrieval':
                trace = record.get('trace', {})
                search.append(retrieval_metrics(trace.get('retrieval', []), trace.get('context_chunk_ids', []), row['gold_page_ids']))
        groups = {}
        for group in columns:
            values = [grading[r['id']] for r in rows if group == 'all' or r['dataset'] == group]
            groups[group] = {'mean_content_score': statistics.mean(values) if None not in values else None,
                             'known': sum(v is not None for v in values), 'expected': len(values)}
        retrieval = {k: statistics.mean(m[k] for m in search) for k in ('hit@5', 'context_hit')} if search else {}
        errors = sum(r['status'] == 'error' for _, r, _ in entries)
        summary[system] = {'content': groups, 'generation_errors': errors, 'judge_errors': judge_errors,
                           'review_ids': failures, 'retrieval': retrieval}
        cells = ['—' if groups[k]['mean_content_score'] is None else f"{groups[k]['mean_content_score']:.3f}" for k in columns]
        retrieval_cells = [f'{retrieval[k]:.0%}' if k in retrieval else '—' for k in ('hit@5', 'context_hit')]
        lines.append(' | '.join(['', system, *cells, f'{errors} / {judge_errors}', *retrieval_cells, '']))
    save(output/'summary.json', {'split': 'test', 'systems': summary})
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print(f'Report: {output / "REPORT.md"}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('generate', 'score'))
    parser.add_argument('--output', type=Path, default=ROOT/'results/final_bmw_v1')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--retry-errors', action='store_true')
    args = parser.parse_args()
    output = args.output.resolve()
    output.relative_to(ROOT/'results')
    rows = reviewed_rows()
    lock = frozen_lock(rows, system_specs())
    lock_path = output/'systems_lock.json'
    if lock_path.exists() and json.loads(lock_path.read_text()) != lock:
        raise ValueError('Final-test inputs changed. Preserve the existing run and use a new output directory.')
    if args.stage == 'score' and not lock_path.is_file():
        raise ValueError('Run generate before score.')
    if args.dry_run:
        if args.stage == 'score':
            generation_records(rows, lock, sha(lock_path), output)
        print(f'{args.stage}: {len(rows)} test questions × {len(SYSTEMS)} systems = {len(rows)*len(SYSTEMS)} entries. No API calls or writes.')
        print('Output:', output)
        return
    with exclusive_run():
        if not lock_path.exists():
            save(lock_path, lock)
        run = generate if args.stage == 'generate' else score
        run(rows, lock, sha(lock_path), output, args.retry_errors)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, StopRun, OSError) as exc:
        raise SystemExit(str(exc))
