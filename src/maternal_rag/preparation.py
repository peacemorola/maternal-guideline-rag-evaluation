"""Re-extract the supplied PDF without a bottom crop; retain substantive footnotes."""
from pathlib import Path
from collections import Counter
import hashlib, json, math, re, logging, sys, importlib.metadata
import pdfplumber
from pypdf import PdfReader

SOURCE_SHA256 = 'ac0ca61501882ecab6547173d0ef5163cb12cbd8227f31fd3c668df429297027'

def restore(pdf_path, output_dir, old_pages_path=None, provenance_path=None):
    path, out = Path(pdf_path), Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != SOURCE_SHA256:
        raise ValueError('PDF differs from the source used for the draft test set. Stop and review it.')
    logging.getLogger('pypdf').setLevel(logging.ERROR)
    reader = PdfReader(path)
    old = {}
    if old_pages_path:
        old={p['pdf_page']:p for p in map(json.loads,Path(old_pages_path).read_text(encoding='utf-8').splitlines())}
    pages, chunks, audit = [], [], []
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages):
            raw = page.extract_text(use_text_flow=True) or ''
            # No bottom crop. Only sideways running titles are filtered on upright pages.
            text = page.filter(lambda obj: obj.get('upright',True)).extract_text(use_text_flow=True) or ''
            method = 'full_height_upright_text_flow'
            mostly_rotated = sum(c.get('upright',True) for c in page.chars) < .5*len(page.chars)
            if (mostly_rotated or not text.strip()) and raw.strip():
                text = reader.pages[i].extract_text() or ''
                method = 'rotated_table_pypdf_needs_layout_check'
            record = dict(doc_id='doc01',filename=path.name,pdf_page=i+1,
                          printed_page=reader.page_labels[i],raw_text=raw,text=text,
                          extraction_method=method)
            pages.append(record)
            if i+1 in old:
                before=old[i+1]['text']; a=Counter(before.split()); b=Counter(text.split())
                removed=list((a-b).elements())
                audit.append(dict(pdf_page=i+1,printed_page=record['printed_page'],
                                  old_words=len(before.split()),new_words=len(text.split()),
                                  added_words=sum((b-a).values()),removed_words=removed,
                                  changed=before!=text))
                if removed:
                    raise AssertionError(f'Previously retained words lost on PDF page {i+1}: {removed}')
            tokens=list(re.finditer(r'\S+',text)); count=len(tokens)
            if not count: continue
            overlap=35; n=max(1,math.ceil((count-overlap)/(285-overlap)))
            width=math.ceil((count+overlap*(n-1))/n); start=0
            for j in range(n):
                end=min(count,start+width); lo=tokens[start].start(); hi=tokens[end-1].end()
                chunks.append(dict(chunk_id=f'doc01_v2_p{i+1:03d}_c{j+1:02d}',doc_id='doc01',
                                   filename=path.name,pdf_page=i+1,printed_page=record['printed_page'],
                                   word_count=end-start,char_start=lo,char_end=hi,text=text[lo:hi]))
                if end==count: break
                start=end-overlap
    for name,records in [('pages_v2.jsonl',pages),('chunks_v2.jsonl',chunks)]:
        (out/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf-8',newline='\n')
    # Check coverage of every gold passage in the full corrected page, without using it for retrieval.
    evidence_checks=[]
    if provenance_path:
        provenance=json.loads(Path(provenance_path).read_text(encoding='utf-8'))
        for qid,meta in provenance.items():
            for e in meta['evidence']:
                ok=e['passage'] in pages[e['pdf_page']-1]['text']
                evidence_checks.append(dict(id=qid,pdf_page=e['pdf_page'],exact_match=ok))
                assert ok,(qid,e['pdf_page'])
    # Known omitted substantive footnote: verify restoration and chunk inclusion of each clause.
    footnote_start='a Minimum requirements are:'
    text=pages[62]['text']; lo=text.index(footnote_start)
    hi=text.index('appropriate disclosure.',lo)+len('appropriate disclosure.')
    restored_footnote=text[lo:hi]
    clauses=['a protocol/standard operating procedure','training on how to ask about IPV',
             'private setting','confidentiality ensured','system for referral in place',
             'time to allow for appropriate disclosure.']
    for clause in clauses:
        assert any(clause in c['text'] for c in chunks if c['pdf_page']==63),clause
    report=dict(source_filename=path.name,source_sha256=digest,documents=1,pages=len(pages),
                pages_with_text=sum(bool(p['text'].strip()) for p in pages),chunks=len(chunks),
                chunks_200_to_300_words=sum(200<=c['word_count']<=300 for c in chunks),
                chunks_under_200_words=sum(c['word_count']<200 for c in chunks),
                overlap_words=35,cross_page_chunks=False,
                changed_pages=sum(a['changed'] for a in audit),
                added_word_occurrences=sum(a['added_words'] for a in audit),
                previously_retained_word_occurrences_lost=sum(len(a['removed_words']) for a in audit),
                exact_gold_passages_restored=sum(e['exact_match'] for e in evidence_checks),
                gold_passages_checked=len(evidence_checks),
                packages={p:importlib.metadata.version(p) for p in ['pdfplumber','pypdf']},
                footnote_page_63=restored_footnote,
                note='No bottom crop. Some running headers and page labels are intentionally retained. Rotated tables still need human layout checks. New chunk IDs supersede v1 for retrieval.')
    report['files_sha256']={name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in ['pages_v2.jsonl','chunks_v2.jsonl']}
    (out/'corpus_manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'restoration_audit.json').write_text(json.dumps(dict(page_changes=audit,evidence_checks=evidence_checks),indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return report

