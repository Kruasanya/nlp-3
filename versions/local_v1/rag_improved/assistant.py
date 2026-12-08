"""Tuned dense RAG. Original v1 module and configuration remain unchanged."""
import json
import time
import numpy as np
from bmw_qa.assistant import VectorAssistant, ANSWER_SCHEMA, SYSTEM as BASE_SYSTEM, validate_answer
from bmw_qa.ollama_client import OllamaError
from bmw_qa.vector_index import compact

SYSTEM = BASE_SYSTEM + """
Для сравнения проверь каждый объект отдельно: версия, число и подтверждение.
Не переноси значение одного кузова на другой. Если сведений об одной стороне нет,
дай подтверждённую часть и явно укажи пробел; не выдумывай разницу.
Для подбора перечисли проверку каждого кандидата и причину его исключения.
Условие «строго меньше» не допускает равенства порогу.
Широкое семейство без кузова/модификации не своди к первому найденному варианту.
Если от кузова или версии зависит ответ, запроси уточнение либо явно перечисли
подтверждённые варианты. Найденный документ о Coupé не описывает всю серию.
Каждая ссылка должна подтверждать конкретное утверждение, а не просто тему.
"""


def diversify(hits, index, weight=0.75):
    """MMR within the dense candidate pool, using existing normalized embeddings."""
    positions = {c['chunk_id']: i for i,c in enumerate(index.chunks)}
    remaining = list(hits)
    selected = []
    while remaining:
        def utility(hit):
            v = index.vectors[positions[hit['chunk']['chunk_id']]]
            redundancy = max((float(v @ index.vectors[positions[s['chunk']['chunk_id']]]) for s in selected), default=0)
            return weight * hit['score'] - (1-weight) * redundancy
        best = max(range(len(remaining)), key=lambda i: utility(remaining[i]))
        selected.append(remaining.pop(best))
    return selected


def make_messages(question, hits, config):
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Вопрос пуст.")
    if len(question.encode("utf-8")) > 2500:
        raise ValueError("Для первой версии сократите вопрос до 2500 байт UTF-8.")
    selected = []
    records = []
    # Conservative UTF-8 byte budget instead of pretending chars are model tokens.
    # Each token consumes >=1 byte of text; leave an additional allowance for roles.
    budget = config.num_ctx - config.num_predict - 256
    seen = set()
    def messages(items):
        return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(
            {"question": question.strip(), "documents": items}, ensure_ascii=False)}]
    if sum(len(m["content"].encode("utf-8")) for m in messages([])) > budget:
        raise ValueError("Инструкция и вопрос не помещаются в выбранный контекст.")
    for hit in hits:
        chunk = hit["chunk"]
        # Do not let duplicate windows of one page consume the entire context.
        if chunk["page_id"] in seen:
            continue
        record = {"source_id": "S" + str(len(selected) + 1), "title": chunk["title"],
            "pdf_page": chunk["pdf_page"], "publication_date": chunk["publication_date"],
            "series": chunk["series"], "generation": chunk["generation"],
            "quality_flags": chunk.get("quality_flags", []), "text": compact(chunk["text"])}
        trial = messages(records + [record])
        if sum(len(m["content"].encode("utf-8")) for m in trial) > budget:
            # Keep fragments whole, especially tables. Never silently cut a table.
            continue
        selected.append(dict(hit, source_id=record["source_id"]))
        records.append(record)
        seen.add(chunk["page_id"])
    return messages(records), selected



class ImprovedVectorAssistant(VectorAssistant):
    def ask(self, question, series=None):
        started = time.monotonic()
        # Do not spend a query embedding call if the answer model is absent.
        model = self.client.require_model(self.config.answer_model)
        hits = self.retrieve(question, series)
        messages, selected = make_messages(question, diversify(hits, self.index), self.config)
        self.context_chunk_ids = [h["chunk"]["chunk_id"] for h in selected]
        if not selected:
            answer = {"action": "abstain", "answer": "Не удалось поместить подтверждающие фрагменты в контекст. Нужен более узкий вопрос или другая настройка контекста.", "citation_ids": []}
            generation_meta = {}
        else:
            raw = self.client.chat(messages, ANSWER_SCHEMA)
            if not raw.get("done") or raw.get("done_reason") == "length":
                raise OllamaError("Ответ модели не завершён; не выдаём обрезанный результат.")
            message = raw.get("message")
            if not isinstance(message, dict):
                raise OllamaError("Ollama не вернула объект сообщения.")
            answer = validate_answer(message.get("content"), selected)
            generation_meta = {k: raw.get(k) for k in ("total_duration", "load_duration", "prompt_eval_count", "eval_count", "done_reason")}
        citations = [dict(hit["chunk"], source_id=hit["source_id"], score=hit["score"])
                     for hit in selected if hit["source_id"] in answer["citation_ids"]]
        return dict(answer, citations=citations, retrieval=hits,
            context_chunk_ids=[h["chunk"]["chunk_id"] for h in selected],
            elapsed_seconds=time.monotonic() - started, answer_model=self.config.answer_model,
            answer_model_digest=model["digest"], embedding_model=self.config.embedding_model,
            embedding_model_digest=self.index.manifest["embedding_digest"], generation=generation_meta,
            variant="rag_vector_v2")
