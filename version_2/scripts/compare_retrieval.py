"""Compare three RAG retrievers on dev only; no generation or network calls."""
import argparse
import hashlib
import json
import statistics
import sys
import time
from pathlib import Path

VERSION = Path(__file__).resolve().parents[1]
ROOT = VERSION.parent
sys.path[:0] = [str(VERSION), str(ROOT)]
from evaluation.runner import load_rows
from evaluation.metrics import retrieval_metrics
from gigachat_qa.rag import PROFILES, config, retrieve, select_source_editions, write_json
from gigachat_qa.local_embeddings import LocalEmbedder
from gigachat_qa.runtime import exclusive_run


class CachedEmbedder:
    def __init__(self, encoder):
        self.encoder = encoder
        self.cache = {}

    def embeddings(self, model, texts):
        key = (model, tuple(texts))
        if key not in self.cache:
            self.cache[key] = self.encoder.embeddings(model, texts)
        return self.cache[key]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Use a new output file; previous results are preserved.')
    rows, _ = load_rows(ROOT, 'dev', 'balanced_expanded_v1')
    configs = {p: config(p) for p in PROFILES}
    common = [{k:v for k,v in c.items() if k not in
               {'system_id','retrieval_method','parent_seed_count','parent_section_pages'}} for c in configs.values()]
    if any(c != common[0] for c in common):
        raise ValueError('Profiles differ beyond retrieval settings.')
    records = {p: [] for p in PROFILES}
    started = time.monotonic()
    with exclusive_run():
        encoder = CachedEmbedder(LocalEmbedder(configs['dense']))
        for row in rows:
            for profile,cfg in configs.items():
                hits,index,steps = retrieve(encoder,row['question'],cfg)
                selected,scope = select_source_editions(row['question'],hits,cfg)
                context=[];used=0
                for hit in selected:
                    size=len(json.dumps(hit,ensure_ascii=False).encode())
                    if used+size <= cfg['context_max_bytes']:
                        context.append(hit);used+=size
                metrics = retrieval_metrics([{'chunk':h} for h in hits],
                            [h['page_id']+':c0' for h in context],row['gold_page_ids']) if row['gold_page_ids'] else None
                records[profile].append({'id':row['id'],'dataset':row['dataset'],
                    'ranked_page_ids':[h['page_id'] for h in hits], 'context_page_ids':[h['page_id'] for h in context],
                    'context_bytes':used,'steps':steps,'scope':scope,'metrics':metrics})
            print(row['id'],flush=True)
    summary={}
    for p,items in records.items():
        summary[p]={}
        for dataset in sorted({i['dataset'] for i in items}):
            scored=[i['metrics'] for i in items if i['dataset']==dataset and i['metrics'] is not None]
            summary[p][dataset]={'gold_questions':len(scored), **{k:statistics.mean(m[k] for m in scored)
                for k in scored[0]} } if scored else {'gold_questions':0}
    sources=list((VERSION/'gigachat_qa').glob('*.py'))+[Path(__file__).resolve()]
    write_json(args.output,{'split':'dev','benchmark':'balanced_expanded_v1','generation_calls':0,
        'unique_embedding_requests':len(encoder.cache),'wall_seconds':time.monotonic()-started,
        'configs':configs,'index':index,'implementation_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
        'summary':summary,'records':records,
        'limitations':['Known gold pages are incomplete; this is not full corpus recall.',
                       'Retrieval metrics do not measure semantic answer quality.',
                       'Cached identical query embeddings shared across profiles; latency is not compared.']})


if __name__ == '__main__':
    main()
