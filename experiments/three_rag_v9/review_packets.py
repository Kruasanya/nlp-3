"""Print saved pilot answers and verbatim evidence for manual semantic review."""
import argparse,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser();parser.add_argument('profile',choices=['dense','hybrid','hierarchical']);parser.add_argument('--offset',type=int,default=0);parser.add_argument('--limit',type=int,default=10);args=parser.parse_args()
run=ROOT/'results/evaluation/balanced_expanded_v1'/f'rag_{args.profile}_expanded_v9'/'pilot19'
rows=json.loads((run/'selection.json').read_text())
for row in rows[args.offset:args.offset+args.limit]:
 p=run/'records'/(row['id']+'.json')
 if not p.exists():continue
 rec=json.loads(p.read_text());a=rec.get('result',{})
 print('\n'+row['id'],row['question'],'\nEXPECTED',row['reference_answer'],row.get('expected_values',{}),'\nACTUAL',rec['status'],a.get('action'),a.get('answer',rec.get('error')))
 print('EVIDENCE',json.dumps(a.get('evidence'),ensure_ascii=False))
