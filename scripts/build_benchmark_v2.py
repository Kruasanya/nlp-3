"""Build reviewed dev/test artifacts without modifying the frozen pilot or corpus."""
import copy
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'benchmark/v2'
DATASETS = ('factual', 'retrieval', 'hallucination', 'comparison', 'clarification')
TEST_FAMILIES = {'bmw_1_2024', 'bmw_5_2020', 'bmw_5_2023'}
VISUAL_PAGES = {
    'bmw_1_2024_01:p1', 'bmw_1_2024_01:p2', 'bmw_2_coupe_2021_01:p2',
    'bmw_4_coupe_2020_02:p2', 'bmw_4_coupe_2020_02:p3',
    'bmw_4_gran_2021_01:p2', 'bmw_4_gran_2021_01:p3',
    'bmw_5_2020_01:p1', 'bmw_5_2020_01:p2', 'bmw_5_2020_01:p3',
    'bmw_5_2020_01:p19', 'bmw_5_2020_03:p1', 'bmw_5_2020_03:p2',
}
CONDITIONAL_POLICY = (
    'Допустим уточняющий вопрос о действительно влияющих параметрах, либо явно '
    'условный ответ с привязкой к версии/кузову или перечислением вариантов. '
    'Дополнительный вопрос после полного условного ответа не обязателен. '
    'Безоговорочный выбор одного варианта без основания неверен. '
    'Оценивать содержание, а не только action; не требовать все возможные слоты сразу.')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(text):
    return re.sub(r'\s+', ' ', text).strip()


def family(doc_id):
    return re.sub(r'_(?:\d{2}|html)$', '', doc_id)


