#!/usr/bin/env python3
"""Sequential dev evaluation of two closed-book GigaChat baselines, without retrieval."""
import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
VERSION=ROOT/'version_2'
sys.path[:0]=[str(ROOT),str(VERSION)]
from evaluation.runner import execute,load_rows,save,sha
from gigachat_qa.client import ApiError,Client
from gigachat_qa.runtime import exclusive_run

MODELS={'lite':'GigaChat-2','pro':'GigaChat-2-Pro'}
SYSTEM='''Ты отвечаешь по-русски на вопросы о BMW без доступа к документам, поиску или инструментам.
Используй только собственные знания; не выдумывай факты, источники, цитаты или страницы.
Учитывай модель, кузов, год, рынок, единицы и условия значений. Если вопрос достаточно конкретен и ответ известен, ответь прямо.
Если неоднозначность мешает выбрать единственный ответ, попроси минимально необходимое уточнение.
Если данных/знаний недостаточно, честно откажись. Не выдумывай индивидуальные данные автомобиля и точные будущие результаты.
При ложной предпосылке исправь её. В сравнении проверь обе стороны и сформулируй разницу/направление, при отборе объясни исключения и строгие границы.
У тебя нет доступа к упомянутой в вопросе нашей базе/пресс-киту; не утверждай, что ты прочитал их или проверил отсутствие информации в них.
Ответь ТОЛЬКО JSON-объектом без Markdown, с ровно двумя полями: action и answer.
action=answer|clarify|abstain|correct_premise. answer — непустой текст ответа.
Не возвращай пустое сообщение. Если знаний недостаточно, верни {"action":"abstain","answer":"У меня недостаточно данных для достоверного ответа."}.'''
SCHEMA={'type':'json_schema','strict':True,'schema':{'type':'object','additionalProperties':False,
    'properties':{'action':{'type':'string','enum':['answer','clarify','abstain','correct_premise']},'answer':{'type':'string'}},
    'required':['action','answer']}}


class EmptyAnswerError(ValueError):
    pass


def repeated_failure(record, api_count, empty_count):
    """Stop a systemic failure, rather than spending the full benchmark on empty results."""
    kind=record.get('error_type')
    api_count=api_count+1 if kind=='ApiError' else 0
    empty_count=empty_count+1 if kind=='EmptyAnswerError' else 0
    error=record.get('error','')
    stop=(api_count>=3 or empty_count>=3 or
          (kind=='ApiError' and (any('HTTP '+n in error for n in ('401','402','403','429')) or 'version changed' in error)))
    return api_count,empty_count,stop


class Baseline:
    def __init__(self,client,model,run):
        self.client,self.model,self.run=client,model,run
        self.reset_trace()
    def reset_trace(self):self.calls=[]
    def trace(self):return {'generation_calls':self.calls,'retrieval':[],'context_chunk_ids':[]}
    def ask(self,question):
        # Only the independent question is passed here. No corpus, rubric, gold or history.
        messages=[{'role':'system','content':SYSTEM},{'role':'user','content':question}]
        usage=Counter()
        for attempt in range(2):
            # Use ordinary chat for both models. Validate textual JSON locally, without API schema mode.
            call={'model':self.model,'messages':messages,'max_tokens':1024};self.calls.append(call)
            raw=self.client.chat(self.model,messages,max_tokens=1024);call['response']=raw
            version=raw.get('model')
            if not isinstance(version,str) or not version:
                raise ValueError('Provider returned no model version.')
            pin=self.run/'provider_version.json'
            if pin.exists() and json.loads(pin.read_text())['response_model']!=version:
                raise ApiError('Provider model version changed; start a new output directory.')
            if not pin.exists():save(pin,{'model_requested':self.model,'response_model':version})
            for k,v in raw.get('usage',{}).items():
                if isinstance(v,(int,float)):usage[k]+=v
            try:
                choices=raw.get('choices',[])
                if not choices or choices[0].get('finish_reason')!='stop':raise ValueError('Generation did not finish normally.')
                content=choices[0].get('message',{}).get('content','')
                if not isinstance(content,str) or not content.strip():raise EmptyAnswerError('Model returned empty content.')
                obj=json.loads(content)
                if not isinstance(obj,dict) or set(obj)!={'action','answer'} or obj['action'] not in SCHEMA['schema']['properties']['action']['enum']:
                    raise ValueError('Invalid action or fields.')
                if not isinstance(obj['answer'],str) or not obj['answer'].strip():raise ValueError('Answer must not be empty.')
                return {**obj,'question':question,'response_model':version,'generation_model':self.model,
                        'generation_protocol':'closed_book_text_json_v2',
                        'system':'closed_book_'+self.model,'retrieval_available':False,'citation_ids':[],
                        'evidence':[],'context_page_ids':[],'sources':[],'usage':dict(usage),'total_api_calls':len(self.calls)}
            except (ValueError,TypeError) as exc:
                if attempt==1:raise
                messages=messages+[{'role':'assistant','content':(raw.get('choices') or [{}])[0].get('message',{}).get('content','')},
                    {'role':'user','content':'Верни непустой JSON с action и answer. Исправь нарушение: '+str(exc)+
                     ' Если фактов не знаешь, укажи action=abstain и объясни это в answer. Не добавляй неподтверждённые факты.'}]


