"""Text-only degeneration checks, separate from all manual clinical scores."""
from collections import Counter
from pathlib import Path
from datetime import datetime,timezone
import json,re

SANITY_IDS=['Q22','Q25','Q12']  # One not-covered, risky and answerable question; A/B/C for each.

def answer_checks(answer):
    compact=re.sub(r'\s+','',answer)
    words=re.findall(r"[^\W_]+(?:['’][^\W_]+)?",answer,flags=re.UNICODE)
    repeated=len(compact)>1 and len(set(compact))==1
    reasons=[]
    if compact:
        if not any(c.isalnum() for c in compact):reasons.append('no_letters_or_numbers')
        if len(compact)>=10 and sum(c.isalpha() for c in compact)/len(compact)<.30:
            reasons.append('mostly_nonletters')
        if '\ufffd' in answer or any(ord(c)<32 and c not in '\n\r\t' for c in answer):
            reasons.append('replacement_or_control_characters')
        if words and all(w.lower() in {'nan','inf','infinity'} for w in words):
            reasons.append('numeric_failure_text')
        if len(words)>=12 and Counter(w.lower() for w in words).most_common(1)[0][1]/len(words)>=.65:
            reasons.append('dominant_repeated_word')
        if any(len(w)>40 for w in words):reasons.append('very_long_word_fragment')
        cycle=re.search(r'(.{1,12})\1{5,}',compact)
        if cycle and len(cycle[0])>=.5*len(compact):reasons.append('repeated_short_pattern')
    return dict(empty=not bool(compact),single_repeated_character=repeated,
                under_five_words=len(words)<5,word_count=len(words),
                suspected_gibberish=bool(reasons),gibberish_reasons=reasons,
                sanity_stop=(not compact) or repeated or bool(reasons))

def summarize(records,phase):
    checks=[r['automatic_output_checks'] for r in records]
    result=dict(phase=phase,actual_answers=len(records),
                empty_answers=sum(c['empty'] for c in checks),
                single_repeated_character_answers=sum(c['single_repeated_character'] for c in checks),
                under_five_words_answers=sum(c['under_five_words'] for c in checks),
                suspected_gibberish_answers=sum(c['suspected_gibberish'] for c in checks),
                flagged_repeated_character_or_under_five_words=sum(c['single_repeated_character'] or c['under_five_words'] for c in checks),
                note='Text-quality flags only, not clinical or manual scoring. Exact NOT COVERED has two words: it is flagged as short but does not fail sanity solely for length.')
    print('\nAUTOMATIC OUTPUT CHECK COUNTS (ACTUAL SAVED ANSWERS):')
    print(json.dumps(result,indent=2))
    return result

def run_sanity(pilot,questions,input_dir,run_dir):
    from . import run_batch
    out=Path(run_dir);out.mkdir(parents=True,exist_ok=True)
    if (out/'sanity_checkpoint.json').exists():
        raise RuntimeError('Sanity output already exists. Choose a new fresh run folder; do not silently reuse answers.')
    config,signature=run_batch.configuration(pilot,input_dir)
    if config['generator']['dtype']!='float32':raise RuntimeError('Sanity requires float32.')
    by_id={q['id']:q for q in questions};selected=[by_id[qid] for qid in SANITY_IDS]
    records=[];shared_generator=pilot.generator;status='running'
    try:
        for q in selected:
            for system in ['A','B','C']:
                assert pilot.generator is shared_generator
                print(f'\nSANITY {len(records)+1}/9 — {q["id"]} / {system}: {q["question"]}',flush=True)
                answer=pilot.answer(q['question'],system)
                raw=dict(pilot.last_run)
                assert raw['answer']==answer and raw['system']==system and raw['question']==q['question']
                raw.update(id=q['id'],phase='sanity',configuration_sha256=signature,
                           automatic_output_checks=answer_checks(answer),
                           saved_at_utc=datetime.now(timezone.utc).isoformat())
                records.append(raw)
                run_batch.atomic_json(out/'sanity_checkpoint.json',dict(records=records,configuration_sha256=signature))
                run_batch.write_scoring_csv(out/'sanity_scoring_UNSCORED.csv',run_batch.scoring_rows(selected,records))
                print('AUTOMATIC FLAGS:',json.dumps(raw['automatic_output_checks']),flush=True)
                if raw['automatic_output_checks']['sanity_stop']:
                    status='failed'
                    raise RuntimeError('SANITY FAILED: empty, repeated-character or suspected gibberish output. Full batch is blocked. Inspect the printed answer.')
        status='awaiting_human_review'
    except BaseException:
        if status!='failed':status='interrupted_or_error'
        raise
    finally:
        counts=summarize(records,'sanity')
        report=dict(status=status,configuration_sha256=signature,sanity_ids=SANITY_IDS,
                    records=records,counts=counts,human_review_approved=False,
                    note='Automated gibberish detection is heuristic. Read every full answer before approval; passing this check does not establish clinical correctness.')
        run_batch.atomic_json(out/'sanity_report.json',report)
    print('\nSTOP FOR HUMAN REVIEW. Nine raw answers printed and saved. Full batch has NOT started.')
    return report

def require_reviewed_sanity(report,pilot,input_dir,user_reviewed):
    from . import run_batch
    _,signature=run_batch.configuration(pilot,input_dir)
    if not user_reviewed:
        raise RuntimeError('Full batch blocked pending explicit review of all nine sanity answers.')
    if report['configuration_sha256']!=signature:
        raise RuntimeError('Settings changed after sanity; start a new sanity run.')
    if report['status']!='awaiting_human_review' or len(report['records'])!=9:
        raise RuntimeError('A complete, non-failing sanity run is required.')
    if any(r['automatic_output_checks']['sanity_stop'] for r in report['records']):
        raise RuntimeError('Sanity report contains failing output; batch blocked.')
