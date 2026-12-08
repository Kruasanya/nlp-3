import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gigachat_qa import rag


class FakeEmbedder:
    def __init__(self, fail_on=None):
        self.calls = 0
        self.fail_on = fail_on

    def embeddings(self, model, texts):
        self.calls += 1
        if self.calls == self.fail_on:
            raise RuntimeError('interrupted')
        return {'model': 'test-revision', 'data': [
            {'index': i, 'embedding': [1, i + 1, 0]} for i in reversed(range(len(texts)))]}


class RagTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.patch = patch.object(rag, 'VERSION_ROOT', self.root)
        self.patch.start()
        self.cfg = {'shared_corpus': 'chunks.jsonl', 'embedding_provider': 'local_onnx_cpu',
                    'embedding_model': 'test', 'embedding_model_revision': 'test-revision',
                    'embedding_files_sha256': {}, 'embedding_max_tokens': 256,
                    'embedding_overlap_tokens': 32, 'embedding_batch_size': 2,
                    'index_dir': 'index', 'top_k': 2, 'generation_model': 'test-chat',
                    'context_max_bytes': 10000, 'answer_max_tokens': 128}
        self.rows = [{'chunk_id': f'p{i}:c0', 'page_id': f'p{i}', 'text': f'evidence {i}',
                      'title': 'BMW', 'series': [4], 'generation': ['G26'], 'publication_date': '2021',
                      'source_url': 'https://example.com', 'pdf_path': 'test.pdf', 'pdf_page': i+1,
                      'retrieval_eligible': True} for i in range(3)]
        self.write_corpus()

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def write_corpus(self):
        (self.root / 'chunks.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in self.rows))

    def test_out_of_order_embeddings_and_invalid_vectors(self):
        matrix, _ = rag.decode_embeddings(FakeEmbedder().embeddings('test', ['a','b']), 2)
        self.assertGreater(matrix[0, 0], matrix[1, 0])
        for data in ([{'index': 0, 'embedding': [0,0]}], [{'index': 2, 'embedding': [1,0]}],
                     [{'index': 0, 'embedding': [float('nan'),1]}]):
            with self.assertRaises(ValueError):
                rag.decode_embeddings({'model':'test', 'data':data}, 1)

    def test_resume_only_missing_batches_and_no_calls_when_complete(self):
        with self.assertRaises(RuntimeError):
            rag.build_index(FakeEmbedder(fail_on=2), self.cfg, lambda _: None)
        self.assertFalse((self.root/'index/CURRENT').exists())
        embedder = FakeEmbedder()
        rag.build_index(embedder, self.cfg, lambda _: None)
        self.assertEqual(embedder.calls, 1)
        rag.build_index(embedder, self.cfg, lambda _: None)
        self.assertEqual(embedder.calls, 1)
        self.assertEqual(rag.load_index(self.cfg)[1].shape, (3,3))

    def test_refuses_changed_model_corpus_and_corrupt_vectors(self):
        rag.build_index(FakeEmbedder(), self.cfg, lambda _: None)
        for changes in ({'embedding_model':'different'}, {'embedding_max_tokens':128}):
            with self.assertRaises(ValueError):
                rag.load_index({**self.cfg, **changes})
        self.rows[0]['text'] += ' changed'
        self.write_corpus()
        with self.assertRaises(ValueError):
            rag.load_index(self.cfg)
        self.rows[0]['text'] = 'evidence 0'
        self.write_corpus()
        current=(self.root/'index/CURRENT').read_text().strip()
        (self.root/'index'/current/'vectors.npy').write_bytes(b'bad')
        with self.assertRaises(ValueError):
            rag.load_index(self.cfg)

    def test_missing_index_fails_before_embedding(self):
        embedder = FakeEmbedder()
        with self.assertRaises(ValueError):
            rag.search(embedder, 'BMW?', self.cfg)
        self.assertEqual(embedder.calls, 0)

    def test_answer_sources_are_restricted_to_context(self):
        def raw(obj):
            return {'choices':[{'finish_reason':'stop', 'message':{'content':json.dumps(obj)}}]}
        good={'action':'answer','answer':'245 л.с.','citation_ids':['p0']}
        self.assertEqual(rag.validate_answer(raw(good),self.rows)['citation_ids'],['p0'])
        for obj in ({**good,'citation_ids':[]},{**good,'citation_ids':['invented']},{**good,'action':'invented'}):
            with self.assertRaises(ValueError):
                rag.validate_answer(raw(obj),self.rows)

    def test_end_to_end_contract_with_fake_generation(self):
        embedder=FakeEmbedder()
        rag.build_index(embedder,self.cfg,lambda _:None)
        class Chat:
            def chat(self, model, messages, max_tokens):
                source=json.loads(messages[1]['content'])['sources'][0]['page_id']
                return {'model':'test-chat:1','usage':{'total_tokens':10},'choices':[{
                    'finish_reason':'stop','message':{'content':json.dumps({
                        'action':'answer','answer':'Test answer','citation_ids':[source]})}}]}
        result=rag.ask(Chat(),embedder,'BMW?',self.cfg)
        self.assertEqual(result['action'],'answer')
        self.assertEqual(len(result['sources']),1)
        self.assertEqual(result['embedding_model'],'test')

    def test_structured_repair_is_bounded_and_usage_is_accumulated(self):
        embedder=FakeEmbedder()
        rag.build_index(embedder,self.cfg,lambda _:None)
        class Chat:
            def __init__(self, always_bad=False):
                self.calls=0
                self.always_bad=always_bad
            def chat(self, model, messages, max_tokens, response_format):
                self.calls+=1
                obj={'action':'answer','answer':'Answer','citation_ids':['S1'],
                     'evidence':[{'source_id':'S1','line_ids':[99 if self.calls==1 or self.always_bad else 1]}]}
                return {'model':'test-chat:1','usage':{'total_tokens':10},'choices':[{
                    'finish_reason':'stop','message':{'content':json.dumps(obj)}}]}
        cfg={**self.cfg,'structured_output':True,'format_repair_attempts':1}
        client=Chat()
        result=rag.ask(client,embedder,'BMW?',cfg)
        self.assertEqual(result['generation_attempts'],2)
        self.assertEqual(result['usage']['total_tokens'],20)
        client=Chat(always_bad=True)
        with self.assertRaises(ValueError):
            rag.ask(client,embedder,'BMW?',cfg)
        self.assertEqual(client.calls,2)


if __name__ == '__main__':
    unittest.main()