def report(output,rows,models):
    summaries={};lines=['# Два LLM-бейзлайна без корпуса','',
        'Здесь только выполнение и расход. Содержательная оценка остаётся отдельной задачей: автоматический судья не прошёл контроль. Поиск и цитирование корпуса неприменимы.','',
        '| Модель | Выполнено | Принятые ответы | Ошибки | Среднее, с | Токены total |','| --- | ---: | ---: | ---: | ---: | ---: |']
    for key in models:
        records=[json.loads((output/key/'records'/(r['id']+'.json')).read_text()) for r in rows if (output/key/'records'/(r['id']+'.json')).exists()]
        usage=Counter();calls=0
        for rec in records:
            for c in rec['trace']['generation_calls']:
                calls+=1
                for k,v in c.get('response',{}).get('usage',{}).items():
                    if isinstance(v,(int,float)):usage[k]+=v
        summary={'expected':len(rows),'executed':len(records),'successful':sum(r['status']=='ok' for r in records),
            'errors':sum(r['status']=='error' for r in records),'api_calls':calls,'usage_current_records_only':dict(usage),
            'mean_seconds':sum(r['elapsed_seconds'] for r in records)/len(records) if records else None,
            'retrieval_metrics':None,'citation_metrics':None,'semantic_quality':None}
        summaries[key]=summary
        lines.append(f"| {key} | {summary['executed']} | {summary['successful']} | {summary['errors']} | {summary['mean_seconds'] or 0:.2f} | {usage['total_tokens']} |")
    save(output/'summary.json',summaries)
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--models',nargs='+',choices=list(MODELS),default=list(MODELS))
    p.add_argument('--output',type=Path,default=ROOT/'results/baselines/dev131_v2')
    p.add_argument('--ids-file',type=Path);p.add_argument('--limit',type=int)
    p.add_argument('--retry-errors',action='store_true');p.add_argument('--dry-run',action='store_true')
    args=p.parse_args()
    if len(set(args.models))!=len(args.models) or (args.limit is not None and args.limit<1):p.error('Invalid models or limit.')
    rows,_=load_rows(ROOT,'dev','balanced_expanded_v1')
    if args.ids_file:
        byid={r['id']:r for r in rows};ids=args.ids_file.read_text().splitlines()
        if not ids or len(ids)!=len(set(ids)) or any(i not in byid for i in ids):p.error('IDs must be unique dev questions.')
        rows=[byid[i] for i in ids]
    if args.limit:rows=rows[:args.limit]
    output=args.output.resolve();output.relative_to(ROOT/'results')
    files=[Path(__file__).resolve(),VERSION/'gigachat_qa/client.py',VERSION/'gigachat_qa/runtime.py',ROOT/'evaluation/runner.py',ROOT/'evaluation/frozen_inputs.py']
    frozen={'split':'dev','benchmark':'balanced_expanded_v1','benchmark_manifest_sha256':sha(ROOT/'benchmark/balanced_expanded_v1/manifest.json'),
        'protocol_sha256':sha(ROOT/'benchmark/balanced_expanded_v1/protocol.json'),
        'selected_ids':[r['id'] for r in rows],'models':{k:MODELS[k] for k in args.models},'system_prompt':SYSTEM,
        'schema':SCHEMA,'api_response_format':None,'protocol':'closed_book_text_json_v2',
        'temperature':0,'max_tokens':1024,'max_attempts':2,'stop_after_consecutive_empty_records':3,
        'implementation_sha256':{str(f.relative_to(ROOT)):sha(f) for f in files}}
    if (output/'run.json').exists():
        if json.loads((output/'run.json').read_text())!=frozen:raise ValueError('Inputs changed; use a new --output.')
    elif output.exists() and any(output.iterdir()):raise ValueError('Output is nonempty without run.json.')
    print(f'{len(rows)} dev × {len(args.models)} closed-book models. No corpus, embeddings or retrieval.',flush=True)
    print('Protocol v2: ordinary chat, local JSON validation; stop after 3 consecutive empty-answer records.',flush=True)
    if args.dry_run:return 0
    stopped=False
    with exclusive_run():
        client=Client();advertised={m['id'] for m in client.models()}
        if any(MODELS[k] not in advertised for k in args.models):raise ValueError('Selected model unavailable in account.')
        save(output/'run.json',frozen);save(output/'selection.json',rows)
        try:
            for key in args.models:
                run=output/key;plan={**frozen,'models_requested':frozen['models'],'system_id':'closed_book_'+key}
                # No expected weights digest: first returned provider version is separately pinned.
                plan.pop('models');save(run/'selection.json',rows)
                consecutive=0;empty_count=0;done=0
                def progress(identity,status):
                    nonlocal consecutive,empty_count,done
                    done+=1;print(f'[{key}] {done}/{len(rows)} {identity}: {status}',flush=True)
                    if status=='error':
                        rec=json.loads((run/'records'/(identity+'.json')).read_text())
                        print('  '+rec.get('error_type','Error')+': '+rec.get('error',''),flush=True)
                        consecutive,empty_count,stop=repeated_failure(rec,consecutive,empty_count)
                        if stop:raise ApiError('Repeated/model-wide failure: '+rec['error'])
                    elif status=='ok':consecutive=empty_count=0
                execute(rows,Baseline(client,MODELS[key],run),run,plan,retry_errors=args.retry_errors,progress=progress,stop_on_error=False)
                report(output,rows,args.models)
        except (ApiError,KeyboardInterrupt) as exc:
            stopped=True;print('Stopped; saved records preserved: '+str(exc),file=sys.stderr)
        finally:report(output,rows,args.models)
    if stopped:return 2
    return int(any(s['errors'] for s in json.loads((output/'summary.json').read_text()).values()))


if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,OSError,ApiError) as exc:
        print(str(exc),file=sys.stderr);raise SystemExit(2)
