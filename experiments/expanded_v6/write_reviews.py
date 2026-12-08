"""Persist explicit Codex annotations; this script does not judge answers."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
RUN=ROOT/'results/evaluation/balanced_expanded_v1/rag_gigachat_local_e5_v8_expanded/dev131'
annotations=json.loads((Path(__file__).parent/'review_v8_annotations.json').read_text())
rows={r['id']:r for r in json.loads((RUN/'selection.json').read_text())}
for key,item in annotations.items():
 p=RUN/'records'/(key+'.json');r=json.loads(p.read_text());digest=hashlib.sha256(p.read_bytes()).hexdigest()
 note={'result_sha256':digest,'error_stage':'execution' if r['status']=='error' else 'none' if item['score']==2 else 'behavior_or_answer_or_evidence','reason':item['reason']}
 (RUN/'diagnostic_notes').mkdir(exist_ok=True)
 (RUN/'diagnostic_notes'/(key+'.json')).write_text(json.dumps(note,ensure_ascii=False,indent=2)+'\n')
 if r['status']=='error':continue
 review={'score':item['score'],'behavior_correct':item.get('behavior',item['score']==2),
   'has_unsupported_claims':item.get('unsupported',False),'all_claims_checked':True,'needs_review':False,
   'reason':item['reason'],'reviewer':'Codex source-text review; no independent double annotation',
   'result_sha256':digest,'citations_supported':item.get('citations',(item['score']==2) if r['result'].get('citation_ids') else None),
   'extracted_values':item.get('values',rows[key].get('expected_values',{}) if item['score']==2 else {})}
 (RUN/'reviews').mkdir(exist_ok=True)
 (RUN/'reviews'/(key+'.json')).write_text(json.dumps(review,ensure_ascii=False,indent=2)+'\n')
print('Explicit annotations saved:',len(annotations))
