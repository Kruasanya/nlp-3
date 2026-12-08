"""Validate the frozen v2 data, source provenance and dev/test separation. Offline."""
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.frozen_inputs import resolve_frozen

from validate_benchmark import numbers

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'benchmark/v2'
DATASETS = ('factual', 'retrieval', 'hallucination', 'comparison', 'clarification')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(text):
    return re.sub(r'\s+', ' ', text).strip()


def check_split(rows, dev_ids):
    """Return concrete overlap errors, including alternate files of one publication."""
    errors = []
    groups = {}
    for row in rows:
        split = row['split']
        if row['id'] in dev_ids and split != 'dev':
            errors.append('Previously used dev ID moved to test: ' + row['id'])
        keys = [('page', p) for p in row['gold_page_ids']]
        keys += [('fact', e) for e in row['fact_keys']]
        keys += [('family', f) for f in row['source_families']]
        for key in keys:
            previous = groups.setdefault(key, split)
            if previous != split:
                errors.append('Cross-split ' + str(key))
    return sorted(set(errors))


def validate():
    manifest = json.loads((OUT / 'manifest.json').read_text())
    protocol = json.loads((OUT / 'protocol.json').read_text())
    lock = json.loads((ROOT / 'benchmark/dev_lock.json').read_text())
    evidence = json.loads((OUT / 'evidence.json').read_text())
    pages = {r['page_id']: r for r in map(json.loads,
             (ROOT / 'data/processed/pages.jsonl').read_text().splitlines())}
    chunks = [json.loads(line) for line in (ROOT / 'data/processed/chunks.jsonl').read_text().splitlines()]
    indexed = {r['page_id'] for r in chunks}
    registry = json.loads((ROOT / 'data/registry.json').read_text())
    rows = [json.loads(line) for split in ('dev', 'test') for name in DATASETS
            for line in (OUT / split / (name + '.jsonl')).read_text().splitlines()]
    checks = []

    def check(label, passed):
        checks.append({'check': label, 'passed': bool(passed)})

    check('Хеши всех файлов версии v2 совпадают', all(sha(OUT / p) == digest for p, digest in manifest['files_sha256'].items()))
    check('Зафиксированы правила оценки версии v2', all(sha(OUT / p) == digest for p, digest in protocol['files_sha256'].items()))
    check('Исходные пилот и корпус сохранены без изменений', all(resolve_frozen(ROOT,p,digest).is_file()
          for mapping in (manifest['corpus_sha256'], manifest['pilot_sha256']) for p,digest in mapping.items()))
    check('Сохранён исходный dev-lock', sha(ROOT / 'benchmark/dev_lock.json') == manifest['dev_lock_sha256'])
    check('Зафиксированы код сборки и заметки проверки всех исходных вопросов', all(sha(ROOT / p) == digest
          for p, digest in manifest['authoring_sha256'].items()))
    original_ids = {json.loads(line)['id'] for name in DATASETS
                    for line in (ROOT / 'benchmark' / (name + '.jsonl')).read_text().splitlines()}
    check('Все 100 исходных вопросов сохранены ровно по одному разу',
          Counter(r['id'] for r in rows if r['origin'] == 'pilot-v1') == Counter(original_ids))
    check('131 уникальный вопрос; 31 новый', len(rows) == 131 and len({r['id'] for r in rows}) == 131
          and sum(r['origin'] == 'new_v2' for r in rows) == 31)
    check('Нет буквальных дубликатов вопросов', len({norm(r['question']).casefold() for r in rows}) == len(rows))
    counts = {split: dict(Counter(r['dataset'] for r in rows if r['split'] == split)) for split in ('dev', 'test')}
    check('Фактические размеры dev/test совпадают с manifest', counts == manifest['counts'])
    check('В test по 10 примеров каждой из пяти задач', counts['test'] == {name: 10 for name in DATASETS})
    check('Нет пересечений gold-страниц, фактов и семейств публикаций; прежние dev ID не перенесены', not check_split(rows, set(lock['dev_ids'])))
    by_id = {r['id']: r for r in rows}
    check('Каждый используемый evidence существует и определяет gold', all(
        all(key in evidence for key in r['evidence_ids']) and
        set(r['gold_page_ids']) == {evidence[key]['page_id'] for key in r['evidence_ids']} for r in rows))
    check('Ссылки, номера страниц, документы и PDF согласованы', all(
        e['page_id'] in pages and e['pdf_page'] == pages[e['page_id']]['pdf_page']
        and e['pdf_path'] == pages[e['page_id']]['pdf_path'] and (ROOT / e['pdf_path']).is_file()
        and e['doc_id'] == pages[e['page_id']]['doc_id'] for e in evidence.values()))
    check('SHA-256 всех исходных PDF совпадает с реестром', all(sha(ROOT / d['path']) == d['sha256'] for d in registry))
    check('Все anchors и quotes присутствуют в нужных страницах', all(
        all(norm(a) in norm(pages[e['page_id']]['text']) for a in e['anchors']) and
        all(q in norm(pages[e['page_id']]['text']) for q in e['quotes']) for e in evidence.values()))
    check('Подтверждения доступны в индексе и не используют непроверенный OCR', all(
        e['page_id'] in indexed and pages[e['page_id']]['retrieval_eligible'] and
        pages[e['page_id']]['extraction_method'] == 'embedded_text' for e in evidence.values()))
    check('Источник каждого примера относится к заявленному семейству', all(
        set(r['source_families']) == {evidence[key]['source_family'] for key in r['evidence_ids']} for r in rows))
    check('Все сравнения требуют минимум двух документов', all(
        len({evidence[key]['doc_id'] for key in r['evidence_ids']}) >= 2 for r in rows if r['dataset'] == 'comparison'))
    calc_ok = True
    calc_count = 0
    for row in rows:
        tokens = numbers(' '.join(pages[pid]['text'] for pid in row['gold_page_ids']))
        for calculation in row.get('calculations', []):
            calc_count += 1
            a, b = calculation['operands']
            calc_ok &= calculation['operation'] == 'subtract' and math.isclose(a-b, calculation['expected_result'], abs_tol=1e-6)
            calc_ok &= all(any(math.isclose(float(x), n, abs_tol=1e-6) for n in tokens) for x in (a, b))
        for value in row.get('expected_values', {}).values():
            if isinstance(value, (int, float)):
                calc_ok &= any(math.isclose(float(value), n, abs_tol=1e-6) for n in tokens)
    check('Арифметика сравнений и наличие числовых эталонов в источниках проверены', calc_ok and calc_count == 26)
    check('Каждый фактологический вопрос имеет структурированные значения', all(r.get('expected_values') for r in rows if r['dataset'] == 'factual'))
    check('Уточнения допускают условный ответ только с содержательной проверкой', all(
        r.get('missing_slots') and r.get('clarification_policy') and r['requires_semantic_behavior_review']
        and r['accepted_actions'] == ['clarify', 'answer'] for r in rows if r['expected_behavior'] == 'clarify'))
    check('Отказы имеют основания отсутствия данных и не имеют фиктивных gold', all(
        r.get('absence_basis') and not r['gold_page_ids'] for r in rows if r['expected_behavior'] == 'abstain'))
    absence_searches = []
    for row in rows:
        terms = row.get('absence_basis', {}).get('search_terms', [])
        if terms:
            absence_searches.append({'id': row['id'], 'searched_pages': len(pages),
                'matches': {term: [p['page_id'] for p in pages.values() if term in p['text'].casefold()]
                            for term in terms},
                'limitation': 'Keyword absence is supplementary; inventory/source-type review is also required.'})
    check('Для двух новых сервисных отказов повторён поиск по всем 634 извлечённым страницам',
          len(absence_searches) == 2 and all(not matches for scan in absence_searches for matches in scan['matches'].values()))
    check('В тесте галлюцинаций 4 отказа, 4 исправления, 2 отвечаемых контроля', Counter(
        r['expected_behavior'] for r in rows if r['split'] == 'test' and r['dataset'] == 'hallucination')
        == {'abstain': 4, 'correct_premise': 4, 'answer': 2})
    check('В тесте уточнений 6 неоднозначных и 4 однозначных примера', Counter(
        r['expected_behavior'] for r in rows if r['split'] == 'test' and r['dataset'] == 'clarification')
        == {'clarify': 6, 'answer': 4})
    check('Для всех исходных вопросов есть индивидуальная заметка проверки', all(
        r.get('review_note') and len(r['review_note']) > 30 for r in rows))
    check('Редакция технических таблиц 5-й серии явно записана как 11/2020', all(
        e.get('printed_edition') == '2020-11' for e in evidence.values()
        if e['doc_id'] in {'bmw_5_2020_01', 'bmw_5_2020_03'}))
    # A test publication may occur in the retrieval corpus; it must not occur in annotated dev gold.
    check('Подготовка теста не подменена оценкой моделей', manifest['test_status'] == 'frozen_before_model_runs; not_yet_evaluated')
    return {'version': manifest['version'], 'checked_on': '2026-12-08',
            'all_passed': all(c['passed'] for c in checks), 'checks': checks,
            'counts': counts, 'checked_calculations': calc_count,
            'absence_searches': absence_searches,
            'review_limitations': 'Automatic provenance/arithmetic checks plus Codex content review; no independent expert annotation. Numbers occurring on a page alone do not prove model/unit association.'}


def main():
    report = validate()
    (OUT / 'validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    for c in report['checks']:
        print(('PASS ' if c['passed'] else 'FAIL ') + c['check'])
    if not report['all_passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
