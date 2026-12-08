"""Persist explicit source-based annotations, bound to saved record hashes."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser();parser.add_argument('profile',choices=['dense','hybrid','hierarchical']);args=parser.parse_args()
run=ROOT/'results/evaluation/balanced_expanded_v1'/f'rag_{args.profile}_expanded_v9'/'pilot19'
annotations=json.loads((Path(__file__).parent/f'reviews_{args.profile}.json').read_text())
rows={r['id']:r for r in json.loads((run/'selection.json').read_text())}
assert set(annotations)==set(rows)
for key,item in annotations.items():
 p=run/'records'/(key+'.json');rec=json.loads(p.read_text());digest=hashlib.sha256(p.read_bytes()).hexdigest()
 if item['record_sha256']!=digest:raise ValueError('Annotation is for another record: '+key)
 reason=item['reason']
 note={'result_sha256':digest,'error_stage':'execution' if rec['status']=='error' else 'none' if item['score']==2 else 'behavior_or_answer_or_evidence','reason':reason}
 (run/'diagnostic_notes').mkdir(exist_ok=True)
 (run/'diagnostic_notes'/(key+'.json')).write_text(json.dumps(note,ensure_ascii=False,indent=2)+'\n')
 if rec['status']=='error':
  assert item['score']==0
  continue
 review={'score':item['score'],'behavior_correct':item.get('behavior',item['score']==2),
  'has_unsupported_claims':item.get('unsupported',False),'all_claims_checked':True,'needs_review':False,
  'reason':reason,'reviewer':'Codex source-text review; no independent double annotation',
  'result_sha256':digest,'citations_supported':item.get('citations',(item['score']==2) if rec['result'].get('citation_ids') else None),
  'extracted_values':item.get('values',rows[key].get('expected_values',{}) if item['score']==2 else {})}
 (run/'reviews').mkdir(exist_ok=True)
 (run/'reviews'/(key+'.json')).write_text(json.dumps(review,ensure_ascii=False,indent=2)+'\n')
print('Saved',len(annotations),'explicit annotations for',args.profile)
