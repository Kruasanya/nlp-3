"""Summarize saved diagnostic responses and source-reviewed judgments; no LLM judge."""
import hashlib
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def retrieval_metrics(result, relevant):
    pages = list(dict.fromkeys(h['chunk']['page_id'] for h in result['retrieval']))
    ranks = [i + 1 for i, page in enumerate(pages[:5]) if page in relevant]
    return {**{'hit@' + str(k): int(any(p in relevant for p in pages[:k])) for k in (1, 3, 5)},
            'mrr@5': 1 / min(ranks) if ranks else 0,
            'context_hit': int(any(c.rsplit(':c', 1)[0] in relevant for c in result['context_chunk_ids']))}


def main():
    folder = ROOT / 'experiments/pilot_vector_v1'
    selection = [json.loads(line) for line in (folder / 'selection.jsonl').read_text().splitlines()]
    reviews = json.loads((folder / 'review.json').read_text())
    additions = json.loads((folder / 'relevance_additions.json').read_text())
    pages = {p['page_id']: p for p in map(json.loads,
             (ROOT / 'data/processed/pages.jsonl').read_text().splitlines())}
    for annotation in additions:
        assert annotation['quote'] in pages[annotation['page_id']]['text']
    answers = []
    retrieval = []
    for row in selection:
        path = ROOT / 'results/pilot_vector_v1' / (row['id'] + '.json')
        raw = json.loads(path.read_text())
        review = reviews[row['id']]
        assert raw['status'] == 'ok' and review['result_sha256'] == sha(path)
        assert all(page in pages for page in review['checked_page_ids'])
        result = raw['result']
        answers.append({'id': row['id'], 'dataset': row['dataset'],
                        'action': result['action'], 'expected_behavior': row['expected_behavior'],
                        'behavior_correct': result['action'] == row['expected_behavior'],
                        'score': review['score'], 'elapsed_seconds': raw['elapsed_seconds'],
                        'answer': result['answer'], 'review': review})
        if row['dataset'] == 'retrieval':
            original = set(row['gold_page_ids'])
            augmented = original | {a['page_id'] for a in additions if a['id'] == row['id']}
            retrieval.append({'id': row['id'], 'original': retrieval_metrics(result, original),
                              'source_reviewed': retrieval_metrics(result, augmented)})
    times = [r['elapsed_seconds'] for r in answers]
    payload = {'purpose': 'diagnostic_dev_only', 'independent_test': False,
               'reviewer': 'Codex source review; not independently double-annotated',
               'count': len(answers), 'fully_correct': sum(r['score'] == 2 for r in answers),
               'partially_correct': sum(r['score'] == 1 for r in answers),
               'failed': sum(r['score'] == 0 for r in answers),
               'behavior_correct': sum(r['behavior_correct'] for r in answers),
               'mean_score': statistics.mean(r['score'] for r in answers),
               'mean_seconds': statistics.mean(times), 'median_seconds': statistics.median(times),
               'min_seconds': min(times), 'max_seconds': max(times), 'sum_seconds': sum(times),
               'retrieval': retrieval, 'answers': answers,
               'inputs_sha256': {str(p.relative_to(ROOT)): sha(p) for p in
                                 [folder / 'selection.jsonl', folder / 'review.json',
                                  folder / 'relevance_additions.json', ROOT / 'results/pilot_vector_v1/manifest.json']}}
    (folder / 'summary.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: payload[k] for k in ('count', 'fully_correct', 'partially_correct',
          'failed', 'behavior_correct', 'mean_score', 'mean_seconds', 'median_seconds', 'sum_seconds', 'retrieval')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
