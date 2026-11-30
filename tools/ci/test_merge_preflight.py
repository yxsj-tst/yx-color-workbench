"""Synthetic boundary cases; no fixture represents an actual owner approval."""
import copy
import json
import unittest
from merge_policy import REPO, REPO_ID, OWNER_ID, SCHEMA, MARKER, JOB_STEPS, digest, evaluate
from merge_preflight import fingerprint, GitHub, GateError

HEAD='a'*40
BASE='b'*40

def sample():
    pr={'number':7,'state':'open','draft':False,'mergeable':True,'base':{'ref':'main','sha':BASE,'repo':{'id':REPO_ID}},'head':{'ref':'codex/eng-test','sha':HEAD,'repo':{'id':REPO_ID}}}
    run={'id':99,'run_attempt':2,'path':'.github/workflows/ci.yml','head_sha':HEAD,'head_repository':{'id':REPO_ID},'event':'pull_request','status':'completed','conclusion':'success','pull_requests':[{'number':7,'head':{'sha':HEAD},'base':{'sha':BASE}}]}
    s={'repo':{'id':REPO_ID},'pr':pr,'run':run,'jobs':[{'name':name,'status':'completed','conclusion':'success','steps':[{'name':step,'status':'completed','conclusion':'success'}]} for name,step in JOB_STEPS.items()],'compare':'ahead','unresolved_threads':0,'native_review_decision':None,'changes_requested':False,'comments':{},'evidence':{}}
    common=dict(schema=SCHEMA,repository_id=REPO_ID,pr=7,head_sha=HEAD,base_sha=BASE,task_id='ENG-TEST',implementation_context='author-context')
    for i,kind in enumerate(('review','qa'),11):
        context=kind+'-context'
        report=dict(schema='yx-cwb.assessment.v1',task_id='ENG-TEST',role=kind,implementation_context='author-context',context=context,independence='independent',decision='pass',open_findings=0,acceptance=[dict(id='AC-01',result='pass',evidence='synthetic execution evidence')])
        raw=json.dumps(report,sort_keys=True).encode();s['evidence'][kind]=raw
        payload=dict(common,kind=kind,context=context,decision='pass',evidence=dict(path='docs/engineering/evidence/'+kind+'.json',sha256=digest(raw)))
        s['comments'][kind]=dict(id=i,user={'id':OWNER_ID,'type':'User'},issue_url=f'https://api.github.com/repos/{REPO}/issues/7',body=MARKER+json.dumps(payload,sort_keys=True))
    approval=dict(common,kind='authorization',decision='approve-merge',review_comment_id=11,qa_comment_id=12,review_body_sha256=digest(s['comments']['review']['body'].encode()),qa_body_sha256=digest(s['comments']['qa']['body'].encode()))
    s['comments']['authorization']=dict(id=13,user={'id':OWNER_ID,'type':'User'},issue_url=f'https://api.github.com/repos/{REPO}/issues/7',body=MARKER+json.dumps(approval,sort_keys=True))
    return s

def change_payload(s,kind,**changes):
    c=s['comments'][kind];p=json.loads(c['body'][len(MARKER):]);p.update(changes);c['body']=MARKER+json.dumps(p,sort_keys=True)

def change_report(s,kind,**changes):
    r=json.loads(s['evidence'][kind]);r.update(changes);raw=json.dumps(r,sort_keys=True).encode();s['evidence'][kind]=raw
    p=json.loads(s['comments'][kind]['body'][len(MARKER):]);p['evidence']['sha256']=digest(raw);s['comments'][kind]['body']=MARKER+json.dumps(p,sort_keys=True)

