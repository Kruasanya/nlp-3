"""Sequential, resumable dev evaluation using the shared frozen benchmark protocol."""
import argparse
import json
import resource
import sys
import time
from pathlib import Path

VERSION = Path(__file__).resolve().parents[1]
ROOT = VERSION.parent
sys.path[:0] = [str(VERSION), str(ROOT)]
from evaluation.runner import execute, load_rows, save, sha
from gigachat_qa.client import Client
from gigachat_qa.local_embeddings import LocalEmbedder
from gigachat_qa.rag import ask, config, load_index
from gigachat_qa.runtime import exclusive_run


class TracedClient(Client):
    def record_retrieval(self, hits, context):
        self.hits = hits
        self.context = context

    def chat(self, model, messages, max_tokens=64, response_format=None):
        call = {'model': model, 'messages': messages, 'max_tokens': max_tokens, 'response_format':response_format}
        self.calls.append(call)
        result = super().chat(model, messages, max_tokens, response_format=response_format)
        call['response'] = result  # Public source text/answer only, no auth headers.
        return result


class Assistant:
    def __init__(self, cfg, rows):
        self.cfg = cfg
        self.chunks = {r['chunk_id']: r for r in rows}
        self.client = TracedClient()
        self.embedder = LocalEmbedder(cfg)
        self.reset_trace()

    def reset_trace(self):
        self.client.calls = []
        self.result = {}
        self.client.hits = []
        self.client.context = []

    def ask(self, question):
        result = ask(self.client, self.embedder, question, self.cfg)
        result['answer_model_digest'] = result['response_model']
        result['embedding_model_digest'] = self.cfg['embedding_files_sha256']['model.onnx']
        result['retrieval'] = [{'chunk': self.chunks[h['chunk_id']], 'score': h['score']} for h in result['retrieved']]
        context = set(result['context_page_ids'])
        result['context_chunk_ids'] = [h['chunk_id'] for h in result['retrieved'] if h['page_id'] in context]
        result['citations'] = [{k: s[k] for k in ('page_id', 'pdf_path', 'pdf_page', 'source_url')} for s in result['sources']]
        self.result = result
        return result

    def trace(self):
        return {'generation_calls': self.client.calls, 'retrieval': [{'chunk':h,'score':h['score']} for h in self.client.hits],
                'context_chunk_ids': [h['chunk_id'] for h in self.client.context]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ids-file', type=Path, default=ROOT/'experiments/vector_v2_dev/ids.txt')
    parser.add_argument('--output', type=Path, default=None)
    parser.add_argument('--benchmark', choices=['balanced_v1','balanced_expanded_v1'], default='balanced_expanded_v1')
    parser.add_argument('--config', type=Path, default=VERSION/'configs/project.json')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--retry-errors', action='store_true')
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text())
    rows, _ = load_rows(ROOT, 'dev', args.benchmark)
    by_id = {r['id']: r for r in rows}
    ids = args.ids_file.read_text().splitlines()
    if not ids or len(ids) != len(set(ids)) or any(i not in by_id for i in ids):
        raise ValueError('IDs must be unique members of balanced_v1 dev.')
    rows = [by_id[i] for i in ids]
    chunks, _, index = load_index(cfg)
    paths = sorted((VERSION/'gigachat_qa').glob('*.py')) + sorted((ROOT/'evaluation').glob('*.py')) + [Path(__file__).resolve()]
    plan = {'system_id': cfg['system_id'], 'benchmark': args.benchmark, 'split': 'dev',
            'benchmark_manifest_sha256': sha(ROOT/'benchmark'/args.benchmark/'manifest.json'),
            'protocol_sha256': sha(ROOT/'benchmark'/args.benchmark/'protocol.json'),
            'config': cfg, 'config_sha256': sha(args.config),
            'implementation_sha256': {str(p.relative_to(ROOT)): sha(p) for p in paths},
            'selected_ids': ids, 'index': index,
            'models': {'answer': cfg['generation_model_version_tested'],
                       'embedding': cfg['embedding_files_sha256']['model.onnx']},
            'model_identifier_note': 'Answer identifier is provider-reported version, not a weights digest; embedding is file SHA256.',
            'stop_on_error': False,
            'answer_protocol': 'Independent question only; reference answers and expected behavior hidden.'}
    if args.dry_run:
        print(json.dumps({'selected_ids':ids,'generation_started':False,'plan':plan},ensure_ascii=False,indent=2))
        return
    output = (args.output or ROOT/'results/evaluation'/args.benchmark/cfg['system_id']/args.ids_file.stem).resolve()
    output.relative_to(ROOT/'results')
    with exclusive_run():
        save(output/'selection.json', rows)
        started = time.monotonic()
        records = execute(rows, Assistant(cfg, chunks), output, plan, retry_errors=args.retry_errors,
                          progress=lambda key,status: print(key,status,flush=True), stop_on_error=False)
        runtime_path = output/'runtime.json'
        runtime_target = runtime_path if not runtime_path.exists() else output/'runtime_last_invocation.json'
        save(runtime_target, {'wall_seconds':time.monotonic()-started,
             'peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             'successful':sum(r['status']=='ok' for r in records),'expected':len(rows),
             'local_cpu_threads':1,'max_concurrent_requests':1})
    if len(records)!=len(rows) or any(r['status']!='ok' for r in records):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
