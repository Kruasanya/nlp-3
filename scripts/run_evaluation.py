"""Run frozen benchmark questions with a registered system, or inspect a plan offline."""
import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.runner import BENCHMARKS, benchmark_directory, execute, load_rows, require_test_lock, sha


def implementation_hashes():
    paths = sorted((ROOT / 'bmw_qa').glob('*.py')) + sorted((ROOT / 'evaluation').glob('*.py'))
    paths += sorted((ROOT / 'rag_improved').glob('*.py'))
    paths.append(Path(__file__).resolve())
    return {str(p.relative_to(ROOT)): sha(p) for p in paths}


def make_assistant(config, system='rag_vector_v1'):
    from bmw_qa.assistant import VectorAssistant, make_messages
    if system == 'rag_vector_v2':
        from rag_improved.assistant import ImprovedVectorAssistant
        VectorAssistant = ImprovedVectorAssistant
    from bmw_qa.ollama_client import OllamaClient

    class Client(OllamaClient):
        def request(self, route, payload=None):
            entry = {'route': route, 'payload': payload}
            self.calls.append(entry)
            try:
                response = super().request(route, payload)
                entry['response'] = response
                return response
            except Exception as exc:
                entry['error'] = str(exc)
                raise

    class Assistant(VectorAssistant):
        def __init__(self, config):
            super().__init__(config)
            self.client = Client(config)
            self.reset_trace()

        def reset_trace(self):
            self.client.calls = []
            self.last_hits = []
            self.context_chunk_ids = []

        def retrieve(self, question, series=None):
            self.last_hits = super().retrieve(question, series)
            return self.last_hits

        def trace(self):
            # Reconstruct the same deterministic selection even if generation failed.
            messages = next((entry['payload']['messages'] for entry in self.client.calls
                             if entry['route'] == '/api/chat' and entry.get('payload')), [])
            context_ids = []
            if system == 'rag_vector_v2':
                context_ids = self.context_chunk_ids
            elif self.last_hits and messages:
                question = json.loads(messages[-1]['content'])['question']
                _, selected = make_messages(question, self.last_hits, self.config)
                context_ids = [hit['chunk']['chunk_id'] for hit in selected]
            return {'calls': self.client.calls, 'retrieval': self.last_hits,
                    'context_chunk_ids': context_ids}

    return Assistant(config)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--benchmark', choices=BENCHMARKS, default='v2')
    parser.add_argument('--split', choices=['dev', 'test'], default='dev')
    parser.add_argument('--system', choices=['rag_vector_v1', 'rag_vector_v2'], default='rag_vector_v1')
    parser.add_argument('--config', default='configs/rag_vector.json')
    parser.add_argument('--output', default=None)
    parser.add_argument('--limit', type=int, default=None, help='Dev diagnostic subset only')
    parser.add_argument('--ids-file', default=None, help='Dev-only explicit IDs, one per line')
    parser.add_argument('--systems-lock', default=None, help='Required before test generation')
    parser.add_argument('--dry-run', action='store_true', help='Offline plan; no output files or model calls')
    parser.add_argument('--retry-errors', action='store_true')
    args = parser.parse_args()
    if args.limit is not None and (args.split != 'dev' or args.limit < 1):
        parser.error('--limit must be positive and may only be used with dev')
    if args.ids_file and args.split != 'dev':
        parser.error('--ids-file is dev only')
    from bmw_qa.config import Config
    config_path = ROOT / args.config
    if not config_path.is_file():
        parser.error('Config file does not exist')
    config = Config.load(config_path)
    directory = benchmark_directory(ROOT, args.benchmark)
    rows, _ = load_rows(ROOT, args.split, args.benchmark)
    if args.ids_file:
        ids = Path(args.ids_file).read_text().splitlines()
        mapping = {r['id']: r for r in rows}
        if not ids or len(ids) != len(set(ids)) or any(key not in mapping for key in ids):
            parser.error('IDs must be unique members of the selected dev set')
        rows = [mapping[key] for key in ids]
    if args.limit:
        rows = rows[:args.limit]
    plan = {'system_id': args.system, 'split': args.split, 'benchmark': args.benchmark,
            'benchmark_manifest_sha256': sha(directory / 'manifest.json'),
            'protocol_sha256': sha(directory / 'protocol.json'),
            'config': asdict(config), 'config_sha256': sha(config_path),
            'implementation_sha256': implementation_hashes(),
            'selected_ids': [r['id'] for r in rows],
            'answer_protocol': 'independent question only; references and expected behavior hidden'}
    if args.dry_run:
        print(json.dumps(dict(plan, models='not_queried', generation_started=False), ensure_ascii=False, indent=2))
        return
    if args.split == 'test' and not args.systems_lock:
        parser.error('Freeze final systems first and supply --systems-lock; test is not a tuning set.')
    assistant = make_assistant(config, args.system)
    plan['models'] = {
        'answer': assistant.client.require_model(config.answer_model)['digest'],
        'embedding': assistant.client.require_model(config.embedding_model)['digest']}
    plan['index'] = assistant.index.manifest
    plan['ollama_version'] = assistant.client.request('/api/version')
    if plan['models']['embedding'] != plan['index']['embedding_digest']:
        raise ValueError('Embedding model differs from frozen index')
    if args.split == 'test':
        require_test_lock(args.systems_lock, plan)
        plan['systems_lock_sha256'] = sha(Path(args.systems_lock))
    output = config.path(args.output or ('results/evaluation/' + args.benchmark + '/' + args.system + '/' + args.split))
    output.relative_to(ROOT / 'results')
    records = execute(rows, assistant, output, plan, retry_errors=args.retry_errors,
                      progress=lambda key, status: print(key, status, flush=True))
    if len(records) != len(rows) or any(r['status'] != 'ok' for r in records):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
