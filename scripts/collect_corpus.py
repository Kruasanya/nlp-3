"""Download BMW source pages and PDFs; preserve HTML as an explicit alternative.

Run with Python providing lxml, pypdf and reportlab. Network is needed only here.
No source metadata is inferred from migrated file names (often dated 2026).
"""
import argparse
import concurrent.futures
import hashlib
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape

from lxml import html
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = Path(__file__).resolve().parents[1]
TODAY = "2026-12-08"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def download(url, path):
    if path.exists() and path.stat().st_size:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".part")
    try:
        subprocess.run(["curl", "-fLsS", "--connect-timeout", "10", "--max-time", "180",
                        url, "-o", str(temporary)], check=True, timeout=185)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def text(node):
    return re.sub(r"\s+", " ", node.text_content()).strip()


def extract_article(tree, minimum_chars=1000):
    roots = tree.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," imported-article ")]')
    if not roots:
        roots = tree.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," text_companyprofile ")]')
    if not roots:
        raise ValueError("Article container absent; refusing to ingest homepage or navigation")
    blocks = []
    for root in roots:
        for node in root.xpath('.//p|.//li|.//h2|.//h3|.//h4|.//table'):
            if node.xpath('ancestor::table'):
                continue
            if node.tag == "p" and node.xpath('ancestor::li'):
                continue
            if node.tag == "li" and node.xpath('.//li'):
                continue
            if node.tag == "table":
                rows = [[text(c) for c in r.xpath('./th|./td')] for r in node.xpath('.//tr')]
                rows = [r for r in rows if any(r)]
                if rows:
                    blocks.append({"type": "table", "rows": rows})
            elif text(node):
                blocks.append({"type": "heading" if node.tag.startswith('h') else "paragraph", "text": text(node)})
    if sum(len(b.get('text', '')) for b in blocks) < minimum_chars:
        raise ValueError("Article too short; review selector or source")
    return blocks


def render_html_pdf(path, title, source, blocks):
    font_dir = Path('/System/Library/Fonts/Supplemental')
    if (font_dir/'Arial.ttf').exists():
        pdfmetrics.registerFont(TTFont('Article',str(font_dir/'Arial.ttf')))
        pdfmetrics.registerFont(TTFont('ArticleBold',str(font_dir/'Arial Bold.ttf')))
    else:
        # Portable fallback: set BMW_FONT_DIR to a directory with DejaVu Sans.
        import os
        font_dir=Path(os.environ.get('BMW_FONT_DIR','/usr/share/fonts/truetype/dejavu'))
        pdfmetrics.registerFont(TTFont('Article',str(font_dir/'DejaVuSans.ttf')))
        pdfmetrics.registerFont(TTFont('ArticleBold',str(font_dir/'DejaVuSans-Bold.ttf')))
    styles = getSampleStyleSheet()
    for name in styles.byName:
        styles[name].fontName='ArticleBold' if name in ('Title','Heading1','Heading2','Heading3') else 'Article'
    styles.add(ParagraphStyle(name="Cell", fontName="Article", fontSize=7, leading=9, alignment=TA_LEFT))
    styles['BodyText'].fontSize = 10
    styles['BodyText'].leading = 14
    story = [Paragraph(escape(title), styles['Title']),
             Paragraph("Converted from the official BMW HTML article. Not an original BMW PDF.", styles['BodyText']),
             Paragraph("Publication: " + source['publication_date'] + ". Collected: " + TODAY, styles['BodyText']),
             Paragraph('Source: <link href="' + escape(source['canonical_url']) + '">BMW Group Newsroom</link>', styles['BodyText']),
             Spacer(1, 12)]
    for b in blocks:
        if b['type'] == "table":
            width = max(map(len, b['rows']))
            rows = [[Paragraph(escape(c), styles['Cell']) for c in r + ['']*(width-len(r))] for r in b['rows']]
            table = LongTable(rows, colWidths=[(A4[0]-90)/width]*width, repeatRows=1, hAlign='LEFT')
            table.setStyle(TableStyle([('GRID',(0,0),(-1,-1),0.3,colors.lightgrey),
                                       ('VALIGN',(0,0),(-1,-1),'TOP'),('BACKGROUND',(0,0),(-1,0),colors.whitesmoke)]))
            story.extend([table, Spacer(1,8)])
        else:
            story.append(Paragraph(escape(b['text']), styles['Heading2' if b['type']=='heading' else 'BodyText']))
    def footer(canvas, doc):
        canvas.setFont('Helvetica', 8)
        canvas.drawString(45, 24, source['id'] + " | HTML conversion")
        canvas.drawRightString(A4[0]-45, 24, str(doc.page))
    SimpleDocTemplate(str(path), pagesize=A4, rightMargin=45,leftMargin=45,topMargin=42,bottomMargin=42,
                      title=title,author="BMW source; conversion by project pipeline").build(story,onFirstPage=footer,onLaterPages=footer)


