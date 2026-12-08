"""Show only completed, not-yet-reviewed dev outputs for source-based annotation."""
import argparse,json
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('--limit',type=int,default=10);args=parser.parse_args()
root=Path(__file__).resolve().parents[2]
run=root/'results/evaluation/balanced_expanded_v1/rag_gigachat_local_e5_v8_expanded/dev131'
rows=json.loads((run/'selection.json').read_text());count=0
print('Completed',len(list((run/'records').glob('*.json'))),'/',len(rows))
for row in rows:
 p=run/'records'/(row['id']+'.json')
 if not p.exists() or (run/'diagnostic_notes'/(row['id']+'.json')).exists():continue
 r=json.loads(p.read_text());a=r.get('result',{})
 print('\n',row['id'],row['question'],'\nEXPECTED',row['reference_answer'],row.get('expected_values',{}),'\nACTUAL',r['status'],a.get('action'),a.get('answer',r.get('error')))
 print('EVIDENCE',json.dumps(a.get('evidence'),ensure_ascii=False))
 count+=1
 if count>=args.limit:break
