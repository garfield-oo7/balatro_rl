from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib, json, os, socket
import round32_check as C
import round32_dispatch as D
import round32_rules as R

def result(n, ok):
    print(n, 'PASS' if ok else 'FAIL')

with TemporaryDirectory(dir='/tmp/round32_cr_sol3') as wd:
    top=Path(wd)
    out=top/'identity'; out.mkdir()
    led=top/'host.jsonl'
    models={1:'m1',2:'m2',3:'m3'}
    lists=D.list_pins()
    bind={'mode':'identity','platform':'linux','head':'head','models':{str(k):v for k,v in models.items()},
          'host_ledger':str(led), 'list_sha256':lists, 'walk':None}
    (out/'launch.json').write_text(json.dumps(bind))
    (out/'manifest.json').write_text(json.dumps(dict(bind,run_id='r1',complete=True, closed='complete')))
    D.append_ledger(led,dict(event='start',run_id='r1',mode='production',head='head',host='linux:unrelated',out=str(out)))
    D.append_ledger(led,dict(event='stop',run_id='r1',mode='production',closed='error',active_seconds=0,
                             host='linux:unrelated',out=str(out)))
    for cell in ('off','on'):
        for key in D.identity_keys():
            job=D.Job(*key,cell)
            wd=top/'staged'/cell/f'{key[0]}-{key[1]}'; wd.mkdir(parents=True)
            f=wd/f'{key[0]}-{key[1]}.jsonl'
            raw=json.dumps({'row':{'seed':key[1]},'reset_hash':'0'*64,'trace':[],
                            'round32':{'capture':job.capture,'parts':{}}}).encode()
            f.write_bytes(raw)
            if job.capture:
                (wd/'coverage.json').write_text(json.dumps({'copy':key[0],'deal':key[1],
                     'record_sha256':hashlib.sha256(raw).hexdigest(),'fields':C.coverage_failures(key,json.loads(raw),None)}))
            D.append_ledger(out/'ledger.jsonl',D.publish(out,job,dict(copy=key[0],deal=key[1],file=str(f),cell=cell,
                                                                   run_id='r1',status='pass')))
    bad, _=D.certification(out,'linux','head',models,lists,led)
    result('refuse_equal_non_archive_lines_with_wrong_mode_error_stop',bool(bad))
    # Keep the manifest claiming complete while the last launch was interrupted.
    D.append_ledger(led,dict(event='start',run_id='r2',mode='identity',head='head',host='linux:unrelated',out=str(out)))
    D.append_ledger(led,dict(event='stop',run_id='r2',mode='identity',closed='interrupted',active_seconds=1,
                             host='linux:unrelated',out=str(out)))
    result('refuse_stale_manifest_after_later_closed_attempt',bool(D.certification(out,'linux','head',models,lists,led)[0]))

    h=top/'canonical.jsonl'; wrong=top/'same-dir.jsonl'
    old_host=f'linux:{socket.gethostname()}'
    D.append_ledger(h, dict(event='charge',host=old_host,source_sha256='charged',t=1,active_seconds=10))
    rp=top/'reprice';rp.write_bytes(b'reprice')
    cap={'schema':D.RECEIPT_SCHEMA,'platform':'linux','head':'head','hard_hours':22,
         'forecast_hours':12,'models':{str(k):v for k,v in models.items()},'list_sha256':lists,
         'host_ledger':str(h),'host':'linux:wrong-host','made_at':10,'charged':[],
         'reprice':{'file':str(rp),'sha256':hashlib.sha256(rp.read_bytes()).hexdigest()},
         'identity':[{'platform':'linux','out':str(out),'snapshot_digest':'a','ledger_sha256':'b'}]}
    cb=json.dumps(cap).encode()
    with patch.object(D,'HOST_LEDGER',h), patch.object(D,'certification',return_value=([],{'snapshot_digest':'a','ledger_sha256':'b'})):
        result('refuse_arbitrary_cross_host_ledger_name',bool(D.ledger_failures(wrong,'mac','linux')))
        result('refuse_receipt_that_selects_a_foreign_host_to_omit_charges',bool(D.receipt_failures(cb,hashlib.sha256(cb).hexdigest(),
               'linux',22,12,'head',h,models)))

# Rule K11's unrestricted readout encounters an earlier illegal voucher and a later legal one.
# The first legal voucher should be selected at this point.
rule_row={'shelf':[{'area':'shop_vouchers','slot':0,'key':'v_seed_money','sort_id':1,'cost':10},
                   {'area':'shop_vouchers','slot':1,'key':'v_grabber','sort_id':2,'cost':10}],
          'phase':'shop','dollars':40,'consumables_held':0,'consumable_slots':2,
          'targeting':{'type_mask':'1'*24,'entity_masks':{'12':'01'}}}
with patch.object(R,'entity_legal',side_effect=lambda _,_t,e: e==1):
    ev=R._purchase(R.K11_ANY,rule_row,{}, {})
    result('unrestricted_voucher_walk_skips_illegal_first_offer',ev.offer==2 and ev.legal is True)

# Only one of the two candidates at row 4 can actually be first at that row.
w=R.Walk((9,17), [R.Candidate((1,5),True,10), R.Candidate((2,4),True,20), R.Candidate((4,),False,30)],
         {i:(9+i,9+i) for i in [1,2,4,5]})
g={'records':{'decisions':[{'shelf':[{'sort_id':10,'key':'v_grabber'},
                                     {'sort_id':20,'key':'v_seed_money'},
                                     {'sort_id':30,'key':'v_blank'}]}]}}
with patch.object(R,'walk',return_value=w):
    result('voucher_share_uses_feasible_owner_of_shared_anchor', R._first_voucher_keys(g,'mid')=={'v_grabber','v_seed_money'})

from test_round32_dispatch import sim_disp, Sim
s=Sim({1:2,2:2})
prior_start = s.start
def broken_send(w,job):
    if job.deal==2:
        raise BrokenPipeError('simulated worker exit at send')
    prior_start(w,job)
s.start=broken_send
summ=sim_disp(s,[D.Job(1,i,'block') for i in (1,2)],workers=2,deadline=None).run()
result('broken_worker_send_immediately_interrupts_and_terminates_existing_work',
       summ['closed']=='interrupted' and s.terminated==[1])

import round32_capture as RC
import rust_scripted_shop as RSS
with TemporaryDirectory(dir='/tmp/round32_cr_sol3') as wd:
    fake=Path(wd)/'replay.tsv'
    RC.anchors_for(1, 980607)  # prime the real memo
    fake.write_text('changed after the pre-gate pin check\n')
    real=RSS.round32_list_path
    with patch.object(RSS,'round32_list_path',side_effect=lambda n: fake if n=='rr78_replay20' else real(n)):
        try:
            RC.anchors_for(1, 980607)
        except SystemExit:
            result('refuse_later_fixture_list_change_at_fixture_read',True)
        else:
            result('refuse_later_fixture_list_change_at_fixture_read',False)

r={'kind':'b','scripted_exclusions':{'next':'stop:floor'},'resolved':{'type':RC.SWAP_L,'index':0,'rule':'AO'}}
result('rr78_stop_does_not_attribute_following_ao_action_to_rr78',
       R.scripted_decision(r,R.scripted_context(r,None),RC.SWAP_L,1,None,0)!='taken')
