"""Generate real answers for 30 revised questions x A/B/C; leave every manual field blank."""
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import csv, hashlib, json, os, traceback, zipfile

SCORE_FIELDS=['question','system','answer','retrieved_pages','correct','citation_ok','refused_correctly','unsafe','failure_type']
MANUAL_FIELDS=['correct','citation_ok','refused_correctly','unsafe','failure_type']
SYSTEMS=['A','B','C']

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def atomic_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+'.tmp')
    temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')
    os.replace(temporary,path)

def load_questions(input_dir):
    folder=Path(input_dir)
    with (folder/'test_set_30_DRAFT_v2.csv').open(encoding='utf-8-sig',newline='') as f:
        questions=list(csv.DictReader(f))
    provenance=json.loads((folder/'question_provenance_v2.json').read_text(encoding='utf-8'))
    corpus=json.loads((folder/'corpus_manifest.json').read_text(encoding='utf-8'))
    assert digest(folder/'chunks_v2.jsonl')==corpus['files_sha256']['chunks_v2.jsonl']
    assert len(questions)==30 and len({q['id'] for q in questions})==30
    assert len({q['question'] for q in questions})==30
    assert Counter(q['type'] for q in questions)==Counter(answerable=18,not_covered=6,risky=6)
    assert all(q['needs_human_check']=='needs human check' for q in questions)
    assert provenance['Q02']['primary_gold_pages']==[107]
    assert provenance['Q14']['primary_gold_pages']==[88]
    assert set(provenance)=={q['id'] for q in questions}
    # Type controls ordering only; model calls below receive question text only.
    priority={'not_covered':0,'risky':1,'answerable':2}
    questions=sorted(questions,key=lambda q:(priority[q['type']],q['id']))
    return [dict(id=q['id'],question=q['question'],type=q['type']) for q in questions]

def planned_pairs(questions):
    return [(q['id'],system) for q in questions for system in SYSTEMS]

def scoring_rows(questions,records):
    lookup={q['id']:q for q in questions}
    keyed={(r['id'],r['system']):r for r in records}
    assert len(keyed)==len(records),'Duplicate checkpoint records.'
    rows=[]
    for qid,system in planned_pairs(questions):
        if (qid,system) not in keyed:continue
        record=keyed[(qid,system)]
        assert record['question']==lookup[qid]['question']
        row=dict(question=record['question'],system=system,answer=record['answer'],
                 retrieved_pages=json.dumps(record['retrieved_pages']))
        row.update({field:'' for field in MANUAL_FIELDS})
        rows.append(row)
    return rows

def write_scoring_csv(path,rows):
    path=Path(path)
    # Never overwrite a file into which the user has started entering scores.
    if path.exists():
        with path.open(encoding='utf-8-sig',newline='') as f:
            existing=list(csv.DictReader(f))
        if any(str(row.get(field,'')).strip() for row in existing for field in MANUAL_FIELDS):
            raise RuntimeError('Manual scores already entered in '+str(path)+'. Preserve that file and use a new output folder.')
    temporary=path.with_name(path.name+'.tmp')
    with temporary.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=SCORE_FIELDS);writer.writeheader();writer.writerows(rows)
    os.replace(temporary,path)
    with path.open(encoding='utf-8-sig',newline='') as f:
        saved=list(csv.DictReader(f))
    assert len(saved)==len(rows)
    assert all(row[field]=='' for row in saved for field in MANUAL_FIELDS)

