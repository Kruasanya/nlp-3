"""Explicit HTTP calls to an already running local Ollama. Never installs models."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, config):
        self.config = config
        # Local traffic does not use a corporate or environment HTTP proxy.
        self.opener = build_opener(ProxyHandler({}))

    def request(self, route, payload=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(self.config.ollama_url.rstrip("/") + route, data=data,
                          headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=self.config.request_timeout_seconds) as response:
                result = json.load(response)
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1500]
            raise OllamaError(f"Ollama HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise OllamaError("Нет ответа локального Ollama. Запустите приложение Ollama и проверьте адрес.") from exc
        except (ValueError, UnicodeError) as exc:
            raise OllamaError("Ollama вернула некорректный JSON.") from exc
        if not isinstance(result, dict) or result.get("error"):
            raise OllamaError(str(result.get("error")) if isinstance(result, dict) else "Некорректный ответ Ollama.")
        return result

    def models(self):
        return self.request("/api/tags").get("models", [])

    def require_model(self, name):
        for model in self.models():
            if model.get("name") == name or model.get("model") == name:
                if not model.get("digest"):
                    raise OllamaError("Ollama не сообщила digest модели.")
                return model
        raise OllamaError(f"Модель {name!r} не найдена. Автоматическая загрузка отключена.")

    def embed(self, texts, keep_alive="0"):
        if not texts or not all(isinstance(t, str) and t.strip() for t in texts):
            raise ValueError("Для эмбеддингов нужны непустые строки.")
        result = self.request("/api/embed", {"model": self.config.embedding_model,
            "input": texts, "truncate": False, "keep_alive": keep_alive})
        vectors = result.get("embeddings")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise OllamaError("Число эмбеддингов не совпало с числом входных фрагментов.")
        return vectors

    def chat(self, messages, schema):
        return self.request("/api/chat", {"model": self.config.answer_model,
            "messages": messages, "stream": False, "think": False, "format": schema,
            "keep_alive": "5m", "options": {"num_ctx": self.config.num_ctx,
                "num_predict": self.config.num_predict, "temperature": self.config.temperature,
                "seed": self.config.seed}})
