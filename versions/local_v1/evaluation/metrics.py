"""Metrics distinguish source retrieval, context coverage and reviewed answer quality."""
import math
import statistics
from collections import Counter


def retrieval_metrics(hits, context_chunk_ids, gold_page_ids):
    pages = list(dict.fromkeys(hit['chunk']['page_id'] for hit in hits))
    gold = set(gold_page_ids)
    context = {chunk.rsplit(':c', 1)[0] for chunk in context_chunk_ids}
    first = next((i + 1 for i, page in enumerate(pages[:5]) if page in gold), None)
    return {**{'hit@' + str(k): int(bool(set(pages[:k]) & gold)) for k in (1, 3, 5)},
            'mrr@5': 1 / first if first else 0,
            'context_hit': int(bool(context & gold)),
            'known_pages_in_context_fraction': len(context & gold) / len(gold) if gold else None}


def valid_review(review):
    """A matching action or citation ID is never sufficient semantic evidence."""
    return (isinstance(review, dict) and type(review.get('score')) is int and review['score'] in (0, 1, 2)
            and isinstance(review.get('behavior_correct'), bool)
            and isinstance(review.get('has_unsupported_claims'), bool)
            and review.get('all_claims_checked') is True
            and review.get('needs_review') is False
            and isinstance(review.get('reason'), str) and bool(review['reason'].strip())
            and isinstance(review.get('reviewer'), str) and bool(review['reviewer'].strip())
            and (review['score'] == 0 or review['has_unsupported_claims'] is False)
            and (review['score'] != 2 or review['behavior_correct'] is True))


def summarize(rows, records, reviews):
    by_id = {r['id']: r for r in records}
    if len(by_id) != len(records):
        raise ValueError('Duplicate result IDs')
    reports = {}
    for dataset in dict.fromkeys(r['dataset'] for r in rows):
        group = [r for r in rows if r['dataset'] == dataset]
        ran = [by_id[r['id']] for r in group if r['id'] in by_id]
        successful = [r for r in ran if r['status'] == 'ok']
        failed = [r for r in ran if r['status'] == 'error']
        reviewed = [(row, reviews[row['id']]) for row in group if row['id'] in by_id
                    and by_id[row['id']]['status'] == 'ok' and valid_review(reviews.get(row['id']))]
        complete_run = len(ran) == len(group)
        complete_review = complete_run and len(reviewed) == len(successful)
        times = [r['elapsed_seconds'] for r in ran]
        report = {'expected_count': len(group), 'executed_count': len(ran),
                  'execution_errors': len(failed), 'reviewed_successful_count': len(reviewed),
                  'run_complete': complete_run, 'semantic_review_complete': complete_review,
                  'mean_seconds': statistics.mean(times) if times else None,
                  'median_seconds': statistics.median(times) if times else None,
                  'fully_correct_rate': None, 'mean_score': None,
                  'behavior_accuracy': None, 'macro_behavior_accuracy': None,
                  'unsupported_answer_rate': None, 'false_refusal_rate': None,
                  'citation_supported_rate': None, 'numeric_value_accuracy': None}
        # Execution failures count as zero in end-to-end quality, never disappear from denominators.
        if complete_review:
            report['fully_correct_rate'] = sum(v['score'] == 2 for _, v in reviewed) / len(group)
            report['mean_score'] = sum(v['score'] for _, v in reviewed) / len(group)
            report['behavior_accuracy'] = sum(v['behavior_correct'] for _, v in reviewed) / len(group)
            behaviors = Counter(r['expected_behavior'] for r in group)
            report['macro_behavior_accuracy'] = statistics.mean(
                sum(v['behavior_correct'] for r, v in reviewed if r['expected_behavior'] == behavior) / count
                for behavior, count in behaviors.items())
            # Unsupported claim rate is conditional on successful answers, with execution error rate separate.
            report['unsupported_answer_rate'] = (sum(v['has_unsupported_claims'] for _, v in reviewed)
                                                 / len(successful) if successful else None)
            controls = [r for r in group if r['expected_behavior'] == 'answer']
            report['false_refusal_rate'] = (sum(by_id[r['id']].get('result', {}).get('action') == 'abstain'
                                               for r in controls) / len(controls) if controls else None)
            citation_results = [v['citations_supported'] for _, v in reviewed
                                if isinstance(v.get('citations_supported'), bool)]
            report['citation_review_count'] = len(citation_results)
            report['citation_supported_rate'] = (sum(citation_results) / len(citation_results) if citation_results else None)
            value_checks = []
            expected_value_count = sum(len(row.get('expected_values', {})) for row in group)
            value_checks.extend(False for row in group if by_id[row['id']]['status'] == 'error'
                                for _ in row.get('expected_values', {}))
            for row, review in reviewed:
                for key, expected in row.get('expected_values', {}).items():
                    if key not in review.get('extracted_values', {}):
                        continue
                    actual = review['extracted_values'][key]
                    # The reviewer must normalize units and attach the correct semantic key first.
                    if isinstance(expected, (int, float)):
                        correct = isinstance(actual, (int, float)) and not isinstance(actual, bool) and math.isclose(actual, expected, rel_tol=0, abs_tol=1e-6)
                    else:
                        correct = actual == expected
                    value_checks.append(correct)
            report['numeric_review_count'] = len(value_checks)
            report['numeric_expected_count'] = expected_value_count
            if expected_value_count and len(value_checks) == expected_value_count:
                report['numeric_value_accuracy'] = sum(value_checks) / len(value_checks)
        if dataset == 'retrieval':
            values = []
            for row in group:
                record = by_id.get(row['id'])
                if record is None:
                    continue
                result = record.get('result') or {}
                trace = record.get('trace') or {}
                values.append(retrieval_metrics(result.get('retrieval', trace.get('retrieval', [])),
                              result.get('context_chunk_ids', trace.get('context_chunk_ids', [])), row['gold_page_ids']))
            report['retrieval_scored_count'] = len(values)
            report['retrieval'] = ({key: statistics.mean(v[key] for v in values) for key in values[0]}
                                   if complete_run and values else None)
        reports[dataset] = report
    return reports
