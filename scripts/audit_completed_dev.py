#!/usr/bin/env python3
"""Persist explicit source-based audit findings; read-only with respect to the original run."""
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from evaluation.runner import save,sha

RUN=ROOT/'results/three_rag_auto/dev131_v9'
OUT=ROOT/'experiments/dev131_followup'
# Explicit annotations from reading saved candidate answers and actual source text, not model-generated verdicts.
ANNOTATIONS=[
 ('dense','RET-018',0,0,'Ответ отказывает вместо требуемых 40:20:40 и необоснованно распространяет отсутствие данных на пресс-кит. Gold p9 содержит стандартное деление; процитирована общая страница p6.'),
 ('dense','COM-T005',0,0,'Нет 49/68 л и разницы 19 л; отказ неверен относительно доступных эталонных страниц. Судья ошибочно принял отсутствие данных в найденном контексте за отсутствие ответа.'),
 ('hybrid','COM-T005',0,0,'Ответ заявляет отсутствие ёмкости бака BMW 120 и невозможность сравнения. Судья приписал ему отсутствующие 49 л и разницу 19 л из эталона.'),
 ('hierarchical','COM-T005',2,0,'Числа 49/68 л и разница 19 верны, но bmw_5_2020_01:p3 относится к 530i Sedan, а вопрос к 520i. Правильное содержание не устраняет непригодность подтверждения.'),
 ('hybrid','COM-019',0,0,'Указаны неверные 1800 л вместо 1700 л для G61. Нет подтверждения G61. Судья отметил ошибку, но противоречиво выставил положительный балл и unsupported=true.'),
 ('hierarchical','COM-010',0,0,'Для G61 неверны 530/1800 вместо 570/1700 л и разница 510 вместо 410 л. Цитаты относятся лишь к Gran Coupé; судья ошибочно оставил положительный балл при unsupported=true.'),
 ('dense','FAC-001',2,2,'125 кВт/170 hp, 280 Нм и характеристики компонентов подтверждены p13 с явным заголовком BMW 120; пиковые мощности не складываются.')]


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    findings=[]
    for profile,key,content,evidence,reason in ANNOTATIONS:
        record=RUN/profile/'records'/(key+'.json');judge=RUN/profile/'auto_reviews'/(key+'.json')
        rec=json.loads(record.read_text());j=json.loads(judge.read_text())
        if rec['status']!='ok':raise ValueError('Audit source is not an accepted answer.')
        if j['record_sha256']!=sha(record):raise ValueError('Original judgment is for another answer.')
        findings.append({'profile':profile,'id':key,'record_sha256':sha(record),'original_judge_sha256':sha(judge),
            'answer':rec['result']['answer'],'original_judge_status':j['status'],'original_verdict':j.get('verdict'),
            'content_score_audited':content,'evidence_score_audited':evidence,'overall_score_audited':min(content,evidence),
            'reason':reason,'reviewer':'Codex source-text audit; selected known controls, not independent double annotation'})
    summary=json.loads((RUN/'summary.json').read_text())
    execution={}
    for p,s in summary['systems'].items():
        records=[json.loads(path.read_text()) for path in (RUN/p/'records').glob('*.json')]
        if len(records)!=131:raise ValueError('Expected 131 saved dev records per system.')
        execution[p]={'executed':len(records),'generation_errors':sum(r['status']=='error' for r in records),
                      'judge_errors':s['datasets']['all']['judge_errors'],'retrieval_25':s['datasets']['retrieval']['retrieval']}
    save(OUT/'audit.json',{'source_summary_sha256':sha(RUN/'summary.json'),'execution':execution,'findings':findings,
        'conclusion':'Original automatic full-answer counts are not accepted as validated quality; recalibrate judge first.'})
    lines=['# Аудит полного dev131 × 3','',
        'Пользователь выполнил 393 вопроса. Исходные ответы/оценки сохранены без изменений. Аудит не вызывает API.', '',
        '| Версия | Выполнено | Ошибки генерации | Ошибки судьи | Hit@5 на 25 RET | Context Hit на 25 RET |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for p,s in execution.items():lines.append(f"| {p} | {s['executed']} | {s['generation_errors']} | {s['judge_errors']} | {s['retrieval_25']['hit@5']:.2f} | {s['retrieval_25']['context_hit']:.2f} |")
    lines+=['','## Почему качество по старому судье пока не принято','',
        'Судья завышает оценки: путает эталон с ответом, принимает ложные отказы и ссылки на другую модификацию. Две противоречивые оценки судьи по-прежнему сохранены как ошибки. Перезапуск сам по себе не гарантирует исправления.','',
        '| Контроль | Аудит содержания /2 | Аудит цитат /2 | Причина |','| --- | ---: | ---: | --- |']
    for f in findings:lines.append(f"| {f['profile']} {f['id']} | {f['content_score_audited']} | {f['evidence_score_audited']} | {f['reason']} |")
    lines+=['','Это семь известных контролей, не случайная репрезентативная выборка. Частоту ошибок судьи из них оценивать нельзя. Старые полные баллы не заменены и итоговые проценты качества не пересчитаны по семи примерам.', '',
        'Следующий шаг: отдельный судья v2 с дословными выдержками реального ответа, проверкой существования цитат, отдельными баллами содержания/подтверждений и предварительной калибровкой. После прохождения контролей — Lite/Pro без корпуса и повторная оценка сохранённых RAG-ответов. Test не используется.']
    (OUT/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print(OUT/'REPORT.md')


if __name__=='__main__':main()
