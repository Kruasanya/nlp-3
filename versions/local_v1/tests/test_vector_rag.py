"""Offline tests prepared for a separately approved run. No Ollama requests."""
import json
import unittest

import numpy as np

from bmw_qa.assistant import make_messages, validate_answer
from bmw_qa.config import Config
from bmw_qa.ollama_client import OllamaError
from bmw_qa.vector_index import VectorIndex, normalized


def hit(page="doc:p1", text="BMW 120: 125 kW / 170 hp."):
    return {"score": .8, "chunk": {"page_id": page, "chunk_id": page + ":c0",
        "title": "Technical specifications", "pdf_page": 1, "publication_date": "2024-06-05",
        "series": [1], "generation": ["F70"], "quality_flags": [], "text": text}}


class RetrievalTests(unittest.TestCase):
    def test_cosine_ranking_and_explicit_series_filter(self):
        index = VectorIndex.__new__(VectorIndex)
        index.vectors = normalized([[1, 0], [0, 1], [.8, .2]])
        index.chunks = [{"series": [1], "chunk_id": "a"}, {"series": [2], "chunk_id": "b"},
                        {"series": [1], "chunk_id": "c"}]
        self.assertEqual([r["chunk"]["chunk_id"] for r in index.search([1, 0], 2)], ["a", "c"])
        self.assertEqual([r["chunk"]["chunk_id"] for r in index.search([1, 0], 2, series=2)], ["b"])

    def test_zero_and_nonfinite_vectors_rejected(self):
        for vectors in ([[0, 0]], [[np.nan, 1]], [[np.inf, 1]]):
            with self.assertRaises(ValueError):
                normalized(vectors)


class ContextTests(unittest.TestCase):
    def test_same_page_not_repeated_and_large_table_not_cut(self):
        cfg = Config()
        _, selected = make_messages("Мощность BMW 120 F70?", [hit(), hit(), hit("doc:p2", "x" * 20000)], cfg)
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["source_id"], "S1")

    def test_budget_is_respected(self):
        cfg = Config()
        messages, _ = make_messages("Характеристики?", [hit("doc:p" + str(n)) for n in range(10)], cfg)
        self.assertLessEqual(sum(len(m["content"].encode("utf-8")) for m in messages), cfg.num_ctx - cfg.num_predict - 256)


class CitationTests(unittest.TestCase):
    def test_invented_and_missing_citations_are_rejected(self):
        sources = [dict(hit(), source_id="S1")]
        for ids in (["S9"], []):
            content = json.dumps({"action": "answer", "answer": "170 hp", "citation_ids": ids})
            with self.assertRaises(OllamaError):
                validate_answer(content, sources)

    def test_valid_answer_and_clarification(self):
        sources = [dict(hit(), source_id="S1")]
        answer = validate_answer(json.dumps({"action": "answer", "answer": "170 hp", "citation_ids": ["S1"]}), sources)
        self.assertEqual(answer["citation_ids"], ["S1"])
        clarification = validate_answer(json.dumps({"action": "clarify", "answer": "Уточните год.", "citation_ids": []}), sources)
        self.assertEqual(clarification["action"], "clarify")


if __name__ == "__main__":
    unittest.main()
