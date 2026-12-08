"""Freeze explicitly listed final configurations before test. GET requests only."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bmw_qa.config import Config
from bmw_qa.ollama_client import OllamaClient
from evaluation.runner import BENCHMARKS, benchmark_directory, load_rows, save, sha
from run_evaluation import implementation_hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--benchmark', choices=BENCHMARKS, default='v2')
    parser.add_argument('--system', action='append', required=True,
                        help='Registered system=config path; currently rag_vector_v1=configs/rag_vector.json')
    parser.add_argument('--output', required=True, help='New JSON lock path within configs/')
    args = parser.parse_args()
    directory = benchmark_directory(ROOT, args.benchmark)
    load_rows(ROOT, 'test', args.benchmark)
    systems = []
    for item in args.system:
        name, config_name = item.split('=', 1)
        if name not in {'rag_vector_v1', 'rag_vector_v2'}:
            parser.error('System is not implemented/registered: ' + name)
        config_path = ROOT / config_name
        config = Config.load(config_path)
        client = OllamaClient(config)
        systems.append({'system_id': name, 'config_sha256': sha(config_path),
                        'implementation_sha256': implementation_hashes(),
                        'models': {'answer': client.require_model(config.answer_model)['digest'],
                                   'embedding': client.require_model(config.embedding_model)['digest']}})
    if len({s['system_id'] for s in systems}) != len(systems):
        parser.error('Each system ID must be unique')
    output = (ROOT / args.output).resolve()
    output.relative_to(ROOT / 'configs')
    if output.exists():
        parser.error('Lock already exists; choose a new version/path')
    save(output, {'benchmark': args.benchmark,
                  'benchmark_manifest_sha256': sha(directory / 'manifest.json'),
                  'protocol_sha256': sha(directory / 'protocol.json'),
                  'systems': systems})
    print('Frozen systems:', ', '.join(s['system_id'] for s in systems))


if __name__ == '__main__':
    main()