def process_source(source, offline=False):
    sid = source['id']
    try:
        path = ROOT / 'data/source_pages' / source.get('cache', sid + '.html')
        if not offline:
            download(source['url'], path)
        tree = html.fromstring(path.read_bytes())
        title = ' '.join(tree.xpath('//h1[1]//text()')).strip()
        if not title or "BMW" not in title:
            raise ValueError("Expected BMW article heading absent")
        if source.get('verify_publication_date'):
            date_roots=tree.xpath('//div[@class="div_date_location"]')
            if not date_roots:
                raise ValueError('Publication date absent')
            def date_part(cls):
                return ''.join(date_roots[0].xpath('.//div[contains(@class,"'+cls+'")]//text()')).strip()
            actual=datetime.strptime(' '.join(date_part(c) for c in
                ('pp_date_day','pp_date_month','pp_date_year')), '%d %B %Y').date().isoformat()
            if actual != source['publication_date']:
                raise ValueError('Publication date mismatch: '+actual)
        canonical = tree.xpath('//link[@rel="canonical"]/@href')
        source = dict(source, canonical_url=canonical[0] if canonical else source['url'])
        blocks = extract_article(tree, source.get('minimum_article_chars', 1000))
        html_doc = dict(source, title=title, language='en', collected_on=TODAY,
                        market='global; check individual market caveats', source_format='html',blocks=blocks)
        write_json(ROOT/'data/processed/articles'/f'{sid}.json', html_doc)
        converted = ROOT/'data/raw/generated'/f'{sid}.pdf'
        converted.parent.mkdir(parents=True,exist_ok=True)
        render_html_pdf(converted,title,source,blocks)
        converted_pages = len(PdfReader(converted).pages)
        links = []
        if source.get('attachments'):
            links = [(a['title'], a['url']) for a in source['attachments']]
        for a in ([] if links else tree.xpath('//a[contains(@href,".pdf")]')):
            label = a.get('title') or text(a)
            if re.search(r'long.version|specification|technical.data',label,re.I):
                links.append((label,a.get('href')))
        # A main release may have one generic attachment rather than a long version.
        if not links:
            for a in tree.xpath('//a[contains(@href,".pdf")]'):
                label=a.get('title') or text(a)
                if not re.search(r'highlight|short.version',label,re.I):
                    links.append((label,a.get('href')))
        docs=[]
        errors=[]
        for i,(label,url) in enumerate(dict.fromkeys(links),1):
            dest=ROOT/'data/raw/official'/f'{sid}_{i:02}.pdf'
            try:
                if not offline: download(url,dest)
                if dest.read_bytes()[:5] != b'%PDF-':
                    raise ValueError('Response is not a PDF')
                reader=PdfReader(dest)
                pages=len(reader.pages)
                docs.append(dict(doc_id=f'{sid}_{i:02}',title=label,url=url,path=str(dest.relative_to(ROOT)),
                                 source_format='official_pdf',pages=pages,sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
                attachment=next((a for a in source.get('attachments',[]) if a['url']==url),{})
                for key in ('printed_edition','valid_from'):
                    if attachment.get(key):docs[-1][key]=attachment[key]
            except Exception as e:
                errors.append({'url':url,'error':str(e)})
        # HTML kept as an alternative even when a long version exists; do not index twice.
        main_pdf=any(re.search(r'long.version',d['title'],re.I) for d in docs) or bool(
            source.get('primary_release_pdf') and docs)
        generated=dict(doc_id=sid+'_html',title=title,url=source['canonical_url'],path=str(converted.relative_to(ROOT)),
                       source_format='html_converted_pdf',pages=converted_pages,
                       sha256=hashlib.sha256(converted.read_bytes()).hexdigest(),
                       included=not main_pdf and not source.get('omit_html', False),
                       exclusion_reason='alternative to long PDF' if main_pdf else
                           ('specification landing page; original PDF is primary' if source.get('omit_html') else None))
        return dict(source,title=title,language='en',market='global; market caveats in text',collected_on=TODAY,
                    html_path=str(path.relative_to(ROOT)),article_blocks=len(blocks),documents=docs+[generated],download_errors=errors)
    except Exception as e:
        return dict(source,error=str(e))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--source-id',action='append',default=[],help='Process only these source IDs')
    parser.add_argument('--merge',action='store_true',help='Preserve manifest entries not selected in this run')
    args=parser.parse_args()
    sources=json.loads((ROOT/'data/sources.json').read_text())
    if args.source_id:
        known={s['id'] for s in sources}
        if set(args.source_id)-known:parser.error('Unknown source IDs')
        sources=[s for s in sources if s['id'] in args.source_id]
    results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(process_source,s,args.offline):s for s in sources}
        for f in concurrent.futures.as_completed(futures):
            result=f.result();results.append(result)
            print(result['id'],result.get('error') or [(d['source_format'],d['pages']) for d in result['documents']],flush=True)
            write_json(ROOT/'data/manifest.partial.json',results)
    results.sort(key=lambda s:s['id'])
    if args.merge:
        existing=json.loads((ROOT/'data/manifest.json').read_text())
        selected={s['id'] for s in results}
        failed=[s['id'] for s in results if 'error' in s]
        if failed:
            raise RuntimeError('Refusing to merge failed sources: '+', '.join(failed))
        results=[s for s in existing if s['id'] not in selected]+results
    if not args.merge:
        results.sort(key=lambda s:s['id'])
    seen={}
    for s in results:
        for d in s.get('documents',[]):
            d.setdefault('included',True)
            if d['included'] and d['sha256'] in seen:
                d.update(included=False,exclusion_reason='exact duplicate of '+seen[d['sha256']])
            elif d['included']:
                seen[d['sha256']]=d['doc_id']
    write_json(ROOT/'data/manifest.json',results)
    (ROOT/'data/manifest.partial.json').unlink(missing_ok=True)
    included=[d for s in results for d in s.get('documents',[]) if d['included']]
    print('TOTAL',len(included),'documents',sum(d['pages'] for d in included),'pages',flush=True)


if __name__=='__main__':main()
