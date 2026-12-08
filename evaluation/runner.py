"""Shared, resumable execution protocol; reference answers never reach ask()."""
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

DATASETS = ('factual', 'retrieval', 'hallucination', 'comparison', 'clarification')
BENCHMARKS = ('v2', 'balanced_v1', 'balanced_expanded_v1')


def benchmark_directory(root, benchmark):
    if benchmark not in BENCHMARKS:
        raise ValueError('Unknown benchmark variant')
    return Path(root) / 'benchmark' / benchmark


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    temporary.replace(path)


def load_rows(root, split, benchmark='v2'):
    root = Path(root)
    if split not in {'dev', 'test'}:
        raise ValueError('Unknown split')
    directory = benchmark_directory(root, benchmark)
    manifest_path = directory / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    if split == 'test' and 'test_runs_blocked' in manifest.get('test_status', ''):
        raise ValueError('Expanded benchmark test compatibility review is pending; test runs blocked.')
    protocol = json.loads((directory / 'protocol.json').read_text())
    for path, digest in protocol['files_sha256'].items():
        if sha(directory / path) != digest:
            raise ValueError('Frozen evaluation protocol changed: ' + path)
    for path, digest in protocol.get('external_files_sha256', {}).items():
        if sha(root / path) != digest:
            raise ValueError('Inherited evaluation protocol changed: ' + path)
    for mapping, base in ((manifest['files_sha256'], directory),
                          (manifest['corpus_sha256'], root)):
        for path, digest in mapping.items():
            if base == root and path.startswith('data/'):
                from .frozen_inputs import resolve_frozen
                resolve_frozen(root,path,digest)
                continue
            if sha(base / path) != digest:
                raise ValueError('Frozen input changed: ' + path)
    rows = [json.loads(line) for name in DATASETS
            for line in (directory / split / (name + '.jsonl')).read_text().splitlines()]
    if any(r['split'] != split or r['benchmark_version'] != manifest['version'] for r in rows):
        raise ValueError('Rows do not match benchmark version/split')
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate IDs')
    return rows, manifest


def require_test_lock(path, plan):
    if not path:
        raise ValueError('Test requires a frozen systems lock; finish dev tuning first.')
    lock = json.loads(Path(path).read_text())
    if lock['benchmark_manifest_sha256'] != plan['benchmark_manifest_sha256']:
        raise ValueError('Systems lock is for a different benchmark.')
    if lock['protocol_sha256'] != plan['protocol_sha256']:
        raise ValueError('Systems lock is for a different evaluation protocol.')
    systems = lock['systems']
    if len({s['system_id'] for s in systems}) != len(systems):
        raise ValueError('Duplicate system IDs in lock')
    expected = {key: plan[key] for key in ('system_id', 'config_sha256', 'implementation_sha256', 'models')}
    if expected not in systems:
        raise ValueError('System/config/code/model digests do not match the final systems lock.')


def execute(rows, assistant, output, plan, *, retry_errors=False, progress=None, stop_on_error=True):
    """One independent ask(question) per row; completed records are never regenerated."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / 'manifest.json'
    if manifest_path.exists():
        if json.loads(manifest_path.read_text()) != plan:
            raise ValueError('Run inputs changed; use a new run directory.')
    else:
        save(manifest_path, plan)
    if [r['id'] for r in rows] != plan['selected_ids']:
        raise ValueError('Run plan IDs differ from rows.')
    manifest_sha = sha(manifest_path)
    records = []
    for row in rows:
        path = output / 'records' / (row['id'] + '.json')
        if path.exists():
            record = json.loads(path.read_text())
            if (record.get('run_manifest_sha256') != manifest_sha or record.get('question') != row['question']
                    or record.get('id') != row['id']):
                raise ValueError('Saved record belongs to another run or question.')
            if record['status'] == 'ok' or not retry_errors:
                records.append(record)
                if progress:
                    progress(row['id'], 'saved_' + record['status'])
                if record['status'] == 'error' and stop_on_error:
                    break
                continue
            archive = output / 'attempts' / row['id'] / (sha(path) + '.json')
            save(archive, record)
        started = time.monotonic()
        record = {key: row[key] for key in ('id', 'dataset', 'split', 'question')}
        record.update(run_manifest_sha256=manifest_sha,
                      started_at=datetime.now(timezone.utc).isoformat())
        if hasattr(assistant, 'reset_trace'):
            assistant.reset_trace()
        try:
            result = assistant.ask(row['question'])
            if (not isinstance(result, dict) or result.get('action') not in
                    {'answer', 'clarify', 'abstain', 'correct_premise'} or
                    not isinstance(result.get('answer'), str) or not result['answer'].strip()):
                raise ValueError('System did not return a valid nonempty answer/action object.')
            record.update(status='ok', result=result)
            if plan.get('models') and result.get('answer_model_digest') != plan['models']['answer']:
                raise ValueError('Answer model digest changed during run.')
            if plan.get('models') and result.get('embedding_model_digest') != plan['models']['embedding']:
                raise ValueError('Embedding model digest changed during run.')
        except Exception as exc:
            record.update(status='error', error_type=type(exc).__name__, error=str(exc))
        record['elapsed_seconds'] = time.monotonic() - started
        if hasattr(assistant, 'trace'):
            try:
                record['trace'] = assistant.trace()
            except Exception as exc:
                record.update(status='error', error_type='TraceError', error=str(exc))
        save(path, record)
        records.append(record)
        if progress:
            progress(row['id'], record['status'])
        if record['status'] == 'error' and stop_on_error:
            break
    return records
