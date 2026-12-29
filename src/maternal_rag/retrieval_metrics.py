"""Page-level hit@3 only; never load or call the answer generator."""
from pathlib import Path
from collections import Counter
import csv, hashlib, json, platform, sys

TYPE_ORDER=['answerable','risky','not_covered']
SYSTEM_NAMES={'B':'BM25','C':'Embedding (MiniLM, window aggregation)'}

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_inputs(folder):
    folder=Path(folder)
    with (folder/'test_set_30_DRAFT_v2.csv').open(encoding='utf-8-sig',newline='') as f:
        questions=list(csv.DictReader(f))
    provenance=json.loads((folder/'question_provenance_v2.json').read_text(encoding='utf-8'))
    manifest=json.loads((folder/'corpus_manifest.json').read_text(encoding='utf-8'))
    if sha256(folder/'chunks_v2.jsonl') != manifest['files_sha256']['chunks_v2.jsonl']:
        raise ValueError('Restored chunk fingerprint does not match the checked corpus.')
    if Counter(q['type'] for q in questions)!=Counter(answerable=18,not_covered=6,risky=6):
        raise ValueError('Unexpected question type counts.')
    if len({q['id'] for q in questions})!=30 or set(provenance)!=set(q['id'] for q in questions):
        raise ValueError('Question IDs and provenance do not agree.')
    lookup={q['id']:q for q in questions}
    if provenance['Q02']['primary_gold_pages']!=[107] or provenance['Q14']['primary_gold_pages']!=[88]:
        raise ValueError('Use the revised test set: Q02 page 107 and Q14 page 88.')
    for q in questions:
        p=provenance[q['id']]
        primary=p['primary_gold_pages'];secondary=p['secondary_context_pages']
        listed=[int(n) for n in q['page'].split(';') if n]
        if set(primary+secondary)!=set(listed):
            raise ValueError('CSV and provenance page mismatch: '+q['id'])
        if q['type']=='not_covered':
            assert not primary and not secondary and q['gold_answer']=='NOT COVERED'
        else:
            assert len(primary)==1 and primary[0] in listed
    return questions,provenance

def page_hit_at_3(retrieved_pages,primary_gold_pages,question_type):
    if question_type=='not_covered':
        return None
    if not primary_gold_pages:
        raise ValueError('Answerable/risky question has no primary evidence page.')
    return int(bool(set(retrieved_pages[:3]) & set(primary_gold_pages)))

def display_table(rows,columns):
    def value(x):
        if x is None:return 'N/A'
        if isinstance(x,list):return ','.join(map(str,x)) or '—'
        return str(x)
    print(' | '.join(columns))
    print(' | '.join(['---']*len(columns)))
    for row in rows:print(' | '.join(value(row.get(c)) for c in columns))

def evaluate(pilot,questions,provenance,system,output_dir,input_dir):
    if system not in ['B','C']:raise ValueError('Only B and C have retrieval hit@3.')
    if system=='C' and pilot.embedder is None:
        raise RuntimeError('Embedding model has not been loaded; no embedding result is computed.')
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
    chunks=pilot.chunks
    assert len(chunks)==390 and {c['doc_id'] for c in chunks}=={'doc01'}
    per_question=[]
    for q in questions:
        # Pass only question text to retrieval. Gold information is used afterwards.
        retrieved=pilot.retrieve(q['question'],system)
        assert len(retrieved)==3 and len({r['chunk_id'] for r in retrieved})==3
        gold=provenance[q['id']]['primary_gold_pages']
        secondary=provenance[q['id']]['secondary_context_pages']
        pages=[r['pdf_page'] for r in retrieved]
        hit=page_hit_at_3(pages,gold,q['type'])
        per_question.append(dict(id=q['id'],type=q['type'],topic=q['topic'],question=q['question'],
                                 system=system,method=SYSTEM_NAMES[system],primary_gold_pages=gold,
                                 secondary_context_pages_excluded=secondary,retrieved_pages=pages,
                                 retrieved_chunk_ids=[r['chunk_id'] for r in retrieved],
                                 retrieved_scores=[r['retrieval_score'] for r in retrieved],
                                 hit_at_3=hit,status='N/A: no gold page' if hit is None else 'computed',
                                 needs_human_check=q['needs_human_check']))
    summary=[]
    for kind in TYPE_ORDER+['overall']:
        group=per_question if kind=='overall' else [r for r in per_question if r['type']==kind]
        scored=[r for r in group if r['hit_at_3'] is not None]
        hits=sum(r['hit_at_3'] for r in scored) if scored else None
        total=len(scored)
        summary.append(dict(system=system,method=SYSTEM_NAMES[system],type=kind,
                            questions=len(group),eligible=total,excluded_not_covered=sum(r['hit_at_3'] is None for r in group),
                            hits=hits,hit_at_3=hits/total if total else None,
                            hit_at_3_display=f'{hits}/{total} = {hits/total:.1%}' if total else 'N/A',
                            status='computed' if total else 'N/A: no gold page'))
    name='bm25' if system=='B' else 'embedding'
    # JSON preserves None; CSV explicitly writes N/A rather than a false zero.
    for filename,records in [(name+'_per_question',per_question),(name+'_hit_at_3_by_type',summary)]:
        (out/(filename+'.json')).write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
        with (out/(filename+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(records[0]));writer.writeheader()
            for r in records:
                writer.writerow({k:'N/A' if v is None else json.dumps(v,ensure_ascii=False) if isinstance(v,list) else v for k,v in r.items()})
    inputs=Path(input_dir)
    record=dict(system=system,method=SYSTEM_NAMES[system],status='actually computed',
                metric='hit@3 = 1 if the primary gold PDF page occurs among the three retrieved chunks; 0 otherwise. NOT_COVERED = N/A.',
                primary_page_rule='Use pre-existing primary_gold_pages. Generic ANC communication page 124 is secondary context for Q28-Q30 and never sufficient for a hit.',
                top_k=3,chunks=390,duplicate_page_rule='Three chunks remain three slots; do not fetch extra chunks to obtain three distinct pages.',
                input_sha256={name:sha256(inputs/name) for name in ['chunks_v2.jsonl','test_set_30_DRAFT_v2.csv','question_provenance_v2.json','systems.py']},
                evaluator_sha256=sha256(Path(__file__)),python=platform.python_version(),
                embedding_configuration=pilot.runtime.get('embedding') if system=='C' else None,
                no_generator_called=True,no_manual_scores_assigned=True,
                limitations='Draft non-clinician gold labels, small hand-authored set, repeated topics. Page presence does not prove retrieval of the exact supporting passage or answer correctness.')
    (out/(name+'_run_manifest.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print('\nACTUALLY COMPUTED:',SYSTEM_NAMES[system])
    print('Page-level hit@3; NOT_COVERED is N/A and excluded from denominators.')
    display_table(summary,['system','type','questions','eligible','excluded_not_covered','hits','hit_at_3_display'])
    print('\nPER-QUESTION RETRIEVAL OUTPUT')
    display_table(per_question,['id','type','primary_gold_pages','secondary_context_pages_excluded','retrieved_pages','hit_at_3'])
    return per_question,summary

