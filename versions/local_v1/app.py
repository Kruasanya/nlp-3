"""Streamlit interface. No indexing, downloading or model calls on page opening."""
import json
from dataclasses import asdict

import streamlit as st

from bmw_qa.assistant import VectorAssistant
from rag_improved.assistant import ImprovedVectorAssistant
from bmw_qa.config import Config, ROOT


def main():
    st.set_page_config(page_title="BMW — вопросы по документам", page_icon="🚘", layout="wide")
    st.title("BMW — вопросы по документам")
    st.caption("1–5 серии · характеристики, оснащение и отличия версий · ответы на русском")
    st.info("База содержит выбранные материалы 2018–2024 годов. Полного покрытия всех годов и рынков нет.")
    with st.expander("Что можно спросить"):
        st.write("Указывайте кузов, модификацию и дату версии, когда они известны. Например: «Какова мощность BMW 430i Gran Coupé по немецкому пресс-киту июня 2021 года?»")
    with st.form("question_form"):
        variant = st.selectbox("Версия поиска", ["rag_vector_v2", "rag_vector_v1"],
                               format_func=lambda value: "Улучшенный векторный RAG" if value.endswith("v2") else "Исходный векторный RAG")
        question = st.text_area("Ваш вопрос", height=100)
        series = st.selectbox("Ограничить поиск серией", [None, 1, 2, 3, 4, 5],
                              format_func=lambda value: "Все серии" if value is None else f"{value}-я серия")
        submitted = st.form_submit_button("Получить ответ", type="primary")
    if submitted:
        if not question.strip():
            st.warning("Введите вопрос.")
        else:
            st.session_state.pop("result", None)
            try:
                with st.spinner("Ищу подтверждения и готовлю ответ…"):
                    config = Config.load(ROOT / ("configs/rag_vector_v2.json" if variant == "rag_vector_v2" else "configs/rag_vector.json"))
                    assistant_type = ImprovedVectorAssistant if variant == "rag_vector_v2" else VectorAssistant
                    result = assistant_type(config).ask(question, series)
                    st.session_state["result"] = result
                    st.session_state["question"] = question
                    st.session_state["config"] = asdict(config)
            except Exception as exc:
                st.error(str(exc))
    result = st.session_state.get("result")
    if not result:
        return
    st.subheader("Ответ")
    st.write(result["answer"])
    if result["citations"]:
        st.subheader("Источники ответа")
        for source in result["citations"]:
            label = f"[{source['source_id']}] {source['title']} — PDF, стр. {source['pdf_page']}"
            with st.expander(label):
                st.caption("Дата публикации: " + source["publication_date"])
                st.text(source["text"])
                st.link_button("Оригинал документа BMW", source["source_url"])
                path = (ROOT / source["pdf_path"]).resolve()
                try:
                    path.relative_to(ROOT / "data/raw")
                except ValueError:
                    continue
                if path.is_file():
                    st.download_button("Скачать PDF", path.read_bytes(), file_name=path.name,
                                       mime="application/pdf", key="pdf_" + source["source_id"])
    with st.expander("Найденные фрагменты и параметры ответа"):
        st.caption("Оценка сходства поиска не является вероятностью правильности ответа.")
        st.json({"variant": result["variant"], "action": result["action"],
                 "elapsed_seconds": result["elapsed_seconds"],
                 "retrieval": [{"page_id": h["chunk"]["page_id"], "score": h["score"]}
                               for h in result["retrieval"]],
                 "context_chunk_ids": result["context_chunk_ids"],
                 "generation": result["generation"]})
    st.download_button("Сохранить ответ и источники (JSON)",
        json.dumps({"question": st.session_state["question"],
            "config": st.session_state["config"], "result": result}, ensure_ascii=False, indent=2),
        file_name="bmw_answer.json", mime="application/json")


if __name__ == "__main__":
    main()
