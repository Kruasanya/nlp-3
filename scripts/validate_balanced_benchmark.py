"""Validate same-series dev/test coverage and the held-out target-fact audit."""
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
OUT = ROOT / 'benchmark/balanced_v1'
DATASETS = ('factual', 'retrieval', 'hallucination', 'comparison', 'clarification')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(text):
    return re.sub(r'\s+', ' ', text).strip()


def split_errors(rows, pinned_dev_ids):
    """Shared series/publications are allowed; target facts and prior dev IDs are not."""
    errors, facts, gold = [], {}, {}
    for row in rows:
        split = row['split']
        if row['id'] in pinned_dev_ids and split != 'dev':
            errors.append('Previously used question moved to test: ' + row['id'])
        for key in row['fact_keys']:
            if facts.setdefault(key, split) != split:
                errors.append('Target fact in both splits: ' + key)
        for page in row['gold_page_ids']:
            if gold.setdefault(page, split) != split:
                errors.append('Gold page in both splits: ' + page)
    return sorted(set(errors))


def validate():
    manifest = json.loads((OUT / 'manifest.json').read_text())
    protocol = json.loads((OUT / 'protocol.json').read_text())
    previous = json.loads((ROOT / 'benchmark/v2/manifest.json').read_text())
    lock = json.loads((ROOT / 'benchmark/dev_lock.json').read_text())
    evidence = json.loads((OUT / 'evidence.json').read_text())
    catalog = json.loads((OUT / 'dev_fact_catalog.json').read_text())
    pages = {p['page_id']: p for p in map(json.loads, (ROOT / 'data/processed/pages.jsonl').read_text().splitlines())}
    indexed = {p['page_id'] for p in map(json.loads, (ROOT / 'data/processed/chunks.jsonl').read_text().splitlines())}
    rows = [json.loads(line) for split in ('dev', 'test') for name in DATASETS
            for line in (OUT / split / (name + '.jsonl')).read_text().splitlines()]
    dev = [r for r in rows if r['split'] == 'dev']
    test = [r for r in rows if r['split'] == 'test']
    original_rows = [json.loads(line) for split in ('dev', 'test') for name in DATASETS
                     for line in (ROOT / 'benchmark/v2' / split / (name + '.jsonl')).read_text().splitlines()]
    by_id = {r['id']: r for r in original_rows}
    checks = []

    def check(label, passed):
        checks.append({'check': label, 'passed': bool(passed)})

    check('Все хеши нового варианта совпадают', all(sha(OUT / p) == h for p, h in manifest['files_sha256'].items()))
    check('Авторский код зафиксирован', all(sha(ROOT / p) == h for p, h in manifest['authoring_sha256'].items()))
    check('Первый вариант v2 сохранён без изменения', sha(ROOT / 'benchmark/v2/manifest.json') == manifest['parent_manifest_sha256']
          and all(sha(ROOT / 'benchmark/v2' / p) == h for p, h in manifest['parent_files_sha256'].items()))
    check('Исходные пилот и корпус сохранены', all(resolve_frozen(ROOT,p,h).is_file() for p,h in
          {**previous['pilot_sha256'], **manifest['corpus_sha256']}.items()))
    check('Протокол и унаследованные определения метрик зафиксированы',
          all(sha(OUT / p) == h for p, h in protocol['files_sha256'].items()) and
          all(sha(ROOT / p) == h for p, h in protocol['external_files_sha256'].items()))
    check('Dev-lock сохранён', sha(ROOT / 'benchmark/dev_lock.json') == manifest['dev_lock_sha256'])
    check('181 уникальный ID: 131 dev и 50 test', len(rows) == len({r['id'] for r in rows}) == 181 and len(dev) == 131 and len(test) == 50)
    check('Все прежние 131 вопрос сохранены в dev с исходными вопросами/эталонами',
          {r['id'] for r in dev} == set(by_id) and all(
              r['question'] == by_id[r['id']]['question'] and r['reference_answer'] == by_id[r['id']]['reference_answer'] for r in dev))
    check('Нет буквальных дубликатов вопросов', len({norm(r['question']).casefold() for r in rows}) == len(rows))
    check('Прежние dev-вопросы и целевые факты не переносятся в test', not split_errors(rows, set(lock['dev_ids'])))
    check('Ключи прежних фактов разрешаются в проверенный каталог', all(
        set(r['fact_keys']) == {f for key in r['evidence_ids'] for f in catalog[key]}
        for r in dev if r['evidence_ids']))
    check('В каждом датасете теста по два основных вопроса на каждую из пяти серий', all(
        Counter(r['primary_series'] for r in test if r['dataset'] == name) == {s: 2 for s in range(1, 6)} for name in DATASETS))
    check('Все пять серий представлены в dev и test каждого датасета', all(
        {s for r in rows if r['split'] == split and r['dataset'] == name for s in r['series']} == set(range(1, 6))
        for split in ('dev', 'test') for name in DATASETS))
    check('Основная серия тестового примера входит в его охват', all(r['primary_series'] in r['series'] for r in test))
    check('Новый тест не состоит из прежних вопросов с заменённым split', not ({r['id'] for r in test} & set(by_id)))
    check('Новые целевые факты согласованы с карточками источников', all(
        set(r['fact_keys']) == {f for key in r['evidence_ids'] for f in evidence[key]['fact_keys']} for r in test if r['evidence_ids']))
    check('Gold-страницы каждого примера соответствуют его evidence', all(
        set(r['gold_page_ids']) == {evidence[key]['page_id'] for key in r['evidence_ids']} for r in rows))
    check('Ссылки, номера PDF и документы согласованы с корпусом', all(
        e['page_id'] in pages and (ROOT / e['pdf_path']).is_file()
        and e['pdf_path'] == pages[e['page_id']]['pdf_path'] and e['pdf_page'] == pages[e['page_id']]['pdf_page']
        and e['doc_id'] == pages[e['page_id']]['doc_id'] for e in evidence.values()))
    check('Цитаты и текстовые опоры находятся в нужных страницах', all(
        all(norm(a) in norm(pages[e['page_id']]['text']) for a in e['anchors'])
        and all(q in norm(pages[e['page_id']]['text']) for q in e['quotes']) for e in evidence.values()))
    check('Все подтверждения индексируются и не используют непроверенный OCR', all(
        e['page_id'] in indexed and pages[e['page_id']]['extraction_method'] == 'embedded_text' for e in evidence.values()))
    numeric_ok, calculations = True, 0
    for row in rows:
        source = numbers(' '.join(pages[p]['text'] for p in row['gold_page_ids']))
        for value in row.get('expected_values', {}).values():
            if isinstance(value, (int, float)):
                numeric_ok &= any(math.isclose(float(value), x, abs_tol=1e-6) for x in source)
        for c in row.get('calculations', []):
            calculations += 1
            a, b = c['operands']
            numeric_ok &= c['operation'] == 'subtract' and math.isclose(a-b, c['expected_result'], abs_tol=1e-6)
            numeric_ok &= all(any(math.isclose(value, x, abs_tol=1e-6) for x in source) for value in (a, b))
    check('Числовые эталоны и 34 вычисления согласованы с источниками', numeric_ok and calculations == 34)
    check('Все фактологические примеры имеют структурированные значения', all(r.get('expected_values') for r in rows if r['dataset'] == 'factual'))
    check('Каждое сравнение использует минимум два документа', all(
        len({evidence[key]['doc_id'] for key in r['evidence_ids']}) >= 2 for r in rows if r['dataset'] == 'comparison'))
    check('Тест галлюцинаций содержит 3 отказа, 5 исправлений и 2 отвечаемых контроля', Counter(
        r['expected_behavior'] for r in test if r['dataset'] == 'hallucination') == {'abstain': 3, 'correct_premise': 5, 'answer': 2})
    check('Тест уточнений содержит 5 неоднозначных и 5 однозначных примеров', Counter(
        r['expected_behavior'] for r in test if r['dataset'] == 'clarification') == {'clarify': 5, 'answer': 5})
    check('Уточнения допускают проверенный по смыслу условный ответ', all(
        r['requires_semantic_behavior_review'] and r.get('missing_slots') and r.get('clarification_policy')
        for r in rows if r['expected_behavior'] == 'clarify'))
    check('Отказы имеют основания отсутствия данных без фиктивных gold', all(
        r.get('absence_basis') and not r['gold_page_ids'] for r in rows if r['expected_behavior'] == 'abstain'))
    absence = []
    for row in test:
        basis = row.get('absence_basis')
        if not basis:
            continue
        scoped = [p for p in pages.values() if any(p['doc_id'].startswith(prefix) for prefix in basis['document_prefixes'])]
        hits = {term: [p['page_id'] for p in scoped if term in norm(p['text']).casefold()] for term in basis['search_terms']}
        absence.append({'id': row['id'], 'searched_pages': len(scoped), 'keyword_hits': hits,
                        'limitation': 'Supplementary search; source-scope review is also required.'})
    check('Для трёх новых отказов проверены область источников и поисковые термины', len(absence) == 3 and all(
        scan['searched_pages'] and all(not hits for hits in scan['keyword_hits'].values()) for scan in absence))
    check('Тест не объявлен результатом оценки моделей', manifest['test_status'] == 'frozen_before_model_runs; not_yet_evaluated')
    return dict(version=manifest['version'], checked_on='2026-12-08', all_passed=all(c['passed'] for c in checks),
                checks=checks, counts=manifest['counts'], primary_series_coverage=manifest['primary_series_coverage'],
                checked_calculations=calculations, absence_searches=absence,
                limitations='Canonical target attributes and wording reviewed by Codex; not independent expert annotation. Shared documents are intentionally allowed; incidental source content is not isolated.')


def main():
    report = validate()
    (OUT / 'validation.json').write_text(encode(report))
    for c in report['checks']:
        print(('PASS ' if c['passed'] else 'FAIL ') + c['check'])
    if not report['all_passed']:
        raise SystemExit(1)


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'


if __name__ == '__main__':
    main()
