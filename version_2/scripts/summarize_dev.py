"""Aggregate hash-bound source reviews; no model or network calls."""
import argparse
import copy
import json
import statistics
import sys
from pathlib import Path

VERSION=Path(__file__).resolve().parents[1]
ROOT=VERSION.parent
sys.path.insert(0,str(ROOT))
from evaluation.runner import save,sha
from evaluation.metrics import summarize,valid_review


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,default=ROOT/'results/evaluation/balanced_v1/rag_gigachat_local_e5_v5/dev_pilot10_v5')
    args=parser.parse_args();root=args.run.resolve();root.relative_to(ROOT/'results')
    plan=json.loads((root/'manifest.json').read_text());rows=json.loads((root/'selection.json').read_text())
    if [r['id'] for r in rows]!=plan['selected_ids']:
        raise ValueError('Selection differs from run plan.')
    replay_path=root/'retrieval_diagnostics.json'
    diagnostics=json.loads(replay_path.read_text()) if replay_path.exists() else None
    records=[];reviews={};total_usage={};table=[]
    for row in rows:
        key=row['id'];p=root/'records'/(key+'.json');rec=json.loads(p.read_text())
        if rec['run_manifest_sha256']!=sha(root/'manifest.json') or rec['question']!=row['question']:
            raise ValueError('Record differs from plan/question.')
        if diagnostics is not None:
            diag=diagnostics[key]
            if diag['record_sha256']!=sha(p): raise ValueError('Retrieval replay is for another record.')
        else:
            trace=rec.get('trace',{})
            diag={'ranked_page_ids':list(dict.fromkeys(h['chunk']['page_id'] for h in trace.get('retrieval',[]))),
                  'context_page_ids':[i.rsplit(':c',1)[0] for i in trace.get('context_chunk_ids',[])]}
        # Projection only for scoring: original records remain byte-for-byte unchanged.
        projected=copy.deepcopy(rec)
        projected.setdefault('trace',{})['retrieval']=[{'chunk':{'page_id':i}} for i in diag['ranked_page_ids']]
        projected['trace']['context_chunk_ids']=[i+':c0' for i in diag['context_page_ids']]
        records.append(projected)
        if rec['status']=='ok':
            v=json.loads((root/'reviews'/(key+'.json')).read_text())
            if v['result_sha256']!=sha(p) or not valid_review(v): raise ValueError('Missing/stale/incomplete review.')
            reviews[key]=v
        for call in rec['trace']['generation_calls']:
            for k,v in call.get('response',{}).get('usage',{}).items():
                if isinstance(v,(int,float)): total_usage[k]=total_usage.get(k,0)+v
        note=json.loads((root/'diagnostic_notes'/(key+'.json')).read_text())
        if note['result_sha256']!=sha(p): raise ValueError('Stale diagnostic note.')
        table.append({'id':key,'status':rec['status'],'score':reviews[key]['score'] if key in reviews else 0,
                      'error_stage':note['error_stage'],'reason':note['reason']})
    times=[r['elapsed_seconds'] for r in records];success_times=[r['elapsed_seconds'] for r in records if r['status']=='ok']
    report={'system_id':plan['system_id'],'purpose':'diagnostic_dev_only','count':len(rows),
            'run_manifest_sha256':sha(root/'manifest.json'),'fully_correct':sum(t['score']==2 for t in table),
            'partially_correct':sum(t['score']==1 for t in table),'failed':sum(t['score']==0 for t in table),
            'execution_errors':sum(r['status']=='error' for r in records),'mean_score':statistics.mean(t['score'] for t in table),
            'mean_seconds_all_calls':statistics.mean(times),'median_seconds_all_calls':statistics.median(times),
            'mean_seconds_successful_calls':statistics.mean(success_times) if success_times else None,
            'usage':total_usage,'runtime':json.loads((root/'runtime.json').read_text()),
            'runtime_last_invocation':json.loads((root/'runtime_last_invocation.json').read_text()) if (root/'runtime_last_invocation.json').exists() else None,
            'datasets':summarize(rows,records,reviews),'items':table,
            'scorer_sha256':{str(p.relative_to(ROOT)):sha(p) for p in (Path(__file__).resolve(),ROOT/'evaluation/metrics.py')},
            'limitations':[f'{len(rows)} selected dev questions, no independent test or full benchmark.',
                'Source-text review by Codex, no independent double annotation or separate LLM judge.',
                'Errors count as zero in end-to-end quality; raw correct numbers are not silently accepted.',
                'Retrieval from saved trace; older runs may use a separately hash-bound local replay. Original records not changed.',
                'Development probes and other configurations are excluded from this run; see experiment report.',
                'Do not interpret short latency of schema failures as faster successful problem solving.']}
    save(root/'summary.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('datasets','items','scorer_sha256')},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
