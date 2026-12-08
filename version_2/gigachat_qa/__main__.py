"""Explicit commands for API checks, local indexing, retrieval and GigaChat answers."""
import argparse
import json
import sys
import time
from pathlib import Path
from datetime import datetime, timezone

from .client import ApiError, Client, VERSION_ROOT


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['status', 'smoke', 'build-index', 'search', 'ask'])
    parser.add_argument('--model', default=None)
    parser.add_argument('--profile', choices=['dense', 'hybrid', 'hierarchical'], default=None)
    parser.add_argument('--question')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        if args.command in {'build-index', 'search', 'ask'}:
            from .rag import config, build_index, retrieve, ask, write_json
            from .local_embeddings import LocalEmbedder
            cfg = config(args.profile)
            if args.model:
                cfg['generation_model'] = args.model
            embedder = LocalEmbedder(cfg)
            if args.command == 'build-index':
                report = build_index(embedder, cfg)
            else:
                if not args.question:
                    raise ValueError('--question is required.')
                if args.command == 'search':
                    hits, manifest, steps = retrieve(embedder, args.question, cfg)
                    report = {'question': args.question, 'system_id': cfg['system_id'],
                              'hits': hits, 'index': manifest, 'retrieval_steps': steps}
                else:
                    report = ask(Client(), embedder, args.question, cfg)
            if args.output:
                write_json(args.output, report)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0
        client = Client()
        models = client.models()
        names = [m['id'] for m in models if isinstance(m, dict) and isinstance(m.get('id'), str)]
        report = {'checked_at': datetime.now(timezone.utc).isoformat(),
                  'oauth_ok': True, 'api_url': 'https://api.giga.chat/v1',
                  'scope': client.scope, 'models': names,
                  'tls_verification': True, 'local_models_started': False}
        if args.command == 'smoke':
            # Prefer the inexpensive Lite model for a connectivity check; choose only an advertised ID.
            chosen = args.model or next((m for m in ['GigaChat-2', 'GigaChat', 'GigaChat-3-Ultra'] if m in names), None)
            if chosen not in names:
                raise ApiError('Requested/default model is not in the account model list; choose --model from status.')
            started = time.monotonic()
            raw = client.chat(chosen, [{'role': 'user', 'content': 'Сколько будет 2 + 2? Ответь только числом.'}], max_tokens=32)
            choices = raw.get('choices', [])
            if not choices or choices[0].get('finish_reason') != 'stop':
                raise ApiError('Generation did not finish normally.')
            answer = choices[0].get('message', {}).get('content')
            if not isinstance(answer, str) or not answer.strip():
                raise ApiError('Model returned an empty answer.')
            report.update(model=chosen, response_model=raw.get('model'), answer=answer,
                          answer_correct=answer.strip().rstrip('.') == '4',
                          elapsed_seconds=time.monotonic()-started, usage=raw.get('usage'),
                          finish_reason=choices[0].get('finish_reason'))
        target = VERSION_ROOT / 'results' / (args.command + '.json')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if args.command == 'smoke' and not report['answer_correct']:
            return 1
    except (ApiError, OSError, ValueError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


def main():
    from .runtime import exclusive_run
    try:
        with exclusive_run():
            return run()
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
