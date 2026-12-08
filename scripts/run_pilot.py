"""Explicit, resumable ten-question diagnostic run; gold is never sent to models."""
import argparse
import hashlib
import json
import sys
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bmw_qa.assistant import VectorAssistant
from bmw_qa.config import Config
from bmw_qa.ollama_client import OllamaClient


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    temporary.replace(path)


class RecordingClient(OllamaClient):
    def __init__(self, config):
        super().__init__(config)
        self.calls = []

    def request(self, route, payload=None):
        call = {'route': route, 'payload': payload}
        self.calls.append(call)
        started = time.monotonic()
        try:
            response = super().request(route, payload)
            call['response'] = response
            return response
        except Exception as exc:
            call['error'] = str(exc)
            raise
        finally:
            call['elapsed_seconds'] = time.monotonic() - started


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='results/pilot_vector_v1')
    args = parser.parse_args()
    config = Config.load()
    selection = ROOT / 'experiments/pilot_vector_v1/selection.jsonl'
    lock_path = ROOT / 'benchmark/dev_lock.json'
    lock = json.loads(lock_path.read_text())
    for name, digest in lock['sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Frozen input changed: ' + name)
    rows = [json.loads(line) for line in selection.read_text().splitlines()]
    if [r['id'] for r in rows] != lock['pilot_ids'] or any(r['split'] != 'dev' for r in rows):
        raise ValueError('Selection does not match the dev lock.')
    assistant = VectorAssistant(config)
    client = RecordingClient(config)
    assistant.client = client
    models = {name: client.require_model(name)['digest']
              for name in (config.answer_model, config.embedding_model)}
    if models[config.embedding_model] != assistant.index.manifest['embedding_digest']:
        raise ValueError('Embedding model differs from index.')
    code = sorted((ROOT / 'bmw_qa').glob('*.py')) + [Path(__file__).resolve()]
    manifest = {'variant': 'rag_vector_v1', 'purpose': 'diagnostic_dev_only',
                'config': asdict(config), 'models': models,
                'selection_sha256': sha(selection), 'dev_lock_sha256': sha(lock_path),
                'code_sha256': {str(p.relative_to(ROOT)): sha(p) for p in code},
                'index': assistant.index.manifest}
    output = config.path(args.output)
    output.relative_to(ROOT / 'results')
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / 'manifest.json'
    if manifest_path.exists() and json.loads(manifest_path.read_text()) != manifest:
        raise ValueError('Run inputs differ; use a new output directory.')
    save(manifest_path, manifest)
    failures = 0
    for row in rows:
        path = output / (row['id'] + '.json')
        if path.exists():
            previous = json.loads(path.read_text())
            if previous.get('id') != row['id'] or previous.get('question') != row['question']:
                raise ValueError('Saved result does not match selection.')
            failures += previous['status'] != 'ok'
            print(row['id'], 'saved:', previous['status'], flush=True)
            continue
        client.calls = []
        started = time.monotonic()
        record = {'id': row['id'], 'question': row['question'],
                  'started_at': datetime.now(timezone.utc).isoformat()}
        try:
            # Only question is supplied: no reference, gold pages, type or behavior.
            record.update(status='ok', result=assistant.ask(row['question']))
        except Exception as exc:
            record.update(status='error', error_type=type(exc).__name__, error=str(exc))
            failures += 1
        record.update(elapsed_seconds=time.monotonic() - started, calls=client.calls)
        save(path, record)
        print(row['id'], record['status'], round(record['elapsed_seconds'], 2),
              record.get('result', {}).get('action', record.get('error', '')), flush=True)
        if record['status'] == 'error':
            # Preserve the failure; do not repeatedly call a broken local service.
            break
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