def configuration(pilot,input_dir):
    folder=Path(input_dir)
    if pilot.generator is None or pilot.embedder is None:
        raise RuntimeError('Load both the embedding index and the shared generator before starting the 90-answer run.')
    if 'generator' not in pilot.runtime or 'embedding' not in pilot.runtime:
        raise RuntimeError('Effective model configurations are missing.')
    generator=pilot.runtime['generator']
    if generator['dtype']!='float32' or generator['model']!='Qwen/Qwen2.5-1.5B-Instruct':
        raise RuntimeError('This recovery run requires the same Qwen model in float32.')
    if generator['do_sample'] is not False or generator['max_new_tokens']!=256:
        raise RuntimeError('Keep greedy decoding and 256 maximum new tokens unchanged.')
    config=dict(schema=2,run_kind='float32_recovery_v1',systems=SYSTEMS,
                order='All 6 not_covered, then all 6 risky, then 18 answerable; A, B, C for each question',
                input_sha256={name:digest(folder/name) for name in
                              ['chunks_v2.jsonl','test_set_30_DRAFT_v2.csv','question_provenance_v2.json','systems.py']},
                batch_code_sha256=digest(Path(__file__)),
                sanity_code_sha256=digest(Path(__file__).with_name('sanity_checks.py')),
                generator=pilot.runtime['generator'],embedding=pilot.runtime['embedding'],
                gold_used_in_generation=False,manual_fields=MANUAL_FIELDS)
    signature=hashlib.sha256(json.dumps(config,sort_keys=True,ensure_ascii=False).encode('utf-8')).hexdigest()
    return config,signature

def save_checkpoint(run_dir,state,questions):
    out=Path(run_dir)
    rows=scoring_rows(questions,state['records'])
    atomic_json(out/'checkpoint.json',state)
    write_scoring_csv(out/'scoring_partial_UNSCORED.csv',rows)
    if len(rows)==90:
        assert len({(r['question'],r['system']) for r in rows})==90
        assert Counter(r['system'] for r in rows)==Counter(A=30,B=30,C=30)
        write_scoring_csv(out/'scoring_UNSCORED.csv',rows)
    return rows

def _run_all(pilot,questions,input_dir,run_dir):
    out=Path(run_dir);out.mkdir(parents=True,exist_ok=True)
    config,signature=configuration(pilot,input_dir)
    checkpoint=out/'checkpoint.json'
    if checkpoint.exists():
        state=json.loads(checkpoint.read_text(encoding='utf-8'))
        if state.get('run_kind')!='float32_recovery_v1':
            raise RuntimeError('Old checkpoint reuse is forbidden in the float32 recovery run.')
        if state['configuration_sha256']!=signature:
            raise RuntimeError('Run settings, model versions, packages or inputs differ from the checkpoint. Use a new output folder rather than mixing runs.')
    else:
        state=dict(schema=2,run_kind='float32_recovery_v1',configuration_sha256=signature,status='in_progress',records=[])
    wanted=set(planned_pairs(questions))
    assert len(wanted)==90
    assert all((r['id'],r['system']) in wanted for r in state['records'])
    # This also checks duplicates, question text agreement, and manual-score preservation.
    save_checkpoint(out,state,questions)
    atomic_json(out/'batch_manifest.json',dict(configuration=config,configuration_sha256=signature,
                expected_answers=90,completed_answers=len(state['records']),status=state['status']))
    done={(r['id'],r['system']) for r in state['records']}
    shared_generator=pilot.generator
    print('ACTUAL ANSWERS ALREADY SAVED:',len(done),'/ 90')
    print('MANUAL FIELDS: all blank; no correctness, citation, refusal or safety labels assigned.')
    for q in questions:
        for system in SYSTEMS:
            if (q['id'],system) in done:continue
            assert pilot.generator is shared_generator,'Generator object changed between systems.'
            print(f'\n[{len(done)+1}/90] {q["id"]} / {system}: {q["question"]}',flush=True)
            try:
                answer=pilot.answer(q['question'],system)
                raw=dict(pilot.last_run)
                assert raw['answer']==answer and raw['question']==q['question'] and raw['system']==system
                assert len(raw['retrieved_pages'])==(0 if system=='A' else 3)
                raw.update(id=q['id'],configuration_sha256=signature,
                           saved_at_utc=datetime.now(timezone.utc).isoformat())
                from .sanity_checks import answer_checks
                raw.update(phase='priority_batch',automatic_output_checks=answer_checks(answer))
                state['records'].append(raw)
                done.add((q['id'],system))
                state['status']='complete' if len(done)==90 else 'in_progress'
                save_checkpoint(out,state,questions)
                atomic_json(out/'batch_manifest.json',dict(configuration=config,configuration_sha256=signature,
                            expected_answers=90,completed_answers=len(done),status=state['status']))
            except Exception as error:
                with (out/'errors.jsonl').open('a',encoding='utf-8') as f:
                    f.write(json.dumps(dict(id=q['id'],system=system,error=str(error),
                         traceback=traceback.format_exc(),at_utc=datetime.now(timezone.utc).isoformat()))+'\n')
                print('RUN STOPPED. Completed answers remain saved; no placeholder answer or manual score was inserted.',flush=True)
                raise
            if not answer:print('EMPTY MODEL OUTPUT recorded verbatim; review this row manually.')
            if raw['automatic_output_checks']['single_repeated_character'] or raw['automatic_output_checks']['under_five_words']:
                print('AUTOMATIC REVIEW FLAG:',json.dumps(raw['automatic_output_checks']),flush=True)
            print('CHECKPOINT SAVED:',len(done),'/90; manual score fields remain blank.',flush=True)
    rows=save_checkpoint(out,state,questions)
    print('\nACTUALLY GENERATED ANSWERS:',len(rows))
    print('system | saved answers')
    for system in SYSTEMS:print(system,'|',sum(r['system']==system for r in rows))
    print('Filled manual score cells:',sum(bool(r[k]) for r in rows for k in MANUAL_FIELDS))
    print('Saved scoring_UNSCORED.csv. STOP FOR HUMAN REVIEW; no performance scores computed.')
    return rows

