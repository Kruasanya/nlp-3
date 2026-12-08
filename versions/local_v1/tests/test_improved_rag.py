import json
import unittest
from pathlib import Path
from bmw_qa.config import Config, ROOT
from bmw_qa.vector_index import VectorIndex
from rag_improved.assistant import make_messages, diversify

class ImprovedTests(unittest.TestCase):
    def test_comparison_keeps_both_vehicle_sources_without_cutting(self):
        saved=json.loads((ROOT/'results/pilot_vector_v1/COM-002.json').read_text())
        cfg=Config.load(ROOT/'configs/rag_vector_v2.json')
        index=VectorIndex(cfg)
        hits=saved['result']['retrieval']
        messages, selected=make_messages(saved['question'],diversify(hits,index),cfg)
        pages={h['chunk']['page_id'] for h in selected}
        self.assertIn('bmw_4_gran_2021_01:p2',pages)
        self.assertIn('bmw_4_coupe_2020_01:p3',pages)
        self.assertLessEqual(sum(len(m['content'].encode()) for m in messages),cfg.num_ctx-cfg.num_predict-256)
        self.assertTrue(all(h['chunk']['text'] in [s['chunk']['text'] for s in hits] for h in selected))

    def test_mmr_returns_every_candidate_once(self):
        cfg=Config.load();index=VectorIndex(cfg)
        hits=[{'score':1-i*.01,'chunk':c} for i,c in enumerate(index.chunks[:10])]
        ranked=diversify(hits,index)
        self.assertEqual(len(ranked),len(hits))
        self.assertEqual({h['chunk']['chunk_id'] for h in ranked},{h['chunk']['chunk_id'] for h in hits})
