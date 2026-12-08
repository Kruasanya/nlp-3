#!/usr/bin/env python3
"""Generate independent baselines and technical reports; automatic judging is opt-in and gated."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def calibration_valid(directory):
    """Never treat failed/stale calibration as permission to publish automated quality."""
    try:
        path=Path(directory)
        if not path.is_absolute():path=ROOT/path
        path.resolve().relative_to(ROOT/'results')
        result=json.loads((path/'calibration.json').read_text());run=json.loads((path/'run.json').read_text())
        if result.get('passed') is not True or run.get('mode')!='calibration' or len(result.get('controls',[]))!=7:return False
        import hashlib
        digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        for name,expected in run['implementation_sha256'].items():
            if digest(ROOT/name)!=expected:return False
        for c in result['controls']:
            if c.get('matches') is not True or c['actual_overall_score']!=c['expected_overall_score']:return False
            source=ROOT/'results/three_rag_auto/dev131_v9'/c['system']/'records'/(c['id']+'.json')
            if digest(source)!=c['record_sha256']:return False
        return True
    except (OSError,ValueError,KeyError,TypeError):return False


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dry-run',action='store_true',help='No API calls or generated run files.')
    p.add_argument('--retry-errors',action='store_true')
    p.add_argument('--judge',action='store_true',help='Opt in to automatic judging only after valid current calibration.')
    p.add_argument('--calibration-output',default='results/judge_v2/calibration_v3')
    p.add_argument('--judge-output',default='results/judge_v2/dev131_v3')
    args=p.parse_args()
    # Generation is independent of the judge. A failed calibration never blocks these two models.
    command=[sys.executable,'scripts/evaluate_baselines.py']
    if args.dry_run:command.append('--dry-run')
    if args.retry_errors:command.append('--retry-errors')
    print('STEP 1/2: '+' '.join(command),flush=True)
    generation_status=subprocess.run(command,cwd=ROOT).returncode
    print('STEP 2/2: technical comparison and review queue (no API)',flush=True)
    report=[sys.executable,'scripts/build_dev_review.py']
    if args.dry_run:report.append('--dry-run')
    report_status=subprocess.run(report,cwd=ROOT).returncode
    if generation_status not in (0,1):return generation_status
    if report_status:return report_status
    if args.judge:
        if not calibration_valid(args.calibration_output):
            print('Automatic judging blocked: calibration failed, missing or stale. Baseline answers and technical report are preserved.',file=sys.stderr)
            return 2
        command=[sys.executable,'scripts/judge_answers_v2.py','--output',args.judge_output]
        if args.dry_run:command.append('--dry-run')
        if args.retry_errors:command.append('--retry-errors')
        return subprocess.run(command,cwd=ROOT).returncode
    print('Dry run complete; no API calls.' if args.dry_run else
        'Generation/report completed: results/comparison_dev_v1/REPORT.md. Semantic quality remains unverified; judge was not called.',flush=True)
    return generation_status


if __name__=='__main__':raise SystemExit(main())
