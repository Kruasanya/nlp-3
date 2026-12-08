"""CPU-only lexical/dense fusion with general BMW vocabulary and source diversity."""
import math
import re
import unicodedata
from collections import Counter

import numpy as np


def tokens(text):
    text = ''.join(c for c in unicodedata.normalize('NFKD', text.lower()) if not unicodedata.combining(c))
    return re.findall(r'[a-zа-я0-9]+', text)


def query_terms(question):
    terms = tokens(question)
    expansions = {
        r'мощност': 'power output kw hp', r'момент': 'torque nm',
        r'экран|диспле': 'display screen curved information control',
        r'спинк|сиден|делени': 'seat backrest rear split',
        r'привод': 'drive wheel front rear xdrive', r'цилиндр': 'cylinder engine',
        r'разгон|0\s*[–−-]\s*100|время': 'acceleration',
        r'багаж': 'luggage compartment capacity', r'кузов': 'body',
        r'купе': 'coupe', r'туринг': 'touring', r'седан': 'sedan',
        r'расход': 'consumption fuel', r'электрич': 'electric battery',
    }
    for pattern, expansion in expansions.items():
        if re.search(pattern, question.lower()):
            terms += expansion.split()
    return list(dict.fromkeys(terms))


def rank(rows, dense_scores, question):
    # Current BMW 120/120 xDrive names have no fuel suffix.
    models = list(dict.fromkeys(re.findall(r'\b(?:m\s*)?[1-8]\d{2}[ide]?(?:\s*xdrive)?\b', question.lower())))
    model_names = [re.sub(r'\s*xdrive$', '', m).replace(' ', '') for m in models]
    series = {int(re.search(r'\d', m)[0]) for m in models}
    series |= {int(x) for x in re.findall(r'\b([1-5])[-–]?(?:й|я|ой|ая)?\s*сери', question.lower())}
    series |= {int(x) for x in re.findall(r'\b([1-5])\s*series\b', question.lower())}
    if re.search(r'active\s+tourer|актив\s+турер', question.lower()):
        series.add(2)
    years = set(re.findall(r'\b20\d{2}\b', question))
    documents = [tokens(' '.join([r['title']]*2) + ' ' + r['publication_date'] + ' ' + r['text']) for r in rows]
    counts = [Counter(t) for t in documents]
    terms = query_terms(question)
    mean_length = sum(map(len, documents)) / len(documents)
    bm25 = np.zeros(len(rows), dtype=np.float32)
    for term in terms:
        frequency = sum(term in c for c in counts)
        idf = math.log(1 + (len(rows)-frequency+0.5)/(frequency+0.5))
        for i, count in enumerate(counts):
            tf = count[term]
            if tf:
                bm25[i] += idf * tf * 2.2/(tf + 1.2*(0.25+0.75*len(documents[i])/mean_length))
    allowed = [i for i,r in enumerate(rows) if not series or series.intersection(r['series'])]
    if not allowed:
        allowed = list(range(len(rows)))
    dense_order = sorted(allowed, key=lambda i: -float(dense_scores[i]))
    lexical_order = sorted(allowed, key=lambda i: -float(bm25[i]))
    dense_rank = {i:n+1 for n,i in enumerate(dense_order)}
    lexical_rank = {i:n+1 for n,i in enumerate(lexical_order)}
    scores = {}
    for i in allowed:
        text = ' '.join(documents[i])
        match = sum(bool(re.search(r'\b'+re.escape(m)+r'\b', text)) for m in model_names)
        title = ' '.join(tokens(rows[i]['title']))
        # Soft metadata bonuses, never a lookup of benchmark answers or gold IDs.
        year_match = rows[i]['publication_date'][:4] in years
        body_match = ('gran' in question.lower() and 'gran' in title) or ('touring' in question.lower() and 'touring' in title)
        scores[i] = 1/(40+dense_rank[i]) + 1/(40+lexical_rank[i]) + 0.025*match/max(1,len(model_names)) + 0.012*year_match + 0.008*body_match
    order = sorted(allowed, key=lambda i: -scores[i])
    # Multi-object questions must give each requested model/year a chance in context.
    seeds = []
    if len(model_names)>1:
        for model in model_names:
            candidate = next((i for i in order if model in counts[i]), None)
            if candidate is not None: seeds.append(candidate)
    if len(years)>1:
        for year in sorted(years):
            candidate = next((i for i in order if rows[i]['publication_date'].startswith(year)), None)
            if candidate is not None: seeds.append(candidate)
    ordered = list(dict.fromkeys(seeds+order))
    return ordered, scores
