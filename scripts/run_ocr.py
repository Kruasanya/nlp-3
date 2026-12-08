"""OCR pages with no text layer using the bundled macOS Vision helper."""
import json
import subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    binary=ROOT/'tmp/ocr_pdf'
    src=ROOT/'scripts/ocr_pdf.swift'
    if not binary.exists() or binary.stat().st_mtime<src.stat().st_mtime:
        subprocess.run(['swiftc','-module-cache-path',str(ROOT/'tmp/swift-cache'),str(src),'-o',str(binary)],check=True)
    out=ROOT/'data/processed/ocr';out.mkdir(parents=True,exist_ok=True)
    for doc in json.loads((ROOT/'data/registry.json').read_text()):
        if not doc.get('ocr_pages') and doc['pages_with_100_chars']>=doc['pages']*.5:continue
        dest=out/(doc['doc_id']+'.jsonl')
        if dest.exists():
            rows=[json.loads(line) for line in dest.read_text().splitlines()]
            if len(rows)==doc['pages'] and all(r.get('image_long_edge')==4000 for r in rows):continue
        temporary=dest.with_suffix('.jsonl.part')
        subprocess.run([str(binary),str(ROOT/doc['path']),str(temporary)],check=True)
        rows=[json.loads(line) for line in temporary.read_text().splitlines()]
        if len(rows)!=doc['pages']:raise ValueError('Incomplete OCR: '+doc['doc_id'])
        temporary.replace(dest)

if __name__=='__main__':main()
