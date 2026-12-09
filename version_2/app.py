"""Streamlit demo for the five BMW QA retrieval profiles."""
import json
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import streamlit as st

from gigachat_qa.client import ApiError, Client
from gigachat_qa.local_embeddings import LocalEmbedder
from gigachat_qa.rag import ask
from gigachat_qa.runtime import exclusive_run

VERSION = Path(__file__).resolve().parent
DEV_RESULTS = VERSION.parent / 'results/three_rag_auto/dev131_v9/hybrid/records'
PROFILES = {
    'Hybrid': ('hybrid.json', 'Векторный поиск E5 и поиск по словам BM25.'),
    'Dense': ('dense.json', 'Поиск по близости векторов E5.'),
    'Hierarchical': ('hierarchical.json', 'Hybrid с добавлением соседних страниц документа.'),
    'Rerank': ('rerank_economy.json', 'GigaChat уточняет порядок найденных фрагментов.'),
    'Decomposition': ('decomposition_economy.json', 'GigaChat разбивает вопрос на поисковые подзапросы.'),
}
EXAMPLES = {
    'Характеристики 530i Sedan': (
        'Назови мощность и максимальный момент BMW 530i Sedan по сохранённой технической таблице BMW редакции 11/2020 для Германии.',
        'FAC-T002',
    ),
    'Сравнение багажников': (
        'Сравни обычный и максимальный багажник 4 Series Gran Coupé 2021 и 5 Series Touring G61 2024 по нашим пресс-китам.',
        None,
    ),
    'Проверка предпосылки': (
        'Подтверди, что у всех новых 2 Series Gran Coupé для Германии в материале октября 2024 года багажник 430 л.',
        'HAL-013',
    ),
    'Уточнение модели': ('Какая коробка у BMW 1-й серии?', 'CLA-005'),
}
ACTIONS = {
    'answer': 'Ответ',
    'clarify': 'Нужно уточнение',
    'abstain': 'Недостаточно данных',
    'correct_premise': 'Исправление предпосылки',
}


def source_link(source):
    parts = urlsplit(source.get('source_url') or '')
    if parts.scheme != 'https' or not parts.netloc:
        return None, None
    if parts.path.lower().endswith('.pdf') and source.get('pdf_page'):
        parts = parts._replace(fragment=f"page={source['pdf_page']}")
        return 'Открыть страницу PDF', urlunsplit(parts)
    return 'Открыть источник BMW', urlunsplit(parts)


def show_answer(question, profile, result):
    with st.container(border=True):
        st.caption(profile)
        st.subheader(ACTIONS.get(result.get('action'), 'Ответ'))
        st.text(question)
        st.markdown(result['answer'])
        if isinstance(result.get('elapsed_seconds'), (int, float)):
            st.caption(f"{result.get('response_model', 'GigaChat')} · {result['elapsed_seconds']:.1f} с")

    sources = result.get('sources', [])
    if not sources:
        return
    by_page = defaultdict(list)
    for evidence in result.get('evidence', []):
        by_page[evidence['page_id']].append(evidence['quote'])
    st.subheader('Источники')
    for index, source in enumerate(sources):
        page = source.get('pdf_page')
        title = source.get('title') or source['page_id']
        label, url = source_link(source)
        caption = f'{title} · стр. {page}' if page else title
        with st.expander(caption, expanded=index == 0):
            for quote in by_page[source['page_id']]:
                st.text(quote)
            if url:
                st.link_button(label, url)
            if source.get('text') and st.checkbox('Показать полный фрагмент',
                                                   key=f'full-{profile}-{source["page_id"]}'):
                st.text(source['text'])


def live_tab():
    preset = st.selectbox('Пример вопроса', ['Свой вопрос', *EXAMPLES])
    if st.session_state.get('last_preset') != preset:
        st.session_state['last_preset'] = preset
        st.session_state['question_text'] = EXAMPLES[preset][0] if preset in EXAMPLES else ''
    profile = st.selectbox('Метод поиска', list(PROFILES))
    st.caption(PROFILES[profile][1])
    with st.form('question'):
        st.text_area('Вопрос', key='question_text', max_chars=4000,
                     placeholder='Укажи модель, кузов или год выпуска, если они известны.')
        submitted = st.form_submit_button('Найти ответ', type='primary')

    if submitted:
        question = st.session_state['question_text'].strip()
        if not question:
            st.warning('Введи вопрос о BMW.')
        else:
            try:
                cfg = json.loads((VERSION/'configs'/PROFILES[profile][0]).read_text())
                with exclusive_run(), st.spinner('Ищу источники и готовлю ответ…'):
                    result = ask(Client(), LocalEmbedder(cfg), question, cfg)
                st.session_state['last_answer'] = (question, profile, result)
            except ApiError as exc:
                message = str(exc)
                if 'HTTP 429' in message:
                    message = 'GigaChat ограничил запросы. Проверь квоту или открой сохранённый пример.'
                elif 'TLS certificate' in message:
                    message = 'Не удалось проверить сертификат GigaChat. Проверь GIGACHAT_CA_BUNDLE.'
                st.error(message)
            except (OSError, ValueError, KeyError) as exc:
                st.error(str(exc))
    if 'last_answer' in st.session_state:
        show_answer(*st.session_state['last_answer'])


def archive_tab():
    st.caption('Ответы Hybrid из dev-прогона. Этот режим работает без запросов к GigaChat.')
    archived = {label: record for label, (_, record) in EXAMPLES.items() if record}
    selected = st.selectbox('Сохранённый пример', list(archived))
    try:
        record = json.loads((DEV_RESULTS/f'{archived[selected]}.json').read_text())
        if record['status'] != 'ok':
            raise ValueError('Ответ недоступен.')
        show_answer(record['question'], 'Hybrid · сохранённый ответ', record['result'])
    except (OSError, ValueError, KeyError):
        st.warning('Сохранённый пример недоступен. Проверь папку results/three_rag_auto/dev131_v9.')


st.set_page_config(page_title='BMW QA', page_icon='🚗', layout='centered')
st.title('BMW QA')
st.caption('Технические характеристики BMW 1–5 серий по официальным материалам.')
live, archive = st.tabs(['Задать вопрос', 'Сохранённые примеры'])
with live:
    live_tab()
with archive:
    archive_tab()
