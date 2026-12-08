"""Run from version_2: ../.venv/bin/streamlit run app.py"""
import streamlit as st

from gigachat_qa.client import ApiError, Client
from gigachat_qa.local_embeddings import LocalEmbedder
from gigachat_qa.rag import ask, config
from gigachat_qa.runtime import exclusive_run

st.set_page_config(page_title='BMW QA — GigaChat', page_icon='🚗')
st.title('BMW QA — GigaChat')
st.caption('Ответы по официальным PDF BMW. Генерация — GigaChat API, поиск — локальный E5-small INT8, 1 поток CPU.')
st.info('Модель поиска загружается только после отправки вопроса. Фоновых серверов и локальной генерации нет.')
with st.form('question'):
    profile = st.selectbox('Версия RAG', ['hybrid', 'dense', 'hierarchical'],
                           format_func=lambda p: {'dense': 'Dense — поиск E5',
                               'hybrid': 'Hybrid — E5 + BM25',
                               'hierarchical': 'Hierarchical — поиск и соседние страницы'}[p])
    question = st.text_area('Вопрос', max_chars=4000, placeholder='Какова мощность BMW 430i Gran Coupé по немецкому пресс-киту июня 2021 года?')
    submitted = st.form_submit_button('Найти ответ')
if submitted:
    try:
        with exclusive_run(), st.spinner('Ищу источники и готовлю ответ…'):
            cfg = config(profile)
            # Keep the small encoder only for this request, not in a global cache.
            result = ask(Client(), LocalEmbedder(cfg), question, cfg)
        st.session_state['answer'] = result
        st.session_state['answer_profile'] = profile
    except (ApiError, OSError, ValueError, KeyError) as exc:
        st.session_state.pop('answer', None)
        st.error(str(exc))
if 'answer' in st.session_state:
    result = st.session_state['answer']
    st.caption(f"Версия RAG: {st.session_state.get('answer_profile', 'hybrid')}")
    st.write(result['answer'])
    for source in result['sources']:
        with st.expander(f"{source['page_id']} — {source['title']}, PDF стр. {source['pdf_page']}"):
            st.link_button('Официальный PDF', source['source_url'])
            for evidence in result.get('evidence', []):
                if evidence['page_id'] == source['page_id']:
                    st.text(evidence['quote'])
            st.caption('Полный фрагмент')
            st.text(source['text'])
    st.caption(f"{result['response_model']} · {result['elapsed_seconds']:.1f} с · {result['action']}")
