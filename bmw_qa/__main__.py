"""Explicit commands. No command schedules or starts any other command."""
import argparse
import json

from .config import Config


def main():
    parser = argparse.ArgumentParser(description="BMW QA: локальный векторный RAG")
    parser.add_argument("--config", default=None, help="Путь к JSON-конфигурации")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Только запрос списка моделей и версии Ollama")
    commands.add_parser("build-index", help="Создание эмбеддингов корпуса; вызывает BGE-M3")
    for name in ("search", "ask"):
        command = commands.add_parser(name)
        command.add_argument("question")
        command.add_argument("--series", type=int, choices=range(1, 6), default=None,
                             help="Явный фильтр пользователя; автоматически не определяется")
    args = parser.parse_args()
    try:
        config = Config.load(args.config)
        if args.command == "status":
            from .ollama_client import OllamaClient
            client = OllamaClient(config)
            print(json.dumps({"version": client.request("/api/version"), "models": [
                {k: m.get(k) for k in ("name", "digest", "size")} for m in client.models()]},
                ensure_ascii=False, indent=2))
        elif args.command == "build-index":
            from .ollama_client import OllamaClient
            from .vector_index import build_index
            result = build_index(config, OllamaClient(config),
                                 lambda done, total: print(f"Эмбеддинги: {done}/{total}", flush=True))
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            from .assistant import VectorAssistant
            assistant = VectorAssistant(config)
            result = assistant.retrieve(args.question, args.series) if args.command == "search" else assistant.ask(args.question, args.series)
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, RuntimeError, OSError, KeyError) as exc:
        parser.exit(1, "Ошибка: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
