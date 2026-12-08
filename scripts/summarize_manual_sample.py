#!/usr/bin/env python3
"""Summarize explicit Codex source-text annotations; no automatic semantic judging or API."""
import csv
import hashlib
import io
import json
import statistics
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'experiments/manual_sample_v1'
SYSTEMS=['dense','hybrid','hierarchical','lite','pro']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    selection=json.loads((RUN/'selection.json').read_text())
    if selection['benchmark_manifest_sha256']!=sha(ROOT/'benchmark/balanced_expanded_v1/manifest.json'):
        raise ValueError('Benchmark differs from frozen sample.')
    packets=json.loads((RUN/'packets.json').read_text())
    mapping=json.loads((RUN/'mapping.json').read_text())
    annotations=json.loads((RUN/'annotations_blind.json').read_text())
    if set(mapping)!=set(annotations) or len(annotations)!=50:raise ValueError('Expected all 50 explicit judgments.')
    rows={p['row']['id']:p['row'] for p in packets}
    anonymous={a['code']:a for p in packets for a in p['answers']}
    records=[];disagreements=[]
    for code,annotation in annotations.items():
        source=mapping[code];path=ROOT/source['record_path']
        if sha(path)!=source['record_sha256']:raise ValueError('Judgment is for another answer: '+code)
        rec=json.loads(path.read_text());row=rows[source['id']];closed_book=source['system'] in ['lite','pro']
        manifest=path.parent.parent/'manifest.json'
        if sha(manifest)!=selection['source_manifests_sha256'][source['system']] or rec['run_manifest_sha256']!=sha(manifest):
            raise ValueError('Source run differs from frozen sample.')
        if rec['status']!=anonymous[code]['status'] or rec['question']!=row['question']:raise ValueError('Audit packet differs from source.')
        content=annotation['content_score'];evidence=annotation['evidence_score']
        if type(content) is not int or content not in (0,1,2):raise ValueError('Invalid content grade.')
        if evidence is not None and (type(evidence) is not int or evidence not in (0,1,2)):raise ValueError('Invalid evidence grade.')
        if closed_book and evidence is not None:raise ValueError('Citation score inapplicable to baseline.')
        if rec['status']=='error' and content!=0:raise ValueError('Execution errors must remain zero.')
        overall=content if evidence is None else min(content,evidence)
        prior_path=ROOT/'results/three_rag_auto/dev131_v9'/source['system']/'auto_reviews'/(source['id']+'.json')
        prior=None
        if not closed_book and prior_path.exists():
            prior=json.loads(prior_path.read_text())
            if prior['record_sha256']!=sha(path):raise ValueError('Old judge is for another record.')
        original=prior.get('verdict',{}).get('score') if prior and prior['status']=='ok' else None
        result={'code':code,**source,'dataset':row['dataset'],'question':row['question'],
            'reference_answer':row['reference_answer'],'answer':rec.get('result',{}).get('answer',''),
            'action':rec.get('result',{}).get('action'),'generation_status':rec['status'],
            **annotation,'overall_score':overall,'citation_applicability':
                'not_applicable_baseline' if closed_book else 'not_observable_execution_error' if rec['status']=='error' else 'not_required_for_action' if evidence is None else 'required',
            'old_judge_status':prior['status'] if prior else 'not_run','old_judge_score':original,
            'old_judge_sha256':sha(prior_path) if prior else None,
            'reviewer':'Codex source-text review, no API judge, no independent double annotation'}
        records.append(result)
        if original==2 and content<2:
            disagreements.append({'code':code,'system':source['system'],'id':source['id'],'judge_score':2,
                 'audited_content_score':content,'reason':annotation['reason'],
                 'judge_reason':prior['verdict']['reason'],'record_sha256':sha(path)})
    systems={}
    for system in SYSTEMS:
        group=[r for r in records if r['system']==system]
        if len(group)!=10 or {r['id'] for r in group}!=set(selection['selected_ids']):raise ValueError('Unpaired sample.')
        factual_quotes=[r for r in group if r['evidence_score'] is not None]
        systems[system]={'n':10,'full_content':sum(r['content_score']==2 for r in group),
            'partial_content':sum(r['content_score']==1 for r in group),'failed_content':sum(r['content_score']==0 for r in group),
            'execution_errors':sum(r['generation_status']=='error' for r in group),
            'mean_content_score':statistics.mean(r['content_score'] for r in group),
            'mean_content_score_accepted_only':statistics.mean(r['content_score'] for r in group if r['generation_status']=='ok'),
            'citation_review_count':len(factual_quotes),'fully_supported_selected_quotes':sum(r['evidence_score']==2 for r in factual_quotes),
            'mean_citation_score_when_applicable':statistics.mean(r['evidence_score'] for r in factual_quotes) if factual_quotes else None,
            'correct_and_grounded_or_no_citations_required':sum(r['overall_score']==2 for r in group) if system not in ['lite','pro'] else None,
            'categories':dict(Counter(r['category'] for r in group)),
            'datasets':{d:{'n':sum(r['dataset']==d for r in group),'mean_content_score':statistics.mean(r['content_score'] for r in group if r['dataset']==d)} for d in sorted({r['dataset'] for r in group})}}
    old_scored=[r for r in records if r['old_judge_score'] is not None]
    judge_comparison={'paired_accepted_old_judgments':len(old_scored),
        'old_grade_above_content_score':sum(r['old_judge_score']>r['content_score'] for r in old_scored),
        'old_full_but_content_not_full':len(disagreements),
        'old_full_but_citation_incomplete_with_correct_content':sum(r['old_judge_score']==2 and r['content_score']==2 and r['evidence_score'] is not None and r['evidence_score']<2 for r in old_scored),
        'old_judge_execution_errors_on_sample':sum(r['old_judge_status']=='error' for r in records),
        'note':'Diagnostic comparison on a tiny balanced dev sample; no calibration pass or reliability estimate claimed.'}
    summary={'selection':selection,'systems':systems,'judge_comparison':judge_comparison,
        'provenance':{'selection_sha256':sha(RUN/'selection.json'),'anonymous_annotations_sha256':sha(RUN/'annotations_blind.json'),
            'mapping_sha256':sha(RUN/'mapping.json'),'corpus_sha256':sha(ROOT/'data/processed/chunks.jsonl'),
            'registry_sha256':sha(ROOT/'data/registry.json'),'script_sha256':sha(Path(__file__))},
        'limitations':['Only 10 paired dev questions, 2 per task, not a population ranking or independent test.',
            'Explicit Codex review of extracted source text and metadata; not independent human/double annotation or visual PDF QA.',
            'System labels masked during annotation, but RAG citations reveal system class; some cases were known from prior development.',
            'COM-010 overlaps a prior calibration question; subset is not a new held-out calibration set.',
            'Content and selected-quote support are separate. Alternative valid pages allowed; scope/edition and omitted conditions may lower citation score.',
            'A cautious baseline refusal may be honest but still fail an answerable task; corpus-specific questions favor systems with corpus access.']}
    (RUN/'reviews.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
    (RUN/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    (RUN/'judge_disagreements.json').write_text(json.dumps(disagreements,ensure_ascii=False,indent=2)+'\n')
    output=io.StringIO();writer=csv.DictWriter(output,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)
    (RUN/'reviews.csv').write_text('\ufeff'+output.getvalue(),encoding='utf-8')
    lines=['# Проверка небольшой выборки: пять систем','',
        'Проверены **10 одинаковых dev-вопросов × 5 систем = 50 записей**. По два вопроса каждой из пяти задач. Ответы не перегенерировались; API не вызывался.','',
        'Выборка зафиксирована до чтения ответов: в каждой задаче выбраны два минимальных SHA256(seed|dataset|id), seed `'+selection['seed']+'`. ID: '+', '.join(selection['selected_ids'])+'. Названия систем скрыты при выставлении оценок под кодами A001…A050; наличие цитат всё же отличает RAG от closed-book. После фиксации оценок раскрыта mapping.json.','',
        '## Содержание','',
        '| Система | Полные /10 | Частичные | Неуспешные | Ошибки выполнения внутри неуспехов | Средний балл /2 |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for system,m in systems.items():lines.append(f"| {system} | {m['full_content']} | {m['partial_content']} | {m['failed_content']} | {m['execution_errors']} | {m['mean_content_score']:.2f} |")
    lines+=['','Это описание десяти проверенных вопросов, **не надёжный рейтинг на всём dev131**. Разница в один ответ меняет долю на 10 п.п.; оценка стратифицирована по задачам, а не случайная по всем 131 без учёта задачи.','',
        '0 — существенная ошибка/не выполнена задача; 1 — полезный неполный ответ без существенного неверного факта; 2 — полный корректный ответ или уместное уточнение/отказ. Ошибки выполнения остаются нулём. Честный отказ бейзлайна не является выдумкой, но не решает вопрос с доступным фактическим ответом.','',
        '## Цитаты отдельно от содержания','',
        '| RAG | Проверено фактических подтверждений | Полные выделенные подтверждения | Средний балл цитат /2 |',
        '| --- | ---: | ---: | ---: |']
    for system,m in systems.items():
        if system in ['lite','pro']:continue
        value=m['mean_citation_score_when_applicable']
        lines.append(f"| {system} | {m['citation_review_count']} | {m['fully_supported_selected_quotes']} | {value:.2f} |")
    lines+=['','Правильные безопасные отказы/уточнения без фактических добавлений не требуют цитат и исключены из среднего балла цитат. Для бейзлайнов эта метрика неприменима.','',
        'Балл цитат строгий: 2 — пригодное полное выделенное подтверждение, 1 — правильная исходная страница/факт с неполным выделением модели/условия либо несовпадающей областью документа, 0 — существенный факт не подтверждён выбранными источниками или источник/условие неверны. Содержание при этом может получить 2.','',
        '## Контроль старого судьи','',
        f"Из {len(old_scored)} сопоставимых принятых оценок старого судьи в {judge_comparison['old_grade_above_content_score']} случаях оценка выше оценки содержания по аудиту. Среди них в {len(disagreements)} случае поставлено 2, хотя содержание не заслуживает полного балла. Отдельно в {judge_comparison['old_full_but_citation_incomplete_with_correct_content']} случаях содержание верно, но выбранные цитаты неполны/непригодны. Это диагностические наблюдения на данной выборке, не оценка частоты ошибок на всех ответах.",'']
    for d in disagreements:lines.append(f"- **{d['system']} {d['id']}**: судья 2, аудит содержания {d['audited_content_score']}. {d['reason']}")
    lines+=['','## Как воспроизвести и ограничения','',
        'reviews.csv — все ответы, эталоны, две оценки и причины. reviews.json привязан к SHA256 исходных records; packets.json хранит выбранные цитаты и полные процитированные страницы. summary.json содержит оценки по задачам и происхождение данных. Пересобрать сводку без API: `.venv/bin/python scripts/summarize_manual_sample.py`. Скрипт только агрегирует явные аннотации, сам не оценивает смысл.','',
        'Сверка выполнена Codex по извлечённому тексту страниц и метаданным, без независимой двойной разметки и без визуального перечитывания PDF. Это не человеческая экспертная приёмка. COM-010 уже встречался при разработке судьи, HAL-008 — в пилоте; выборка не является новой независимой калибровкой. Допустимые альтернативные страницы принимались, неполные цитаты и неподтверждённая редакция отмечались отдельно.','',
        'Автоматический судья по-прежнему не прошёл контроль. Маленькая проверка подтвердила его смысловые ошибки; запускать его на всех ответах ради итогового рейтинга пока нельзя. Следующий шаг — расширение и независимая перепроверка разметки либо другой проверенный протокол оценивания. Прогоны моделей, код RAG/бейзлайнов и test этой работой не менялись.']
    (RUN/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'systems':systems,'judge_comparison':judge_comparison},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
