"""Validate corpus integrity and report quality limits; not an assistant benchmark."""
import collections
import hashlib
import json
from datetime import date
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main():
    registry=json.loads((ROOT/'data/registry.json').read_text())
    manifest=json.loads((ROOT/'data/manifest.json').read_text())
    stats=json.loads((ROOT/'data/processed/stats.json').read_text())
    pages=load_jsonl(ROOT/'data/processed/pages.jsonl')
    chunks=load_jsonl(ROOT/'data/processed/chunks.jsonl')
    page_map={p['page_id']:p for p in pages}
    checks=[]
    def check(label,condition):
        checks.append({'check':label,'passed':bool(condition)})
    check('Все источники успешно разобраны',all('error' not in s for s in manifest))
    check('В корпусе более 500 страниц PDF',stats['pdf_pages']>500)
    check('Представлены серии 1–5',set(x for d in registry for x in d['series'])=={1,2,3,4,5})
    check('Даты публикаций входят в целевой период',all(date(2018,1,1)<=date.fromisoformat(d['publication_date'])<=date(2026,12,2) for d in registry))
    check('Все файлы существуют, имеют PDF-сигнатуру и совпадают по SHA-256',all(
        (ROOT/d['path']).read_bytes().startswith(b'%PDF-') and
        hashlib.sha256((ROOT/d['path']).read_bytes()).hexdigest()==d['sha256'] for d in registry))
    check('Нет дубликатов файлов в принятом корпусе',len({d['sha256'] for d in registry})==len(registry))
    check('Количество страниц соответствует реестру',len(pages)==sum(d['pages'] for d in registry)==stats['pdf_pages'])
    check('ID страниц уникальны',len(page_map)==len(pages))
    check('Все страницы каждого документа представлены ровно один раз',all(
        sorted(p['pdf_page'] for p in pages if p['doc_id']==d['doc_id'])==list(range(1,d['pages']+1)) for d in registry))
    check('ID фрагментов уникальны',len({c['chunk_id'] for c in chunks})==len(chunks))
    check('Фрагменты точно соответствуют родительским страницам',all(
        c['parent_id'] in page_map and c['text']==page_map[c['parent_id']]['text'][c['char_start']:c['char_end']]
        for c in chunks))
    check('Непроверенные OCR-таблицы исключены из основного поискового набора',all(
        c['retrieval_eligible'] and not(c['is_table'] and c['extraction_method']=='apple_vision_ocr') for c in chunks))
    check('Непустые страницы поискового набора превышают 500',stats['retrieval_eligible_pages']>500)
    # These are extraction smoke checks against visually reviewed source pages.
    probes=[('bmw_3_2018_01:p2',['BMW 320i','135 kW/184 hp','300 Nm']),
            ('bmw_1_2024_01:p1',['BMW 120','125 / 170','280'])]
    for pid,terms in probes:
        check('Выборочная сверка извлечения '+pid,pid in page_map and all(t in page_map[pid]['text'] for t in terms))
    check('Все серии представлены в основном поисковом наборе',set(x for c in chunks for x in c['series'])=={1,2,3,4,5})
    payload={'checks':checks,'all_passed':all(c['passed'] for c in checks),'stats':stats}
    (ROOT/'data/processed/audit.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
    held=collections.Counter(p['doc_id'] for p in pages if not p['retrieval_eligible'])
    low=[p for p in pages if p['nonspace_chars']<100]
    errors=sum(len(s.get('download_errors',[])) for s in manifest)
    lines=['# Качество и готовность данных','', 'Проверка: 2 декабря 2026 года. Это проверка корпуса, не бенчмарк ассистента.', '',
           '## Итоговые показатели','',
           '| Показатель | Значение |','| --- | ---: |',
           f"| Документов в корпусе | {stats['documents']} |",
           f"| Всего страниц PDF | {stats['pdf_pages']} |",
           f"| Страниц оригинальных PDF BMW | {stats['official_pdf_pages']} |",
           f"| Страниц PDF из HTML, включённых в корпус | {stats['html_converted_pdf_pages']} |",
           f"| Страниц с минимум 100 непробельными символами | {stats['pages_with_100_chars']} |",
           f"| Страниц с минимум 500 непробельными символами | {stats['pages_with_500_chars']} |",
           f"| Страниц после локального OCR | {stats['ocr_pages']} |",
           f"| OCR-страниц таблиц, отложенных до проверки | {stats['ocr_table_pages_held_out']} |",
           f"| Страниц с текстом в основном поисковом наборе | {stats['retrieval_eligible_pages']} |",
           f"| Фрагментов в основном поисковом наборе | {stats['chunks']} |",
           '', 'Порог символов показывает наполненность, но не гарантирует фактологическую точность. Страницы с оглавлениями и сносками входят в документ; число страниц не равно количеству независимых фактов.',
           '', '## Автоматические проверки','']
    for c in checks:lines.append(('- [x] ' if c['passed'] else '- [ ] ')+c['check'])
    lines+=['','## Выборочная визуальная проверка','',
            '- Проверены внешний вид созданного из HTML PDF 4-й серии (2024), исходный текст характеристик 3-й серии (2018), таблица спецификаций 1-й серии (2024), сканированные оглавление и основной текст 1-й серии, таблица 3-й серии (2022) и страница диаграммы двигателя.',
            '- На проверенной странице характеристик 320i сохранены мощность 135 кВт / 184 hp и момент 300 Нм. На проверенной странице BMW 120 сохранены системная мощность 125 кВт / 170 hp и момент 280 Нм.',
            '- Это выборочная проверка извлечения; все факты всех страниц вручную не проверены.',
            '', '## OCR и таблицы','',
            'Для пяти PDF без текстового слоя выполнено локальное распознавание Apple Vision. Сохранены координаты и уверенность каждого текстового региона. Повышенное разрешение улучшает чтение, но не исключает ошибок: встречаются искажения единиц, римских обозначений передач и частей строк. Уверенность OCR не является вероятностью правильности факта.',
            '', 'Следующие OCR-страницы сохранены в pages.jsonl и текстовых файлах, но не подаются в основной поиск до проверки таблиц:','']
    lines+=['- `'+doc+'`: '+str(count)+' страниц.' for doc,count in sorted(held.items())]
    lines+=['','Текстовые PDF со спецификациями сохраняют расположение строк через `pdftotext -layout`; это не полноценная семантическая разметка таблиц. Перед включением числового вопроса в бенчмарк нужно сверить заголовок модели, строку, единицы и сноски с изображением страницы.',
            '', '## Страницы без извлечённого текста','']
    lines+=['- `'+p['page_id']+'`.' for p in low]
    lines+=['','Эти четыре страницы относятся к графикам мощности/момента в спецификациях 3-й серии 2018 года. Они сохранены в исходном PDF, но не используются как текстовые фрагменты. Числа по кривым автоматически не считывались.',
            '', '## Сбор и дубликаты','',
            f"Не загружено дополнительных вложений: {errors}. Причины сохранены в manifest; файлы не входят в объём корпуса. Доступный HTML используется там, где длинный PDF отсутствует. Для заданного объёма и покрытия эти вложения не обязательны.",
            'Сохранены альтернативные HTML-PDF; если имеется длинный оригинальный PDF, альтернативная версия не индексируется и её страницы не прибавляются к объёму. Точные дубликаты файлов и страниц проверены. Семантически близкие утверждения в разных документах могут повторяться; это нормально для версий и спецификаций.',
            '', '## Границы готовности','',
            'Базовый корпус собран и подготовлен для проектирования поиска и бенчмарка. Все пять серий представлены в основном наборе, а исходные документы доступны для проверки. При дальнейшей работе достаточно использовать основной набор и сверять факты для эталонов; отложенные OCR-таблицы являются дополнительным материалом, а не обязательной частью текущего поиска.',
            'Ограничения по поколениям, годам и эксплуатации описаны в DOMAIN.md. Полного покрытия всех моделей до 2026 года нет. Модели, ассистенты и бенчмарк на этом этапе не запускались.']
    (ROOT/'docs/DATA_QUALITY.md').write_text('\n'.join(lines)+'\n')
    for c in checks:print(('PASS ' if c['passed'] else 'FAIL ')+c['check'])
    if not payload['all_passed']:raise SystemExit(1)


if __name__=='__main__':main()
