"""Configuration only: no model calls or background startup."""
from __future__ import annotations
import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Config:
    ollama_url: str = "http://127.0.0.1:11434"
    embedding_model: str = "bge-m3:latest"
    answer_model: str = "qwen3:8b"
    corpus_snapshot: str | None = None
    chunks_path: str = "data/processed/chunks.jsonl"
    index_dir: str = "indexes/vector"
    embedding_batch_size: int = 16
    retrieval_k: int = 5
    num_ctx: int = 8192
    num_predict: int = 768
    temperature: float = 0
    seed: int = 42
    request_timeout_seconds: int = 300

    def path(self, value):
        path = (ROOT / value).resolve()
        if self.corpus_snapshot and str(value).startswith('data/processed/'):
            snapshot=(ROOT/self.corpus_snapshot).resolve()
            snapshot.relative_to(ROOT/'data/snapshots')
            path=(snapshot/value).resolve()
        try:
            path.relative_to(ROOT)
        except ValueError:
            raise ValueError("Пути проекта должны находиться внутри папки проекта.")
        return path

    @classmethod
    def load(cls, path=None):
        path = Path(path) if path else ROOT / "configs/rag_vector.json"
        cfg = cls(**json.loads(path.read_text(encoding="utf-8")))
        url = urlparse(cfg.ollama_url)
        if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("В этой версии разрешён только локальный Ollama HTTP API.")
        if url.username or url.password or url.query or url.fragment or url.path not in {"", "/"}:
            raise ValueError("Некорректный адрес локального Ollama.")
        if not (1 <= cfg.embedding_batch_size <= 64 and 1 <= cfg.retrieval_k <= 20):
            raise ValueError("Некорректный размер пакета или число результатов.")
        if cfg.num_predict < 1 or cfg.num_ctx < cfg.num_predict + 2048:
            raise ValueError("Контекст должен оставлять место для инструкции и документов.")
        if cfg.request_timeout_seconds <= 0:
            raise ValueError("Тайм-аут должен быть положительным.")
        cfg.path(cfg.index_dir).relative_to(ROOT / "indexes")
        cfg.path(cfg.chunks_path).relative_to((ROOT/cfg.corpus_snapshot/"data/processed") if cfg.corpus_snapshot else ROOT/"data/processed")
        return cfg