class PreflightTests(unittest.TestCase):
    def assert_blocked(self,s,code=None):
        r=evaluate(s);self.assertEqual(r['status'],'blocked');self.assertFalse(r['merge_executed'])
        if code:self.assertTrue(any(code in x for x in r['blockers']),r)

    def test_synthetic_complete_case_only_allows_manual_merge(self):
        r=evaluate(sample());self.assertEqual(r['status'],'eligible_for_manual_merge');self.assertEqual(r['blockers'],[]);self.assertFalse(r['merge_executed'])

    def test_no_signoffs_blocks_even_with_green_CI(self):
        s=sample();s['comments']={};self.assert_blocked(s,'attestation_missing')

    def test_pr_state_draft_base_branch_conflict_or_stale_base(self):
        for field,value,code in [('state','closed','pr_not_open'),('draft',True,'pr_is_draft'),('mergeable',None,'mergeability'),('mergeable',False,'mergeability')]:
            with self.subTest(field=field,value=value):
                s=sample();s['pr'][field]=value;self.assert_blocked(s,code)
        s=sample();s['pr']['base']['ref']='codex/parent';self.assert_blocked(s,'base_not_main')
        s=sample();s['compare']='diverged';self.assert_blocked(s,'base_not_in_head')

    def test_wrong_repository_or_unexpected_branch(self):
        s=sample();s['repo']['id']+=1;self.assert_blocked(s,'repository_identity')
        s=sample();s['pr']['head']['repo']['id']+=1;self.assert_blocked(s,'foreign_repository')
        s=sample();s['pr']['head']['ref']='main';self.assert_blocked(s,'unexpected_head_branch')

    def test_unresolved_discussion_or_change_request_blocks(self):
        s=sample();s['unresolved_threads']=1;self.assert_blocked(s,'unresolved_review_threads')
        s=sample();s['changes_requested']=True;self.assert_blocked(s,'changes_requested')
        for decision in ('CHANGES_REQUESTED','REVIEW_REQUIRED','UNKNOWN'):
            s=sample();s['native_review_decision']=decision;self.assert_blocked(s,'native_review_not_satisfied')

    def test_missing_failed_cancelled_skipped_or_pending_CI(self):
        s=sample();s['run']=None;self.assert_blocked(s,'CI_missing')
        for state in ('failure','cancelled','skipped','neutral',None):
            with self.subTest(state=state):
                s=sample();s['run']['conclusion']=state;self.assert_blocked(s,'CI_not_successful')
        s=sample();s['run']['status']='in_progress';self.assert_blocked(s,'CI_not_successful')

    def test_CI_wrong_source_head_base_PR_event_workflow(self):
        for field,value in [('head_sha','c'*40),('event','push'),('path','.github/workflows/fake.yml')]:
            s=sample();s['run'][field]=value;self.assert_blocked(s,'CI_wrong')
        s=sample();s['run']['head_repository']['id']=1;self.assert_blocked(s,'CI_wrong')
        for field in ('head','base'):
            s=sample();s['run']['pull_requests'][0][field]['sha']='c'*40;self.assert_blocked(s,'CI_wrong_PR_or_base')
        s=sample();s['run']['pull_requests'][0]['number']=9;self.assert_blocked(s,'CI_wrong_PR_or_base')

    def test_required_jobs_and_actual_steps_must_pass(self):
        s=sample();s['jobs'].pop();self.assert_blocked(s,'missing_or_duplicate')
        s=sample();s['jobs'].append(copy.deepcopy(s['jobs'][0]));self.assert_blocked(s,'missing_or_duplicate')
        for state in ('failure','cancelled','skipped',None):
            s=sample();s['jobs'][0]['conclusion']=state;self.assert_blocked(s,'CI_job_not_successful')
            s=sample();s['jobs'][0]['steps'][0]['conclusion']=state;self.assert_blocked(s,'CI_required_step')
        s=sample();s['jobs'][0]['steps']=[];self.assert_blocked(s,'CI_required_step')

    def test_untrusted_issuer_other_PR_or_stale_subject(self):
        for kind in ('review','qa','authorization'):
            s=sample();s['comments'][kind]['user']['id']=1;self.assert_blocked(s,'untrusted attestor')
            s=sample();s['comments'][kind]['issue_url']=s['comments'][kind]['issue_url'].replace('/7','/8');self.assert_blocked(s,'another PR')
            for field,value in [('repository_id',1),('pr',8),('head_sha','c'*40),('base_sha','c'*40)]:
                s=sample();change_payload(s,kind,**{field:value});self.assert_blocked(s,kind+'_invalid')

    def test_extra_fields_duplicate_keys_and_bad_schema_rejected(self):
        s=sample();change_payload(s,'review',passed=True);self.assert_blocked(s,'extra attestation')
        s=sample();change_payload(s,'qa',schema='unknown');self.assert_blocked(s,'version/kind')
        s=sample();s['comments']['review']['body']=s['comments']['review']['body'][:-1]+',"kind":"review"}';self.assert_blocked(s,'duplicate JSON')

    def test_local_pass_missing_or_changed_report_is_not_enough(self):
        s=sample();s['evidence'].pop('review');self.assert_blocked(s,'report absent')
        s=sample();s['evidence']['qa']+=b' ';self.assert_blocked(s,'hash changed')
        for path in ('../qa.json','docs/engineering/evidence/../qa.json','https://x/qa.json','docs/engineering/evidence/%2e.json'):
            s=sample();p=json.loads(s['comments']['review']['body'][len(MARKER):]);p['evidence']['path']=path;change_payload(s,'review',evidence=p['evidence']);self.assert_blocked(s,'unsafe evidence')

    def test_self_review_not_passed_or_unresolved_findings_rejected(self):
        s=sample();change_payload(s,'review',context='author-context');self.assert_blocked(s,'self assessment')
        for change in ({'independence':'self_review'},{'decision':'pending'},{'open_findings':1},{'open_findings':False},{'acceptance':[]}):
            s=sample();change_report(s,'qa',**change);self.assert_blocked(s,'qa_invalid')
        s=sample();change_report(s,'qa',acceptance=[dict(id='AC-01',result='not_run',evidence='not run')]);self.assert_blocked(s,'acceptance not passed')

    def test_approval_cannot_replay_edited_signoffs_or_wrong_decision(self):
        s=sample();change_payload(s,'authorization',decision='pending');self.assert_blocked(s,'merge not authorized')
        s=sample();change_payload(s,'authorization',review_comment_id=99);self.assert_blocked(s,'wrong_signoffs')
        s=sample();s['comments']['qa']['body']+=' ';self.assert_blocked(s,'signoffs_edited')
        s=sample();change_payload(s,'authorization',review_comment_id=True);self.assert_blocked(s,'invalid signed comment ID')

    def test_scope_and_acceptance_must_match_across_roles(self):
        s=sample();change_payload(s,'authorization',task_id='ENG-OTHER');self.assert_blocked(s,'scope_mismatch')
        s=sample();change_report(s,'qa',acceptance=[dict(id='AC-02',result='pass',evidence='synthetic')]);self.assert_blocked(s,'acceptance_mismatch')

    def test_fingerprint_detects_head_base_CI_attempt_and_signoff_change(self):
        first=sample();baseline=fingerprint(first)
        for mutate in (lambda s:s['pr']['head'].update(sha='d'*40),lambda s:s['pr']['base'].update(sha='d'*40),lambda s:s['run'].update(run_attempt=3),lambda s:s['comments']['qa'].update(body='changed')):
            s=sample();mutate(s);self.assertNotEqual(fingerprint(s),baseline)

    def test_live_entry_rejects_a_state_change_between_two_reads(self):
        import io
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from merge_preflight import main
        first=sample();second=sample();second['pr']['head']['sha']='d'*40
        with patch('sys.argv',['merge_preflight','--pr','7']),patch('merge_preflight.collect',side_effect=[first,second]),redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(),2)
        self.assertIn('remote_state_changed_during_check',output.getvalue())

    def test_live_entry_API_error_never_reuses_old_success(self):
        import io
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from merge_preflight import main
        with patch('sys.argv',['merge_preflight','--pr','7']),patch('merge_preflight.collect',side_effect=GateError('API unavailable')),redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(),2)
        self.assertFalse(json.loads(output.getvalue())['merge_executed'])

    def test_live_entry_has_no_merge_or_local_snapshot_override(self):
        import io
        from contextlib import redirect_stderr
        from unittest.mock import patch
        from merge_preflight import main
        for flag in ('--merge','--approve','--force','--snapshot'):
            with self.subTest(flag=flag),patch('sys.argv',['merge_preflight','--pr','7',flag]),redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code,2)

    def test_collector_selects_newer_failure_not_older_success(self):
        from merge_preflight import collect
        s=sample();older=copy.deepcopy(s['run']);newer=copy.deepcopy(older);newer.update(id=100,conclusion='failure')
        class Fake:
            def get(self,path):
                if path.endswith('/pulls/7'):return s['pr']
                if '/compare/' in path:return {'status':'ahead'}
                return s['repo']
            def pages(self,path,key=None):
                if '/actions/runs?' in path:return [newer,older]
                if '/jobs?' in path:return s['jobs']
                return []
            def threads(self,number):return {'unresolved':0,'decision':None}
        snapshot=collect(Fake(),7,dict(review=None,qa=None,authorization=None))
        self.assertEqual(snapshot['run']['id'],100)
        self.assert_blocked(snapshot,'CI_not_successful')

    def test_read_only_transport_allows_repository_root_GET(self):
        from unittest.mock import patch
        api=GitHub()
        with patch.object(api,'command',return_value={'id':REPO_ID}) as command:
            self.assertEqual(api.get('repos/'+REPO)['id'],REPO_ID)
            self.assertEqual(command.call_args.args[0][:3],['api','--method','GET'])

    def test_paginated_transport_keeps_GET_path_before_safe_options(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        api=GitHub()
        with patch('merge_preflight.subprocess.run',return_value=SimpleNamespace(returncode=0,stdout='[[]]',stderr='')) as command:
            self.assertEqual(api.pages('repos/'+REPO+'/pulls/7/reviews?per_page=100'),[])
            self.assertEqual(command.call_args.args[0][1:5],['api','--method','GET','repos/'+REPO+'/pulls/7/reviews?per_page=100'])

    def test_transport_refuses_mutations_before_subprocess(self):
        from unittest.mock import patch
        from merge_preflight import THREAD_QUERY
        with patch('merge_preflight.subprocess.run') as command:
            for args in (['api','--method','POST','repos/'+REPO+'/pulls/7/merge'],['api','graphql','-f','query=mutation{danger}'],['api','--method','GET','repos/'+REPO,'--method','POST'],['api','graphql','-f','query='+THREAD_QUERY,'-f','query=mutation{danger}']):
                with self.assertRaises(GateError):GitHub().command(args)
            command.assert_not_called()

    def test_read_only_transport_rejects_foreign_endpoint(self):
        with self.assertRaises(GateError):GitHub().get('https://example.com/metadata')

if __name__=='__main__':unittest.main()
