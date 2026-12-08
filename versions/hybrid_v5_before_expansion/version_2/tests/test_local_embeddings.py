import unittest
from types import SimpleNamespace
import numpy as np

from gigachat_qa.local_embeddings import LocalEmbedder


class LocalWindowTests(unittest.TestCase):
    def test_long_text_is_fully_covered_with_prefix_and_one_window_per_batch(self):
        cfg={'embedding_model':'test','embedding_model_revision':'rev',
             'embedding_max_tokens':10,'embedding_overlap_tokens':2}
        e=LocalEmbedder(cfg)
        seen=[]
        class Tokenizer:
            def encode(self, text, add_special_tokens=False):
                return SimpleNamespace(ids=[7] if text in ('query: ', 'passage: ') else list(range(10,30)))
        class Session:
            def get_inputs(self):
                return [SimpleNamespace(name=n) for n in ('input_ids','attention_mask','token_type_ids')]
            def run(self, outputs, inputs):
                ids=inputs['input_ids']
                self.assert_shape=ids.shape
                seen.append(ids[0].tolist())
                return [np.ones((1,ids.shape[1],3),dtype=np.float32)]
        e.session=Session();e.tokenizer=Tokenizer()
        result=e.embeddings('test',['passage: long table'])
        self.assertTrue(all(w[0:2]==[0,7] and w[-1]==2 and len(w)<=10 for w in seen))
        self.assertEqual(set(x for w in seen for x in w[2:-1]),set(range(10,30)))
        self.assertEqual(len(result['data'][0]['embedding']),3)
        self.assertEqual(result['data'][0]['usage']['windows'],len(seen))
        self.assertGreater(len(seen),1)

    def test_wrong_model_does_not_load_weights(self):
        e=LocalEmbedder({'embedding_model':'expected'})
        with self.assertRaises(ValueError):
            e.embeddings('wrong',['text'])
        self.assertIsNone(e.session)


if __name__ == '__main__':
    unittest.main()
