"""Freeze a diagnostic dev sample and its document-connected questions. No model calls."""
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.frozen_inputs import resolve_frozen

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ('factual', 'retrieval', 'hallucination', 'comparison', 'clarification')
PILOT_IDS = ('FAC-005', 'FAC-015', 'RET-010', 'RET-018', 'HAL-009',
             'HAL-011', 'COM-002', 'COM-018', 'CLA-002', 'CLA-014')
REASONS = (
    'Мощность и момент; однозначный факт по 2-й серии.',
    'Уже использованный при разработке факт о 430i Gran Coupé.',
    'Поиск оснащения 3-й серии в конкретном обновлении.',
    'Поиск устройства сидений 5-й серии.',
    'Отсутствующий гарантированный зимний пробег; нельзя подменять WLTP.',
    'Ложная предпосылка о числе цилиндров; требуется исправление.',
    'Сравнение кузовов и годов с вычислением разницы мощности.',
    'Подбор по нескольким условиям и строгому порогу разгона.',
    'Неоднозначный кузов и привод; требуется уточнение.',
    'Однозначный контроль: дополнительное уточнение не требуется.',
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    rows = [json.loads(line) for name in DATASETS
            for line in (ROOT / 'benchmark' / (name + '.jsonl')).read_text().splitlines()]
    by_id = {r['id']: r for r in rows}
    parent = {r['id']: r['id'] for r in rows}

    def find(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    seen = {}
    for row in rows:
        keys = [('document', p.split(':p')[0]) for p in row['gold_page_ids']]
        keys += [('fact', e) for e in row['evidence_ids']]
        keys += [('group', g) for g in row['leakage_group'].split('+')]
        for key in keys:
            if key in seen:
                parent[find(row['id'])] = find(seen[key])
            else:
                seen[key] = row['id']
    # The original smoke answer used both the long press kit and specifications.
    smoke_docs = {'bmw_4_gran_2021_01', 'bmw_4_gran_2021_02'}
    seeds = set(PILOT_IDS) | {r['id'] for r in rows if any(
        p.split(':p')[0] in smoke_docs for p in r['gold_page_ids'])}
    dev_components = {find(key) for key in seeds}
    dev_ids = sorted(r['id'] for r in rows if find(r['id']) in dev_components)
    groups = defaultdict(list)
    for row in rows:
        groups[find(row['id'])].append(row['id'])
    pilot = [dict(by_id[key], split='dev', selection_reason=reason)
             for key, reason in zip(PILOT_IDS, REASONS)]
    assert Counter(r['dataset'] for r in pilot) == {name: 2 for name in DATASETS}
    out = ROOT / 'experiments' / 'pilot_vector_v1'
    out.mkdir(parents=True, exist_ok=True)
    files = ['benchmark/' + name + '.jsonl' for name in DATASETS]
    files += ['benchmark/evidence.json', 'benchmark/EVALUATION.md',
              'data/registry.json', 'data/processed/pages.jsonl', 'data/processed/chunks.jsonl']
    payload = {
        'version': 'dev-lock-v1', 'created_on': '2026-12-07',
        'pilot_ids': list(PILOT_IDS), 'dev_ids': dev_ids,
        'unassigned_ids': sorted(set(by_id) - set(dev_ids)),
        'test_ids': [], 'test_status': 'not_created',
        'policy': 'Transitive closure of shared gold documents, evidence IDs and leakage groups; prior smoke documents pinned to dev. Unassigned is not held-out test. Semantic review still required.',
        'component_sizes': sorted((len(g) for g in groups.values()), reverse=True),
        'dev_counts': dict(Counter(by_id[key]['dataset'] for key in dev_ids)),
        'unassigned_counts': dict(Counter(r['dataset'] for r in rows if r['id'] not in dev_ids)),
        'sha256': {name: sha(resolve_frozen(ROOT,name,json.loads((ROOT/'benchmark/dev_lock.json').read_text())['sha256'][name])) if (ROOT/'benchmark/dev_lock.json').exists() else sha(ROOT/name) for name in files},
        'limitation': 'Diagnostic sample, intentionally includes linked facts. No independent quality estimate; series 1 is reserved outside this pilot. Original pilot JSONL stays unchanged; this manifest is an overlay.'}
    outputs = {out / 'selection.jsonl': ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in pilot),
               ROOT / 'benchmark' / 'dev_lock.json': json.dumps(payload, ensure_ascii=False, indent=2) + '\n'}
    for path, content in outputs.items():
        if path.exists() and path.read_text() != content:
            raise ValueError('Frozen selection differs; create a new version instead: ' + str(path))
        path.write_text(content)
    print(json.dumps({k: payload[k] for k in ('pilot_ids', 'dev_counts', 'unassigned_counts', 'test_status')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
