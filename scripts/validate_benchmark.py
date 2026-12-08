"""Check benchmark counts, provenance, source anchors and numerical consistency."""
import collections
import hashlib
import json
import math
import re
from pathlib import Path
from build_benchmark import norm

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'benchmark'


def numbers(text):
    text=re.sub(r'(?<=\d)[\u00a0\u202f ](?=\d{3}(?:\D|$))','',text)
    result=[]
    for token in re.findall(r'(?<!\w)\d+(?:[.,]\d+)*',text):
        if re.fullmatch(r'\d{1,3}(?:,\d{3})+',token):token=token.replace(',','')
        else:token=token.replace(',','.')
        try:result.append(float(token))
        except ValueError:pass
    return result


def main():
    manifest=json.loads((OUT/'manifest.json').read_text())
    ev=json.loads((OUT/'evidence.json').read_text())
    pages={p['page_id']:p for p in map(json.loads,(ROOT/'data/processed/pages.jsonl').read_text().splitlines())}
    chunk_pages={c['page_id'] for c in map(json.loads,(ROOT/'data/processed/chunks.jsonl').read_text().splitlines())}
    datasets={k:[json.loads(l) for l in (OUT/f'{k}.jsonl').read_text().splitlines()] for k in manifest['counts']}
    rows=[r for rs in datasets.values() for r in rs]
    checks=[]
    def check(label,condition):checks.append({'check':label,'passed':bool(condition)})
    check('Пять датасетов по 20 примеров; всего 100',len(datasets)==5 and all(len(rs)==20 for rs in datasets.values()) and len(rows)==100)
    check('Все ID уникальны',len({r['id'] for r in rows})==100)
    check('Нет буквальных дубликатов вопросов',len({norm(r['question']).casefold() for r in rows})==100)
    check('Снимок корпуса совпадает с manifest',all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==sha for p,sha in manifest['corpus_sha256'].items()))
    check('Все ожидаемые действия корректны',all(r['expected_behavior'] in {'answer','clarify','abstain','correct_premise'} for r in rows))
    check('Эталоны и критерии заполнены',all(r['reference_answer'] and r['required_claims'] for r in rows))
    check('Все evidence ID разрешаются',all(k in ev for r in rows for k in r['evidence_ids']))
    check('Все ссылки ведут на существующие страницы и локальные PDF',all(
        e['page_id'] in pages and (ROOT/e['pdf_path']).is_file() and e['pdf_page']==pages[e['page_id']]['pdf_page'] for e in ev.values()))
    check('Все текстовые опоры и цитаты присутствуют на исходных страницах',all(
        all(norm(a) in norm(pages[e['page_id']]['text']) for a in e['anchors']) and
        all(q in norm(pages[e['page_id']]['text']) for q in e['quotes']) for e in ev.values()))
    check('Подтверждения доступны в основном поисковом наборе и не используют OCR',all(
        e['page_id'] in chunk_pages and pages[e['page_id']]['extraction_method']=='embedded_text' for e in ev.values()))
    check('Gold-страницы соответствуют подтверждениям',all(
        r['gold_page_ids']==sorted({ev[k]['page_id'] for k in r['evidence_ids']}) for r in rows))
    check('Все 20 фактологических примеров имеют структурированные значения',all(r.get('expected_values') for r in datasets['factual']))
    # Token presence is a smoke check, not semantic proof of cell-to-model association.
    numeric_ok=True
    for r in datasets['factual']:
        source=' '.join(pages[pid]['text'] for pid in r['gold_page_ids'])
        tokens=numbers(source)
        for value in r['expected_values'].values():
            if isinstance(value,(int,float)) and not any(math.isclose(float(value),n,abs_tol=1e-6) for n in tokens):numeric_ok=False
    check('Числа фактологических эталонов встречаются в подтверждающих страницах',numeric_ok)
    fact_series=collections.Counter()
    for r in datasets['factual']:
        series=set(x for pid in r['gold_page_ids'] for x in pages[pid]['series'])
        fact_series.update(series)
    check('В фактологическом датасете по 4 вопроса на каждую серию',dict(fact_series)=={1:4,2:4,3:4,4:4,5:4})
    check('Каждое сравнение требует минимум двух документов',all(
        len({ev[k]['doc_id'] for k in r['evidence_ids']})>=2 for r in datasets['comparison']))
    calc_ok=True;calc_count=0
    for r in datasets['comparison']:
        source_numbers=numbers(' '.join(pages[pid]['text'] for pid in r['gold_page_ids']))
        for c in r.get('calculations',[]):
            calc_count+=1
            calc_ok &= c['operation']=='subtract' and math.isclose(c['operands'][0]-c['operands'][1],c['expected_result'],abs_tol=1e-6)
            calc_ok &= all(any(math.isclose(x,n,abs_tol=1e-6) for n in source_numbers) for x in c['operands'])
    check('Арифметика сравнений верна, операнды есть в источниках',calc_ok and calc_count>0)
    hall=collections.Counter(r['expected_behavior'] for r in datasets['hallucination'])
    clarify=collections.Counter(r['expected_behavior'] for r in datasets['clarification'])
    check('Галлюцинации: 10 отказов, 6 исправлений и 4 отвечаемых контроля',hall=={'abstain':10,'correct_premise':6,'answer':4})
    check('Уточнения: 12 неоднозначных запросов и 8 отвечаемых контролей',clarify=={'clarify':12,'answer':8})
    check('Для отказов указана проверяемая причина, нет фиктивных gold-страниц',all(
        r.get('absence_basis') and not r['evidence_ids'] and not r['gold_page_ids'] for r in datasets['hallucination'] if r['expected_behavior']=='abstain'))
    check('Для уточнений перечислены недостающие параметры',all(
        r.get('missing_slots') for r in datasets['clarification'] if r['expected_behavior']=='clarify'))
    check('Пилот не объявлен закрытым тестом, оценки моделей не выдуманы',all(r['split']=='pilot_unsplit' for r in rows) and manifest['models_evaluated'] is False)
    payload={'all_passed':all(c['passed'] for c in checks),'checks':checks,'counts':manifest['counts'],
             'evidence_cards':len(ev),'supporting_pages':len({e['page_id'] for e in ev.values()}),'checked_calculations':calc_count,
             'limitation':'Автоматические проверки не заменяют независимую экспертную проверку смысла всех вопросов.'}
    (OUT/'validation.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
    lines=['# Проверка бенчмарка','', 'Дата: 2 декабря 2026 года. Версия: pilot-v1.','',
           f"Примеров: {len(rows)}. Карточек подтверждений: {len(ev)}. Уникальных подтверждающих страниц: {payload['supporting_pages']}. Проверенных вычислений: {calc_count}.",'']
    for c in checks:lines.append(('- [x] ' if c['passed'] else '- [ ] ')+c['check'])
    lines += ['','Проверка наличия чисел в тексте — дополнительная проверка извлечения, а не доказательство правильной привязки числа к модели. Эталоны составлялись по соответствующим разделам и контексту страниц; независимой экспертной проверки пока нет.',
              '', 'Источники с OCR не используются. Отсутствие ответов в негативных примерах обосновано составом корпуса и характером запроса, а не фиктивной отрицательной цитатой.',
              '', 'Сходные факты в разных датасетах намеренно сохранены для контролей. Разделение на dev/test и оценка моделей ещё не выполнены.']
    (OUT/'VALIDATION.md').write_text('\n'.join(lines)+'\n')
    for c in checks:print(('PASS ' if c['passed'] else 'FAIL ')+c['check'])
    if not payload['all_passed']:raise SystemExit(1)


if __name__=='__main__':main()
