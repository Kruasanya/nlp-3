#!/usr/bin/env python3
"""Build technical comparison and a manual review queue from saved dev answers; no API."""
import argparse
import csv
import io
import json
import statistics
import sys
from datetime import datetime
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from evaluation.runner import load_rows,save,sha
from evaluation.metrics import retrieval_metrics

SOURCES={**{p:('results/three_rag_auto/dev131_v9/'+p,False) for p in ('dense','hybrid','hierarchical')},
         **{p:('results/baselines/dev131_v2/'+p,True) for p in ('lite','pro')}}


def collect(rows):
    summary={};queue=[]
    for system,(relative,closed_book) in SOURCES.items():
        run=ROOT/relative;records=[];usage=Counter();errors=Counter();retrieval=[]
        manifest=run/'manifest.json'
        manifest_hash=sha(manifest) if manifest.exists() else None
        for row in rows:
            path=run/'records'/(row['id']+'.json')
            if not path.exists():continue
            rec=json.loads(path.read_text())
            if rec['id']!=row['id'] or rec['question']!=row['question'] or rec['run_manifest_sha256']!=manifest_hash:
                raise ValueError('Saved record differs from question/run: '+str(path))
            records.append(rec)
            if rec['status']=='error':errors[rec.get('error_type','unknown')+': '+rec.get('error','')]+=1
            for call in rec.get('trace',{}).get('generation_calls',[]):
                usage['api_attempts']+=1
                for key,value in call.get('response',{}).get('usage',{}).items():
                    if isinstance(value,(int,float)):usage[key]+=value
            if not closed_book and row['dataset']=='retrieval' and row['gold_page_ids']:
                trace=rec.get('trace',{})
                retrieval.append(retrieval_metrics(trace.get('retrieval',[]),trace.get('context_chunk_ids',[]),row['gold_page_ids']))
            if rec['status']!='ok':continue
            answer=rec['result']
            queue.append({'system':system,'id':row['id'],'dataset':row['dataset'],'record_sha256':sha(path),
                'question':row['question'],'expected_behavior':row['expected_behavior'],'reference_answer':row['reference_answer'],
                'action':answer['action'],'answer':answer['answer'],
                'selected_evidence':json.dumps(answer.get('evidence',[]),ensure_ascii=False),
                'gold_pages':'; '.join(row['gold_page_ids']),'source_record':str(path.resolve()),
                'citation_applicable':not closed_book,'content_score':'','evidence_score':'N/A' if closed_book else '',
                'reviewer':'','review_reason':''})
        count=len(records);successful=sum(r['status']=='ok' for r in records)
        summary[system]={'expected':len(rows),'executed':count,'accepted':successful,'generation_errors':count-successful,
            'error_types':dict(errors),'generation_complete':count==len(rows),'quality_status':'pending_reliable_review',
            'mean_content_score':None,'citation_score':None,'closed_book':closed_book,
            'mean_seconds_generation':statistics.mean(r['elapsed_seconds'] for r in records) if records else None,
            'usage_current_generation_records_only':dict(usage),
            'known_retrieval_questions':len(retrieval),
            'retrieval_25':{k:statistics.mean(m[k] for m in retrieval) for k in retrieval[0]} if retrieval else None,
            'datasets':{d:{'executed':sum(r['dataset']==d for r in records),
                'accepted':sum(r['dataset']==d and r['status']=='ok' for r in records),
                'generation_errors':sum(r['dataset']==d and r['status']=='error' for r in records),
                'mean_content_score':None} for d in sorted({r['dataset'] for r in rows})}}
    return summary,queue


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=ROOT/'results/comparison_dev_v1')
    p.add_argument('--dry-run',action='store_true');args=p.parse_args()
    rows,_=load_rows(ROOT,'dev','balanced_expanded_v1');systems,queue=collect(rows)
    output=args.output.resolve();output.relative_to(ROOT/'results')
    if args.dry_run:
        print('Technical report/review queue: no API, no writes. Saved answers: '+str(sum(s['executed'] for s in systems.values())))
        return 0
    output.mkdir(parents=True,exist_ok=True)
    save(output/'summary.json',{'quality_status':'not_validated','systems':systems,
        'limitations':['Generation success is not answer correctness. All semantic quality scores are withheld.',
                      'Search metrics apply only to RAG; known gold pages are incomplete.',
                      'Usage excludes archived attempts and judging. Review template fields are intentionally blank.']})
    stream=io.StringIO();w=csv.DictWriter(stream,fieldnames=list(queue[0]) if queue else ['system','id'])
    w.writeheader();w.writerows(queue)
    # Never overwrite a human-filled review file; the template is regenerated separately.
    template=output/'review_queue_template.csv'
    if template.exists():
        existing=list(csv.DictReader(io.StringIO(template.read_text(encoding='utf-8-sig'))))
        if any(r.get('content_score') or r.get('evidence_score') not in ('','N/A',None) or r.get('reviewer') or r.get('review_reason') for r in existing):
            template=output/('review_queue_template_'+datetime.now().strftime('%Y%m%dT%H%M%S%f')+'.csv')
    template.write_text('\ufeff'+stream.getvalue(),encoding='utf-8')
    lines=['# Dev: три RAG и два LLM-бейзлайна','',
        '**Это технический отчёт, не рейтинг качества. Автоматический судья не прошёл контроль.**','',
        '| Система | Выполнено | Принятые ответы | Ошибки генерации | Среднее, с | Токены генерации |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name,s in systems.items():
        seconds='—' if s['mean_seconds_generation'] is None else f"{s['mean_seconds_generation']:.2f}"
        lines.append(f"| {name} | {s['executed']}/{s['expected']} | {s['accepted']} | {s['generation_errors']} | {seconds} | {s['usage_current_generation_records_only'].get('total_tokens',0)} |")
    lines+=['','Баллы содержания/цитат не вычислены. Принятый JSON-ответ не обязательно правильный. Ошибки генерации остаются в сохранённых records.',
        '', '## Поиск: 25 RET dev','', '| RAG | Hit@5 | Context Hit |','| --- | ---: | ---: |']
    for name,s in systems.items():
        if s['closed_book']:continue
        m=s['retrieval_25']
        if m:lines.append(f"| {name} | {m['hit@5']:.3f} | {m['context_hit']:.3f} |")
    lines+=['','У Lite/Pro поиска и цитирования корпуса нет: эти метрики неприменимы, а не равны нулю.',
        '', '## Проверка содержания','',
        'Шаблон review_queue_template.csv содержит вопрос, эталон, реальный ответ, выбранные цитаты, SHA256 и путь к полной исходной записи. Скопируйте его в отдельный файл перед ручным заполнением content_score (0/1/2), evidence_score (0/1/2; N/A для бейзлайнов), reviewer и review_reason.',
        'Полные исходные страницы находятся в records/result.sources и trace.retrieval. Отсутствие нужной страницы в найденном контексте не означает отсутствие ответа в корпусе. Совпадение числа другой модели не подтверждает ответ.',
        'Подробные технические показатели по пяти задачам — summary.json. Сохранённые оценки не прошедшего контроль судьи не подставляются в качество.']
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print('Technical report: '+str(output/'REPORT.md'))
    return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,OSError) as exc:print(str(exc),file=sys.stderr);raise SystemExit(2)
