"""Offline extraction with Poppler: pages, source registry and retrieval chunks."""
import collections
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def clean_page(raw):
    lines=raw.splitlines()
    cleaned=[]
    for line in lines:
        s=line.strip()
        if not s:
            cleaned.append('');continue
        if re.fullmatch(r'(BMW|Media|Information|Medien|Page \d+|page \d+|Seite \d+|\d{2}/20\d{2})',s):
            continue
        cleaned.append(line.rstrip())
    return re.sub(r'\n{3,}','\n\n','\n'.join(cleaned)).strip()


def ocr_layout(observations):
    """Approximate line layout from Vision coordinates; preserve raw boxes separately.

    This is not a trusted semantic table parser. Cell association must be reviewed.
    """
    groups=[]
    for item in sorted(observations,key=lambda x:-(x['y']+x['height']/2)):
        cy=item['y']+item['height']/2
        if groups and abs(groups[-1][0]-cy)<min(.006,item['height']*.45):
            groups[-1][1].append(item)
        else:groups.append((cy,[item]))
    lines=[]
    for _,items in groups:
        line='';last_x=0
        for item in sorted(items,key=lambda x:x['x']):
            gap=max(1,round((item['x']-last_x)*140)) if line else round(item['x']*140)
            line+=' '*gap+item['text']
            last_x=item['x']+item['width']
        lines.append(line)
    return '\n'.join(lines)


