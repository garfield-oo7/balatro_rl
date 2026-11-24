from copy import deepcopy
from pathlib import Path
import gzip, hashlib, json, os, sys
from tempfile import TemporaryDirectory
import round32_capture as RC
import round32_check as C
import round32_dispatch as D
import round32_phase1 as P
import round32_rules as R

def result(name, ok):
    print(name, 'PASS' if ok else 'FAIL', flush=True)

S=Path('/home/lostcase/.t3/worktrees/balatro_rl/t3-7b5c985d-50fade9b2edbcbe6/runs/round32_fixc_smoke/walk13')
key=(1,980607)
real = C.accepted_snapshot(S,recheck_coverage=True)
off,on=(real['games'][cell][key] for cell in ('off','on'))
g=on['line']
result('saved_identity_archive_onoff_coverage', not C.archive_failures(key,g) and
       not C.onoff_failures('saved',off['line'],g) and not any(on['coverage']['fields'].values()))
cap=C.load_capture(g,on['capture_dir'])
obj=C._Game(key,g,cap,RC.anchors_for(*key))
expected=C._rebuild(obj)

def compare(modified):
    out={f:[] for f in C.COVERAGE_FIELDS}
    x=C._Game(key,g,modified,obj.anchors)
    C._compare(x,expected,out)
    return out

m=deepcopy(cap); m['records']['decisions'][0]['nested_forbidden']='<missing>'
result('reject_literal_missing_sentinel_on_extra_key', bool(compare(m)['decisions']))
m=deepcopy(cap); m['records']['decisions'][0]['targeting']['new_constraint']=False
result('reject_extra_target_constraint', bool(compare(m)['masks']))
m=deepcopy(cap); m['records']['r_pairs'][0]['r']=9e9
result('reject_changed_r_pair_statistic', bool(compare(m)['firings']))

with TemporaryDirectory(dir='/tmp/round32_cr_sol3') as wd:
    t=Path(wd)
    p=t/'public'/'x.gz'; p.parent.mkdir()
    doc=deepcopy(cap['public'])
    r=next(v for v in doc['records'] if 'areas/jokers' in v['parts'] and doc['blobs'][v['parts']['areas/jokers']])
    path='areas/jokers'; old=r['parts'][path]
    cards=deepcopy(doc['blobs'][old]); cards[0]['ability']['extra']={'unlisted_counter_key': 42}
    digest=RC.sha(cards); doc['blobs'][digest]=cards; r['parts'][path]=digest
    if not any(old in q['parts'].values() for q in doc['records']):
        del doc['blobs'][old]
    p.write_bytes(gzip.compress(json.dumps(doc).encode()))
    try:
        RC.load_public(p)
    except PermissionError:
        result('reject_unlisted_extra_scalar_field', True)
    else:
        result('reject_unlisted_extra_scalar_field', False)
    result('reject_unlisted_dynamic_edition', bool(RC.shape_failures(
        {'type':'unlisted', 'unlisted':True}, 'edition', 'edition')))

    out=t/'production'; led=t/'host.jsonl'; out.mkdir()
    bind={'mode':'production','platform':'linux','head':'test-head','host_ledger':str(led)}
    (out/'launch.json').write_text(json.dumps(bind))
    (out/'manifest.json').write_text(json.dumps(dict(bind,run_id='r1', complete=False,closed='deadline')))
    for sub in ('ckpt','capture','coverage'):
        (out/sub).symlink_to(S/'on'/sub, target_is_directory=True)
    rr=dict(on['ledger'],cell='census',run_id='r1')
    (out/'ledger.jsonl').write_text(json.dumps(rr)+'\n')
    def h(event, rid, **extra):
        D.append_ledger(led,dict(event=event,run_id=rid,host='linux:test',head='test-head',out=str(out),**extra))
    h('start','r1'); h('stop','r1',closed='deadline')
    snap=C.accepted_snapshot(out,recheck_coverage=True)
    ad=P.adapt(snap)
    loaded=P.default_load(ad.games[key], C.sample()[key])
    loaded['coverage']=ad.games[key].coverage
    result('real_payload_adapter_and_load', len(ad.games)==1 and len(loaded['states'])==len(loaded['records']['decisions']))
    try:
        _, exits=R.game_readout(loaded)
    except (ValueError,KeyError,TypeError) as e:
        print('saved_checked_readout FAIL',type(e).__name__,flush=True)
    else:
        result('saved_checked_readout', all(x['reconciled'] for x in exits))
        # Compare conserved winners' archived details without exposing any statistics.
        p0=next((f for f in loaded['records']['rr_firings'] if f['evals'][0]['eval']['sell_key']), None)
        if p0:
            m=deepcopy(loaded); f=next(f for f in m['records']['rr_firings'] if f['key']==p0['key'])
            ep=f['evals'][0]['eval']; candidates=[p for p in m['records']['r_pairs'] if
                 p['firing']==f['key'] and p['k']==0 and (p['i'],p['slot'])==(ep['sell_index'],ep['buy_slot'])]
            candidates[0]['r']=9e9
            _, ex=R.game_readout(m)
            result('reject_changed_best_pair_stat_in_readout', not next(x for x in ex if x['firing']==f['key'])['reconciled'])
    h('start','settled'); h('settle','settled',active_seconds=23)
    try:
        C.accepted_snapshot(out)
    except ValueError:
        result('settled_launch_closes_snapshot',False)
    else:
        result('settled_launch_closes_snapshot',True)
    (out/'manifest.json').write_text(json.dumps(dict(bind,run_id='r1',complete=False,closed='interrupted')))
    led.write_text('\n'.join(led.read_text().splitlines()[:2])+'\n')
    ss=C.accepted_snapshot(out)
    result('checker_rejects_unapproved_interrupted_prefix', ss['doc']['disposition']!='interrupted')
    try:
        P.adapt(ss)
    except P.Refused:
        result('driver_refuses_every_interrupted_prefix',True)

    docs={'round32':{'capture':True,'parts':{'records':{'file':'r','sha256':hashlib.sha256(b'bad').hexdigest()}}}}
    bad=[]
    for folder in ('stage','published'):
        d=t/folder;d.mkdir();(d/'r').write_bytes(b'bad')
        try:
            C.load_capture(docs,d)
        except C.CaptureUnreadable as e:
            bad.append(str(e))
    result('unreadable_coverage_evidence_independent_of_relocation', bad[0]==bad[1])

# Two offers can share a feasible row even when only one is its feasible owner.
w=R.Walk((9,17), [R.Candidate((1,5),True,10), R.Candidate((2,4),True,20), R.Candidate((4,),False,30)],
         {i:(9+i,9+i) for i in [1,2,4,5]})
result('competing_offers_exclusive_first_rows', w.first_rows==[1,2,4])
result('competing_offers_only_feasible_owners', R._feasible_first(w.candidates,w.candidates[1],4)
       and not R._feasible_first(w.candidates,w.candidates[2],4))
m=deepcopy(cap)
orphan=deepcopy(m['public']['records'][-1])
orphan['key'][2]+=10_000
m['public']['records'].append(orphan)
f=C.coverage_failures(key,g,m)
result('reject_artifact_record_with_no_matching_decision_or_hidden_boundary', any(f.values()))
