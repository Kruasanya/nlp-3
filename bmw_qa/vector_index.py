"""Dense cosine search. The only indexed input is the prepared corpus JSONL."""
import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

DOCUMENT_TEMPLATE_VERSION = 1


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compact(text):
    # Keep line/row boundaries; remove indentation and excessive column whitespace.
    return "\n".join(" ".join(line.split()) for line in text.splitlines()).strip()


def embedding_text(chunk):
    meta = {k: chunk[k] for k in ("title", "series", "generation", "publication_date", "pdf_page")}
    return json.dumps(meta, ensure_ascii=False) + "\n" + compact(chunk["text"])


def normalized(vectors):
    matrix = np.asarray(vectors, dtype=np.float32)
    if matrix.ndim != 2 or not matrix.size or not np.isfinite(matrix).all():
        raise ValueError("Некорректная матрица эмбеддингов.")
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    if np.any(norms <= 1e-12):
        raise ValueError("Модель вернула нулевой эмбеддинг.")
    return matrix / norms


def read_chunks(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        raise ValueError("Корпус пуст.")
    required = {"chunk_id", "page_id", "doc_id", "text", "pdf_path", "pdf_page", "title",
                "series", "generation", "publication_date", "source_url", "retrieval_eligible"}
    ids = set()
    for row in rows:
        if not required.issubset(row) or not row["retrieval_eligible"] or not row["text"].strip():
            raise ValueError("Неподходящий фрагмент: требуется подготовленный поисковый корпус.")
        if row["chunk_id"] in ids:
            raise ValueError("Повторяющийся chunk_id.")
        ids.add(row["chunk_id"])
    return rows


def build_index(config, client, progress=None):
    source = config.path(config.chunks_path)
    corpus_hash = sha256(source)
    chunks = read_chunks(source)
    model = client.require_model(config.embedding_model)
    batches = []
    size = config.embedding_batch_size
    for offset in range(0, len(chunks), size):
        batch = chunks[offset:offset + size]
        batches.append(normalized(client.embed([embedding_text(c) for c in batch], keep_alive="5m")))
        if progress:
            progress(min(offset + size, len(chunks)), len(chunks))
    matrix = np.concatenate(batches, axis=0)
    if sha256(source) != corpus_hash:
        raise ValueError("Корпус изменился во время индексации; индекс не сохранён.")
    if client.require_model(config.embedding_model)["digest"] != model["digest"]:
        raise ValueError("Модель эмбеддингов изменилась во время индексации.")
    directory = config.path(config.index_dir)
    generation = uuid.uuid4().hex
    target = directory / generation
    target.mkdir(parents=True, exist_ok=False)
    np.save(target / "vectors.npy", matrix, allow_pickle=False)
    with (target / "chunks.jsonl").open("w", encoding="utf-8") as handle:
        for row in chunks:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    manifest = {"schema_version": 1, "created_at": datetime.now(timezone.utc).isoformat(),
        "corpus_path": config.chunks_path, "corpus_sha256": corpus_hash,
        "embedding_model": config.embedding_model, "embedding_digest": model["digest"],
        "document_template_version": DOCUMENT_TEMPLATE_VERSION,
        "rows": len(chunks), "dimensions": int(matrix.shape[1]),
        "vectors_sha256": sha256(target / "vectors.npy"),
        "chunks_sha256": sha256(target / "chunks.jsonl")}
    (target / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pointer = directory / ("CURRENT." + generation + ".tmp")
    pointer.write_text(json.dumps({"generation": generation}), encoding="utf-8")
    os.replace(pointer, directory / "CURRENT.json")
    return manifest


class VectorIndex:
    def __init__(self, config):
        directory = config.path(config.index_dir)
        pointer = directory / "CURRENT.json"
        if not pointer.exists():
            raise ValueError("Индекс ещё не создан. Его построение требует отдельного запуска build-index.")
        generation = json.loads(pointer.read_text(encoding="utf-8"))["generation"]
        if not isinstance(generation, str) or len(generation) != 32 or any(c not in "0123456789abcdef" for c in generation):
            raise ValueError("Некорректный указатель индекса.")
        target = directory / generation
        self.manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
        m = self.manifest
        if m["schema_version"] != 1 or m["document_template_version"] != DOCUMENT_TEMPLATE_VERSION:
            raise ValueError("Версия индекса не поддерживается; нужна повторная индексация.")
        if m["embedding_model"] != config.embedding_model or m["corpus_path"] != config.chunks_path:
            raise ValueError("Конфигурация не соответствует индексу.")
        if m["corpus_sha256"] != sha256(config.path(config.chunks_path)):
            raise ValueError("Индекс устарел: изменился корпус.")
        for name, key in [("vectors.npy", "vectors_sha256"), ("chunks.jsonl", "chunks_sha256")]:
            if sha256(target / name) != m[key]:
                raise ValueError("Нарушена целостность индекса: " + name)
        self.chunks = read_chunks(target / "chunks.jsonl")
        matrix = np.load(target / "vectors.npy", allow_pickle=False)
        if matrix.shape != (m["rows"], m["dimensions"]) or len(self.chunks) != m["rows"]:
            raise ValueError("Размеры индекса не соответствуют метаданным.")
        self.vectors = normalized(matrix)

    def search(self, vector, k=5, series=None):
        query = normalized([vector])[0]
        if query.shape[0] != self.vectors.shape[1]:
            raise ValueError("Размерность запроса не соответствует индексу.")
        scores = self.vectors @ query
        results = []
        for index in np.argsort(-scores, kind="stable"):
            chunk = self.chunks[int(index)]
            if series is not None and series not in chunk["series"]:
                continue
            results.append({"score": float(scores[index]), "chunk": chunk})
            if len(results) >= k:
                break
        return results