def main():
    manifest=json.loads((ROOT/'data/manifest.json').read_text())
    pages=[];chunks=[];registry=[];seen={}
    text_dir=ROOT/'data/processed/text';text_dir.mkdir(parents=True,exist_ok=True)
    for source in manifest:
        for doc in source.get('documents',[]):
            if not doc['included']:continue
            path=ROOT/doc['path']
            info=subprocess.run(['pdfinfo',str(path)],capture_output=True,text=True,check=True)
            pdf_pages=int(re.search(r'^Pages:\s+(\d+)',info.stdout,re.M).group(1))
            if pdf_pages!=doc['pages']:raise ValueError('Page count mismatch: '+doc['doc_id'])
            result=subprocess.run(['pdftotext','-layout',str(path),'-'],capture_output=True,text=True,check=True)
            raw_pages=result.stdout.split('\f')
            if raw_pages and not raw_pages[-1].strip():raw_pages.pop()
            if len(raw_pages)!=pdf_pages:raise ValueError('Extraction page count mismatch: '+doc['doc_id'])
            ocr_path=ROOT/'data/processed/ocr'/(doc['doc_id']+'.jsonl')
            ocr_pages={}
            if ocr_path.exists():
                ocr_pages={r['pdf_page']:r for r in map(json.loads,ocr_path.read_text().splitlines())}
            counts=[]
            methods=[]
            extracted_pages=[]
            for number,raw in enumerate(raw_pages,1):
                method='embedded_text'
                mean_confidence=None
                if len(re.sub(r'\s','',raw))<100 and number in ocr_pages:
                    observations=ocr_pages[number]['observations']
                    raw=ocr_layout(observations)
                    method='apple_vision_ocr'
                    mean_confidence=sum(o['confidence'] for o in observations)/max(1,len(observations))
                methods.append(method)
                content=clean_page(raw)
                extracted_pages.append(content)
                chars=len(re.sub(r'\s','',content));counts.append(chars)
                is_table=bool(re.search(r'specification|technical.data',doc['title'],re.I))
                retrieval_eligible=not (method=='apple_vision_ocr' and is_table)
                page_id=f"{doc['doc_id']}:p{number}"
                normalized=re.sub(r'\W','',content.lower())
                fingerprint=hashlib.sha256(normalized.encode()).hexdigest()
                duplicate=seen.get(fingerprint) if chars>100 else None
                if chars>100 and not duplicate:seen[fingerprint]=page_id
                meta=dict(page_id=page_id,doc_id=doc['doc_id'],source_id=source['id'],pdf_page=number,
                          title=doc['title'],series=source['series'],generation=source['generation'],
                          publication_date=source['publication_date'],market=source['market'],language='en',
                          source_url=doc['url'],article_url=source['canonical_url'],pdf_path=doc['path'],
                          source_format=doc['source_format'],text=content,nonspace_chars=chars,
                          duplicate_of=duplicate,extraction_method=method,ocr_mean_confidence=mean_confidence,
                          table_semantics_verified=False,retrieval_eligible=retrieval_eligible,
                          quality_flags=['ocr_table_requires_review'] if not retrieval_eligible else
                                        (['ocr_text_check_facts_against_source'] if method=='apple_vision_ocr' else []))
                pages.append(meta)
                if doc.get('printed_edition'):
                    meta['printed_edition']=doc['printed_edition']
                if doc.get('valid_from'):
                    meta['valid_from']=doc['valid_from']
                if chars<100 or duplicate or not retrieval_eligible:continue
                # Wide specification tables stay on a complete page with their headings/footnotes.
                if is_table or len(content)<=4200:
                    segments=[(0,len(content))]
                else:
                    segments=[];start=0
                    while start<len(content):
                        end=min(start+3200,len(content))
                        if end<len(content):
                            boundary=content.rfind('\n\n',start+1600,end)
                            if boundary>start:end=boundary
                        segments.append((start,end))
                        if end==len(content):break
                        start=max(start+1,end-400)
                for i,(start,end) in enumerate(segments):
                    chunks.append(dict(meta,chunk_id=f'{page_id}:c{i}',parent_id=page_id,
                                       char_start=start,char_end=end,text=content[start:end],is_table=is_table))
            (text_dir/(doc['doc_id']+'.txt')).write_text('\f'.join(extracted_pages)+'\f')
            registry.append(dict(doc,source_id=source['id'],series=source['series'],generation=source['generation'],
                                 publication_date=source['publication_date'],language='en',market=source['market'],
                                 collected_on=source['collected_on'],article_url=source['canonical_url'],
                                 pages_with_100_chars=sum(n>=100 for n in counts),
                                 pages_with_500_chars=sum(n>=500 for n in counts),nonspace_chars=sum(counts)))
            registry[-1]['ocr_pages']=methods.count('apple_vision_ocr')
    for name,rows in [('pages',pages),('chunks',chunks)]:
        with (ROOT/f'data/processed/{name}.jsonl').open('w') as f:
            for row in rows:f.write(json.dumps(row,ensure_ascii=False)+'\n')
    (ROOT/'data/registry.json').write_text(json.dumps(registry,ensure_ascii=False,indent=2)+'\n')
    stats=dict(documents=len(registry),pdf_pages=sum(d['pages'] for d in registry),
               official_pdf_pages=sum(d['pages'] for d in registry if d['source_format']=='official_pdf'),
               html_converted_pdf_pages=sum(d['pages'] for d in registry if d['source_format']=='html_converted_pdf'),
               pages_with_100_chars=sum(p['nonspace_chars']>=100 for p in pages),
               pages_with_500_chars=sum(p['nonspace_chars']>=500 for p in pages),
               duplicate_pages=sum(bool(p['duplicate_of']) for p in pages),chunks=len(chunks),
               ocr_pages=sum(p['extraction_method']=='apple_vision_ocr' for p in pages),
               ocr_table_pages_held_out=sum(not p['retrieval_eligible'] for p in pages),
               retrieval_eligible_pages=sum(p['retrieval_eligible'] and p['nonspace_chars']>=100 for p in pages),
               nonspace_chars=sum(p['nonspace_chars'] for p in pages))
    (ROOT/'data/processed/stats.json').write_text(json.dumps(stats,indent=2)+'\n')
    collection_dates=sorted({d['collected_on'] for d in registry})
    lines=['# Реестр источников','', 'Даты сбора: '+', '.join(collection_dates)+'. Язык: английский. Номера страниц — физические страницы PDF, начиная с 1.', '',
           '| ID | Материал | Серии / поколения | Дата публикации | Формат | Страниц | Источник |',
           '| --- | --- | --- | --- | --- | ---: | --- |']
    for d in registry:
        lines.append(f"| {d['doc_id']} | {d['title']} | {', '.join(map(str,d['series']))} / {', '.join(d['generation'])} | {d['publication_date']} | {d['source_format']} | {d['pages']} | [BMW]({d['url']}) |")
    lines+=['','## Проверки','',f"Документов: {stats['documents']}. Страниц: {stats['pdf_pages']}; из них оригинальные PDF: {stats['official_pdf_pages']}, PDF из HTML: {stats['html_converted_pdf_pages']}.",
            f"Страниц с минимум 100 непробельными символами: {stats['pages_with_100_chars']}; с минимум 500: {stats['pages_with_500_chars']}. Это автоматические показатели наполненности, а не экспертная оценка полезности.",
            f"Точных повторов страниц после нормализации: {stats['duplicate_pages']}; повторные страницы не индексируются. Фрагментов для поиска: {stats['chunks']}.",
            f"Страниц после локального OCR: {stats['ocr_pages']}. Распознанные таблицы требуют визуальной проверки перед созданием эталонов.",
            f"OCR-страниц таблиц, отложенных до проверки: {stats['ocr_table_pages_held_out']}. Они сохранены в pages.jsonl, но не включены в chunks.jsonl. Страниц с текстом в основном поисковом наборе: {stats['retrieval_eligible_pages']}.",
            '', 'HTML-версии, исключённые как альтернативы длинным PDF, сохранены в data/raw/generated и перечислены в data/manifest.json. Они не входят в этот подсчёт. Совпадающие факты в разных документах не считаются новыми независимыми знаниями.']
    (ROOT/'docs/SOURCE_REGISTRY.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(stats,indent=2))


if __name__=='__main__':main()