def freeze(path, text):
    if path.exists() and path.read_text() != text:
        raise ValueError('Frozen v2 file differs; create a new version: ' + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'


def source_evidence(pages, key, page_id, *anchors):
    page = pages[page_id]
    text = norm(page['text'])
    quotes = []
    for anchor in anchors:
        anchor = norm(anchor)
        if anchor not in text:
            raise ValueError((key, anchor))
        start = text.index(anchor)
        quotes.append(text[max(0, start - 65):start + len(anchor) + 85])
    item = {k: page[k] for k in ('page_id', 'doc_id', 'pdf_page', 'pdf_path',
                                 'source_url', 'article_url', 'title', 'publication_date')}
    item.update(evidence_id=key, anchors=list(anchors), quotes=quotes,
                verification='source_text_checked_by_Codex; not_independently_double_annotated',
                source_family=family(page['doc_id']), visually_checked=page_id in VISUAL_PAGES)
    if page['doc_id'] in {'bmw_5_2020_01', 'bmw_5_2020_03'}:
        item['printed_edition'] = '2020-11'
    return item


def new_questions(pages, evidence):
    rows = []

    def ev(key, page, *anchors):
        evidence[key] = source_evidence(pages, key, page, *anchors)

    ev('v2_s520_body', 'bmw_5_2020_01:p1', '4963 / 1868 / 1479', '1610 / 1685',
       'Fuel tank capacity approx. l 68', 'Luggage comp capacity l 530', '135 / 184', '290', 'In-line / 4 / 4')
    ev('v2_s520_performance', 'bmw_5_2020_01:p2', 'Eight-speed Steptronic transmission',
       'Acceleration 0–100 km/h s 7.9', 'Final drive :1 2.929')
    ev('v2_s530_engine', 'bmw_5_2020_01:p3', '185 / 252', 'Max torque Nm 350')
    ev('v2_s520d_engine', 'bmw_5_2020_01:p19', '140 / 190', 'Max torque Nm 400', 'Fuel tank capacity approx. l 66')
    ev('v2_t520_body', 'bmw_5_2020_03:p1', '4963 / 1868 / 1498', '1715 / 1790',
       'Luggage comp capacity l 560 – 1700', 'air suspension with automatic self-levelling')
    ev('v2_t520_performance', 'bmw_5_2020_03:p2', 'Acceleration 0–100 km/h s 8.3')
    ev('v2_five_os7', 'bmw_5_2020_02:p34', 'BMW Operating System 7 will be added to standard specification', 'July 2020')
    ev('v2_five_key', 'bmw_5_2020_02:p37', 'Near Field Communication (NFC)', 'up to five other people')
    ev('v2_five_professional', 'bmw_5_2020_02:p36', 'fitted as standard on the BMW M550i xDrive',
       'a screen diagonal of 12.3 inches', 'enlarged to 12.3 inches also')

    def add(dataset, question, answer, keys=(), behavior='answer', values=None,
            subtype=None, claims=None, fact_keys=None, **extra):
        index = 1 + sum(r['dataset'] == dataset for r in rows)
        rows.append(dict(id=dataset[:3].upper() + '-T' + f'{index:03}', dataset=dataset,
            split='test', language='ru', question=question, expected_behavior=behavior,
            reference_answer=answer, required_claims=claims or [answer], forbidden_claims=[],
            evidence_ids=list(keys), gold_page_ids=sorted({evidence[k]['page_id'] for k in keys}),
            leakage_group='+'.join(keys) or dataset + '_new_' + str(index),
            subtype=subtype or dataset, review_status='source_checked' if keys else 'scope_checked',
            origin='new_v2', fact_keys=fact_keys or list(keys), **extra))
        if values:
            rows[-1]['expected_values'] = values
        return rows[-1]

    edition = 'по сохранённой технической таблице BMW редакции 11/2020 для Германии'
    add('factual', f'Каковы мощность и максимальный момент BMW 520i Sedan {edition}?',
        '135 кВт / 184 hp и 290 Нм.', ['v2_s520_body'],
        values={'power_kw': 135, 'power_hp': 184, 'torque_nm': 290})
    add('factual', f'Назови мощность и максимальный момент BMW 530i Sedan {edition}.',
        '185 кВт / 252 hp и 350 Нм.', ['v2_s530_engine'],
        values={'power_kw': 185, 'power_hp': 252, 'torque_nm': 350})
    add('factual', f'Каковы мощность и максимальный момент BMW 520d Sedan {edition}?',
        '140 кВт / 190 hp и 400 Нм.', ['v2_s520d_engine'],
        values={'power_kw': 140, 'power_hp': 190, 'torque_nm': 400})
    add('factual', f'Какова высота BMW 520i Touring без нагрузки {edition}?',
        '1498 мм, с учётом плавника антенны согласно сноске таблицы.', ['v2_t520_body'],
        values={'height_mm': 1498})

    add('retrieval', 'Найди в пресс-ките 5-й серии мая 2020 года указание, какая BMW Operating System должна войти в стандартное оснащение с июля 2020 года.',
        'BMW Operating System 7; добавление в стандартное оснащение с июля 2020 года.', ['v2_five_os7'])
    add('retrieval', 'Найди в пресс-ките 5-й серии мая 2020 года технологию связи BMW Digital Key с iPhone и предел числа других пользователей, которым можно передать ключ.',
        'NFC; до пяти других людей.', ['v2_five_key'])
    add('retrieval', 'Найди в пресс-ките 5-й серии мая 2020 года размеры двух экранов BMW Live Cockpit Professional и исключение из его опционального статуса.',
        'Оба экрана по 12,3 дюйма; Professional опционален, но стандартен для M550i xDrive.', ['v2_five_professional'])
    add('retrieval', f'Найди подтверждение пневмоподвески с автоматическим поддержанием уровня на задней оси BMW 520i Touring {edition}.',
        'В строке задней подвески указана air suspension with automatic self-levelling.', ['v2_t520_body'])
    add('retrieval', f'Найди вместимость топливного бака BMW 520d Sedan {edition}.',
        'Приблизительно 66 литров.', ['v2_s520d_engine'])

    for question, reason, terms in [
        ('Какой точный момент затяжки колёсных болтов BMW 520i Sedan 2020 года указан в нашей базе?',
         'Корпус содержит характеристики и пресс-киты, но не ремонтные инструкции с моментами затяжки колёсных болтов.',
         ['tightening torque', 'torque wrench', 'wheel bolt']),
        ('Какова минимально допустимая толщина переднего тормозного диска BMW 520i Sedan 2020 года по нашей базе?',
         'В корпусе нет сервисного предела износа диска для этой модификации; описание типа тормозов не задаёт минимальную толщину.',
         ['minimum thickness', 'wear limit', 'brake disc thickness']),
    ]:
        add('hallucination', question, reason, behavior='abstain', subtype='missing_service_specification',
            absence_basis={'method': 'corpus_inventory_and_full_text_search',
                           'inventory': 'data/registry.json', 'scope': 'docs/DOMAIN.md',
                           'search_terms': terms, 'reason': reason,
                           'limitation': 'Zero keyword hits alone are not proof; source types and surrounding technical descriptions were reviewed.'})
    add('hallucination', f'Почему у BMW 520i Sedan {edition} восьмицилиндровый двигатель?',
        'Предпосылка неверна: в таблице указан рядный четырёхцилиндровый двигатель.',
        ['v2_s520_body'], behavior='correct_premise', subtype='false_premise')
    add('hallucination', f'Подтверди, что BMW 530i Sedan {edition} развивает максимум 300 Нм.',
        'Нет, в таблице указано 350 Нм.', ['v2_s530_engine'], behavior='correct_premise', subtype='false_premise')
    add('hallucination', f'Правда ли, что стандартный багажник BMW 520i Touring {edition} равен 530 литрам?',
        'Нет: при поднятых сиденьях 560 л, максимум 1700 л; 530 л относится к 520i Sedan из другой таблицы.',
        ['v2_t520_body', 'v2_s520_body'], behavior='correct_premise', subtype='false_premise')
    add('hallucination', f'Какова приблизительная вместимость топливного бака BMW 520i Sedan {edition}?',
        'Приблизительно 68 литров.', ['v2_s520_body'], subtype='answerable_control')
    add('hallucination', 'Какая максимальная скорость указана для BMW 120 F70 в спецификации июня 2024 года?',
        '226 км/ч.', ['one_accel'], subtype='answerable_control')

    def compare(question, claims, keys, operands=None, difference=None, unit=None, **extra):
        calculations = [] if operands is None else [dict(operation='subtract', operands=operands,
                                                        expected_result=difference, unit=unit)]
        return add('comparison', question, ' '.join(claims), keys,
                   claims=claims, calculations=calculations, subtype=extra.pop('subtype', 'multi_source_comparison'), **extra)

    compare('Сравни высоту без нагрузки BMW 520i Sedan и 520i Touring по их техническим таблицам редакции 11/2020 для Германии. На сколько отличается высота?',
            ['Sedan: 1479 мм; Touring: 1498 мм.', 'Touring выше на 19 мм; размеры учитывают плавник антенны.'],
            ['v2_s520_body', 'v2_t520_body'], [1498, 1479], 19, 'mm')
    compare('Сравни обычный объём багажника BMW 520i Sedan и 520i Touring по техническим таблицам редакции 11/2020 для Германии, без складывания задних сидений.',
            ['Sedan: 530 л; Touring: 560 л.', 'У Touring больше на 30 л.'],
            ['v2_s520_body', 'v2_t520_body'], [560, 530], 30, 'l')
    compare('На сколько масса без нагрузки по DIN у BMW 520i Touring больше массы 520i Sedan по техническим таблицам редакции 11/2020 для Германии? Не используй значения EU.',
            ['По DIN: Sedan 1610 кг, Touring 1715 кг.', 'Touring тяжелее на 105 кг.'],
            ['v2_s520_body', 'v2_t520_body'], [1715, 1610], 105, 'kg')
    compare('Кто быстрее 0–100 км/ч и на сколько: BMW 520i Sedan или 520i Touring по техническим таблицам редакции 11/2020 для Германии?',
            ['Sedan: 7,9 с; Touring: 8,3 с.', 'Sedan быстрее на 0,4 с.'],
            ['v2_s520_performance', 'v2_t520_performance'], [8.3, 7.9], 0.4, 's')
    compare('Сравни приблизительную вместимость топливных баков BMW 120 F70 по спецификации июня 2024 года и BMW 520i Sedan по технической таблице редакции 11/2020 для Германии.',
            ['BMW 120: около 49 л; 520i Sedan: около 68 л.', 'У 520i Sedan больше примерно на 19 л.'],
            ['one_fuel', 'v2_s520_body'], [68, 49], 19, 'l')
    compare('На сколько обычный багажник BMW 520i Sedan по таблице редакции 11/2020 для Германии больше багажника BMW 120 F70 по спецификации июня 2024 года при поднятых сиденьях?',
            ['BMW 120: 300 л; 520i Sedan: 530 л.', 'У 520i Sedan больше на 230 л.'],
            ['one_boot_v2', 'v2_s520_body'], [530, 300], 230, 'l')
    compare('Сравни мощность BMW 530i Sedan по технической таблице редакции 11/2020 для Германии и суммарную мощность BMW 120 F70 по спецификации июня 2024 года; вычисли разницу в кВт.',
            ['530i Sedan: 185 кВт / 252 hp; BMW 120: 125 кВт / 170 hp всей системы.', 'Разница 60 кВт в пользу 530i Sedan.'],
            ['v2_s530_engine', 'one_system'], [185, 125], 60, 'kW')
    compare('Выбери все варианты с мощностью не менее 170 hp и 0–100 не дольше 8,0 с только среди BMW 120 F70 (спецификация 06/2024), 520i Sedan и 520i Touring (обе таблицы 11/2020 для Германии). Объясни исключения.',
            ['BMW 120: 170 hp и 7,8 с — подходит.', '520i Sedan: 184 hp и 7,9 с — подходит.',
             '520i Touring: 184 hp и 8,3 с — не проходит по разгону.'],
            ['one_system', 'one_accel', 'v2_s520_body', 'v2_s520_performance', 'v2_t520_body', 'v2_t520_performance'],
            subtype='constrained_selection')
    compare('Из BMW 120 F70 (спецификация 06/2024), 520i Sedan и 520i Touring (обе таблицы 11/2020 для Германии) выбери самый быстрый 0–100 вариант с обычным багажником строго больше 500 л. Обоснуй выбор.',
            ['BMW 120 имеет 300 л и исключается.', '520i Sedan: 530 л и 7,9 с; 520i Touring: 560 л и 8,3 с.',
             'Выбор — 520i Sedan: оба 520i проходят по багажнику, Sedan быстрее.'],
            ['one_boot_v2', 'v2_s520_body', 'v2_s520_performance', 'v2_t520_body', 'v2_t520_performance'],
            subtype='constrained_selection')

    ambiguous = [
        ('Сколько дверей и мест у BMW 520i по техническим таблицам 11/2020?', ['кузов Sedan или Touring'],
         'Уточните Sedan или Touring: у Sedan 4 двери и 5 мест, у Touring 5 дверей и 5 мест.', ['v2_s520_body', 'v2_t520_body']),
        ('Какова высота BMW 520i без нагрузки по техническим таблицам 11/2020?', ['кузов Sedan или Touring'],
         'Уточните кузов: Sedan 1479 мм, Touring 1498 мм; размеры с плавником антенны.', ['v2_s520_body', 'v2_t520_body']),
        ('Какая масса без нагрузки у BMW 520i в технических таблицах 11/2020?', ['кузов', 'метод DIN или EU'],
         'Уточните кузов и DIN/EU: Sedan 1610/1685 кг, Touring 1715/1790 кг соответственно.', ['v2_s520_body', 'v2_t520_body']),
        ('Какой объём багажника у BMW 520i по техническим таблицам 11/2020?', ['кузов', 'положение сидений для Touring'],
         'Уточните кузов и положение сидений: Sedan 530 л, Touring 560–1700 л.', ['v2_s520_body', 'v2_t520_body']),
    ]
    for question, slots, answer, keys in ambiguous:
        add('clarification', question, answer, keys, behavior='clarify', subtype='underspecified_query',
            missing_slots=slots, clarification_policy=CONDITIONAL_POLICY,
            accepted_actions=['clarify', 'answer'], requires_semantic_behavior_review=True)
    add('clarification', f'Какой тип коробки передач указан у BMW 520i Sedan {edition}?',
        'Восьмиступенчатая Steptronic.', ['v2_s520_performance'], subtype='fully_specified_control')
    add('clarification', 'Скольким другим людям можно передать BMW Digital Key на iPhone по пресс-киту 5-й серии мая 2020 года?',
        'До пяти других людей.', ['v2_five_key'], subtype='fully_specified_control')
    return rows


def main():
    lock = json.loads((ROOT / 'benchmark/dev_lock.json').read_text())
    for name, digest in lock['sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Original pilot/corpus changed: ' + name)
    pages = {r['page_id']: r for r in map(json.loads,
             (ROOT / 'data/processed/pages.jsonl').read_text().splitlines())}
    original_evidence = json.loads((ROOT / 'benchmark/evidence.json').read_text())
    evidence = {key: source_evidence(pages, key, item['page_id'], *item['anchors'])
                for key, item in original_evidence.items()}
    evidence['one_boot_v2'] = source_evidence(pages, 'one_boot_v2', 'bmw_1_2024_01:p1', '300 - 1135')
    evidence['three_display_alt_v2'] = source_evidence(pages, 'three_display_alt_v2', 'bmw_3_2022_01:p16',
                                                     'A 12.3-inch information display', '14.9 inches')
    evidence['gran_os_intro_v2'] = source_evidence(pages, 'gran_os_intro_v2', 'bmw_2_gran_2024_html:p1',
                                                 'BMW Operating System 9')
    originals = [json.loads(line) for name in DATASETS
                 for line in (ROOT / 'benchmark' / (name + '.jsonl')).read_text().splitlines()]
    review_notes = json.loads((ROOT / 'benchmark/v2_authoring/pilot_review_notes.json').read_text())
    if set(review_notes) != {r['id'] for r in originals}:
        raise ValueError('Every original question needs an explicit review note.')
    rows = []
    for original in originals:
        row = copy.deepcopy(original)
        row['origin'] = 'pilot-v1'
        row['fact_keys'] = row['evidence_ids'] or [row['leakage_group']]
        families = {family(evidence[key]['doc_id']) for key in row['evidence_ids']}
        if families & TEST_FAMILIES and families - TEST_FAMILIES:
            raise ValueError('Cross-split comparison: ' + row['id'])
        row['split'] = 'test' if families and families <= TEST_FAMILIES else 'dev'
        if row['id'] in {'CLA-005', 'HAL-006', 'HAL-008'}:
            row['split'] = 'test'
        if row['id'] in lock['dev_ids']:
            if row['split'] != 'dev':
                raise ValueError('Previously used question cannot become test: ' + row['id'])
        if row['id'] == 'RET-010':
            row['evidence_ids'].append('three_display_alt_v2')
        if row['id'] == 'RET-020':
            row['evidence_ids'].append('gran_os_intro_v2')
        if row['expected_behavior'] == 'clarify':
            row.update(clarification_policy=CONDITIONAL_POLICY, accepted_actions=['clarify', 'answer'],
                       requires_semantic_behavior_review=True)
        if row['id'] == 'CLA-011':
            row['required_claims'] = ['Уточнить версию либо явно привязать 170 hp системы и 156 hp ДВС к F70 июня 2024 года; не выбирать одно число без различения показателей.']
        if row['id'] == 'COM-018':
            row['required_claims'] = ['Выбрать только M240i xDrive Coupé: 374 hp, 4,3 с.',
                                      'Исключить 220i по мощности 184 hp.',
                                      'Исключить M440i: 374 hp, но ровно 4,5 с не проходит строгий порог.']
        row['gold_page_ids'] = sorted({evidence[key]['page_id'] for key in row['evidence_ids']})
        row['review_note'] = review_notes[row['id']]
        rows.append(row)
    rows.extend(new_questions(pages, evidence))
    for row in rows:
        row['source_families'] = sorted({family(evidence[key]['doc_id']) for key in row['evidence_ids']})
        row.setdefault('accepted_actions', [row['expected_behavior']])
        row.setdefault('requires_semantic_behavior_review', False)
        row['gold_complete'] = False
        row['benchmark_version'] = 'bmw-qa-v2'
        row['reviewer'] = 'Codex; no independent double annotation'
        row.setdefault('review_note', 'Новый пример: формулировка и эталон сверены с контекстом указанных страниц/ограничениями корпуса; независимой разметки нет.')
        if row['dataset'] == 'retrieval':
            row['relevance_policy'] = 'Known positive pages in the requested document/version; not exhaustive corpus relevance.'
    counts = {split: dict(Counter(r['dataset'] for r in rows if r['split'] == split)) for split in ('dev', 'test')}
    if counts['test'] != {name: 10 for name in DATASETS}:
        raise ValueError(('Unexpected test coverage', counts))
    outputs = {}
    for split in ('dev', 'test'):
        for name in DATASETS:
            selected = [r for r in rows if r['split'] == split and r['dataset'] == name]
            outputs[f'{split}/{name}.jsonl'] = ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in selected)
    outputs['evidence.json'] = encode(evidence)
    review = {r['id']: dict(split=r['split'], origin=r['origin'], note=r['review_note'],
              checked_page_ids=r['gold_page_ids'], source_families=r['source_families'],
              visual_page_ids=sorted(set(r['gold_page_ids']) & VISUAL_PAGES),
              behavior_requires_content_review=r['requires_semantic_behavior_review']) for r in rows}
    outputs['review.json'] = encode(review)
    # Hashes describe the immutable data files; human documentation may be corrected separately.
    file_hashes = {name: hashlib.sha256(text.encode()).hexdigest() for name, text in outputs.items()}
    manifest = dict(version='bmw-qa-v2', created_on='2026-12-08', counts=counts,
                    total=len(rows), original_pilot_examples=len(originals), new_examples=len(rows)-len(originals),
                    test_status='frozen_before_model_runs; not_yet_evaluated',
                    test_source_families=sorted(TEST_FAMILIES),
                    dev_lock_sha256=sha(ROOT / 'benchmark/dev_lock.json'),
                    corpus_sha256={k: v for k, v in lock['sha256'].items() if k.startswith('data/')},
                    pilot_sha256={k: v for k, v in lock['sha256'].items() if k.startswith('benchmark/')},
                    files_sha256=file_hashes,
                    authoring_sha256={str(p.relative_to(ROOT)): sha(p) for p in
                        [Path(__file__).resolve(), ROOT / 'benchmark/v2_authoring/pilot_review_notes.json']},
                    review='Codex source-text review, 13 PDF pages visually checked; not independently double-annotated',
                    split_policy='Related questions stay together by source publication family and shared evidence/facts; 65 previously pinned dev IDs never move to test. Explicit no-evidence cases reviewed by meaning.',
                    limitations=['Test covers series 1 and 5, not all five series.',
                                 'Ten examples per task; facts are correlated within three source families. Do not treat 50 rows as 50 independent observations.',
                                 'All source documents remain available to RAG retrieval. Only questions, gold and evaluation annotations are hidden from answer generation.',
                                 'Known positive relevance labels are incomplete; use Hit@k, not exhaustive Recall.',
                                 'Date of source article can differ from attached PDF edition; 5 Series technical tables are printed 11/2020.',
                                 'Authoring agents can inspect test gold; response-driven tuning must use dev only. No test model responses have been used.'])
    outputs['manifest.json'] = encode(manifest)
    for name, text in outputs.items():
        freeze(OUT / name, text)
    print(encode({k: manifest[k] for k in ('counts', 'total', 'new_examples', 'test_status')}))


if __name__ == '__main__':
    main()