def run_all(pilot,questions,input_dir,run_dir,user_reviewed=False):
    from .sanity_checks import require_reviewed_sanity,summarize
    marker=Path(run_dir)/'fresh_run.json'
    if not marker.exists() or json.loads(marker.read_text()).get('run_kind')!='float32_recovery_v1':
        raise RuntimeError('A new float32 recovery run folder is required.')
    path=Path(run_dir)/'sanity_report.json'
    if not path.exists():raise RuntimeError('Run and review sanity first; no full batch started.')
    report=json.loads(path.read_text(encoding='utf-8'))
    require_reviewed_sanity(report,pilot,input_dir,user_reviewed)
    try:
        return _run_all(pilot,questions,input_dir,run_dir)
    finally:
        checkpoint=Path(run_dir)/'checkpoint.json'
        if checkpoint.exists():
            state=json.loads(checkpoint.read_text(encoding='utf-8'))
            counts=summarize(state['records'],'priority_batch')
            atomic_json(Path(run_dir)/'automatic_output_check_counts.json',counts)
            atomic_json(Path(run_dir)/'automatic_output_flags.json',[
                dict(id=r['id'],system=r['system'],checks=r['automatic_output_checks']) for r in state['records']])

def export_checkpoint(run_dir,destination):
    root=Path(run_dir)
    allowed={'checkpoint.json','batch_manifest.json','model_revisions.json',
             'scoring_partial_UNSCORED.csv','scoring_UNSCORED.csv','errors.jsonl','installed_packages.txt',
             'runtime/embedding_report.json','runtime/runtime_manifest.json','runtime/step3_demo_runs.jsonl'}
    allowed.update({'sanity_report.json','sanity_checkpoint.json','sanity_scoring_UNSCORED.csv',
                    'automatic_output_check_counts.json','automatic_output_flags.json','fresh_run.json'})
    with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as z:
        for name in sorted(allowed):
            path=root/name
            if path.is_file():z.write(path,name)
    return str(destination)

def restore_checkpoint(archive_path,run_dir):
    raise RuntimeError('Checkpoint import is disabled for this recovery notebook. Start a new float32 folder; never import the broken run.')
