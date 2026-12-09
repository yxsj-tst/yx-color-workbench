"""Process-only merge preflight. No merge, comment creation or authorization minting."""
import hashlib
import json
import re
from repo_checks import pairs, reject_constant

REPO = 'yxsj-tst/yx-color-workbench'
REPO_ID = 1476713231
OWNER_ID = 346099235
MARKER = '<!-- yx-cwb-gate:v1 -->\n'
SCHEMA = 'yx-cwb.merge-attestation.v1'
JOB_STEPS = {
    'portable': 'Run python -B tools/ci/run_checks.py --suite portable',
    'product': 'Run product test suite',
    'windows': 'Run python -B tools/ci/run_checks.py --suite windows',
    'native (30.0.0, 34ef67e212f24a085a63705a0ab81e3401c8eca4)': 'Compile pinned native prototype',
    'native (33.0.3, f2aa9ce69caa7239ef26660b5889de4f53d9880e)': 'Compile pinned native prototype',
    'ci-gate': 'Require every dependency to succeed',
}
COMMON = {'schema','kind','repository_id','pr','head_sha','base_sha','task_id','implementation_context'}
SHA = re.compile(r'[0-9a-f]{40}')
HASH = re.compile(r'[0-9a-f]{64}')
CONTEXT = re.compile(r'[A-Za-z0-9_.:-]{3,128}')

class GateError(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise GateError(message)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def decode(text):
    return json.loads(text,object_pairs_hook=pairs,parse_constant=reject_constant)

def parse_attestation(comment, kind, pr):
    require(type(comment['id']) is int and comment['id']>0 and type(comment['user']['id']) is int and comment['user']['id']==OWNER_ID and comment['user']['type']=='User','untrusted attestor')
    require(comment['issue_url']==f'https://api.github.com/repos/{REPO}/issues/{pr["number"]}','comment belongs to another PR')
    body=comment['body'];require(type(body) is str and len(body.encode())<=65536 and body.startswith(MARKER),'invalid attestation envelope')
    payload=decode(body[len(MARKER):])
    fields=COMMON|({'context','decision','evidence'} if kind in ('review','qa') else {'decision','review_comment_id','qa_comment_id','review_body_sha256','qa_body_sha256'})
    require(type(payload) is dict and set(payload)==fields,'missing/extra attestation fields')
    require(payload['schema']==SCHEMA and payload['kind']==kind,'wrong attestation version/kind')
    require(type(payload['repository_id']) is int and payload['repository_id']==REPO_ID,'wrong attestation repo')
    require(type(payload['pr']) is int and payload['pr']==pr['number'],'wrong attestation PR')
    require(payload['head_sha']==pr['head']['sha'] and payload['base_sha']==pr['base']['sha'],'stale attestation head/base')
    require(type(payload['task_id']) is str and re.fullmatch(r'[A-Z][A-Za-z0-9-]{1,63}',payload['task_id']),'invalid task')
    require(type(payload['implementation_context']) is str and CONTEXT.fullmatch(payload['implementation_context']),'invalid author context')
    if kind in ('review','qa'):
        require(payload['decision']=='pass','assessment not passed')
        require(type(payload['context']) is str and CONTEXT.fullmatch(payload['context']) and payload['context']!=payload['implementation_context'],'self assessment')
        e=payload['evidence'];require(type(e) is dict and set(e)=={'path','sha256'},'invalid evidence reference')
        path=e['path'];require(type(path) is str and re.fullmatch(r'docs/engineering/evidence/[A-Za-z0-9_/-]+\.json',path) and '..' not in path,'unsafe evidence path')
        require(type(e['sha256']) is str and HASH.fullmatch(e['sha256']),'invalid evidence digest')
    else:
        require(payload['decision']=='approve-merge','merge not authorized')
        for key in ('review_comment_id','qa_comment_id'):
            require(type(payload[key]) is int and payload[key]>0,'invalid signed comment ID')
        for key in ('review_body_sha256','qa_body_sha256'):
            require(type(payload[key]) is str and HASH.fullmatch(payload[key]),'invalid signed body hash')
    return payload

def assess_evidence(payload, raw):
    require(type(raw) is bytes and 0<len(raw)<=1_000_000 and digest(raw)==payload['evidence']['sha256'],'report absent or hash changed')
    report=decode(raw.decode('utf-8'))
    fields={'schema','task_id','role','implementation_context','context','independence','decision','open_findings','acceptance'}
    require(type(report) is dict and set(report)==fields,'invalid report shape')
    require(report['schema']=='yx-cwb.assessment.v1' and report['task_id']==payload['task_id'] and report['role']==payload['kind'],'report task/role mismatch')
    require(report['implementation_context']==payload['implementation_context'] and report['context']==payload['context'],'report context mismatch')
    require(report['independence']=='independent' and report['decision']=='pass','report is self-review or not passed')
    require(type(report['open_findings']) is int and report['open_findings']==0,'unresolved report findings')
    require(type(report['acceptance']) is list and report['acceptance'],'empty acceptance evidence')
    ids=[]
    for item in report['acceptance']:
        require(type(item) is dict and set(item)=={'id','result','evidence'},'invalid acceptance item')
        require(type(item['id']) is str and re.fullmatch(r'AC-[0-9]{2,3}',item['id']),'invalid acceptance ID')
        require(item['result']=='pass' and type(item['evidence']) is str and item['evidence'].strip(),'acceptance not passed/evidenced')
        ids.append(item['id'])
    require(len(ids)==len(set(ids)),'duplicate acceptance IDs')
    return set(ids)

def evaluate(snapshot):
    blockers=[];pr=snapshot['pr'];run=snapshot.get('run')
    def check(ok,code):
        if not ok:blockers.append(code)
    check(snapshot['repo']['id']==REPO_ID,'repository_identity')
    check(pr['state']=='open','pr_not_open');check(pr['draft'] is False,'pr_is_draft')
    check(pr['base']['repo']['id']==REPO_ID and pr['head']['repo']['id']==REPO_ID,'foreign_repository')
    check(pr['base']['ref']=='main','base_not_main');check(pr['head']['ref'].startswith('codex/'),'unexpected_head_branch')
    check(bool(SHA.fullmatch(pr['head']['sha'])) and bool(SHA.fullmatch(pr['base']['sha'])),'invalid_commit')
    check(pr['mergeable'] is True,'mergeability_not_confirmed')
    check(snapshot['compare'] in ('ahead','identical'),'base_not_in_head')
    check(snapshot['unresolved_threads']==0,'unresolved_review_threads')
    check(not snapshot['changes_requested'],'changes_requested')
    check(snapshot['native_review_decision'] in (None,'APPROVED'),'native_review_not_satisfied')
    if not run:
        blockers.append('current_PR_CI_missing')
    else:
        check(run['head_sha']==pr['head']['sha'] and run['head_repository']['id']==REPO_ID,'CI_wrong_head_or_repository')
        check(run['event']=='pull_request' and run['path']=='.github/workflows/ci.yml','CI_wrong_event_or_workflow')
        check(any(p['number']==pr['number'] and p['head']['sha']==pr['head']['sha'] and p['base']['sha']==pr['base']['sha'] for p in run['pull_requests']),'CI_wrong_PR_or_base')
        check(run['status']=='completed' and run['conclusion']=='success','CI_not_successful')
        jobs=snapshot['jobs']
        for name,step_name in JOB_STEPS.items():
            selected=[j for j in jobs if j['name']==name]
            check(len(selected)==1,'CI_missing_or_duplicate_job:'+name)
            if len(selected)==1:
                job=selected[0];check(job['status']=='completed' and job['conclusion']=='success','CI_job_not_successful:'+name)
                selected_steps=[s for s in job['steps'] if s['name']==step_name]
                check(len(selected_steps)==1 and selected_steps[0]['status']=='completed' and selected_steps[0]['conclusion']=='success','CI_required_step_not_successful:'+name)
    parsed={}
    for kind in ('review','qa','authorization'):
        comment=snapshot['comments'].get(kind)
        if not comment:
            blockers.append(kind+'_attestation_missing');continue
        try:
            payload=parse_attestation(comment,kind,pr)
            if kind in ('review','qa'):
                ids=assess_evidence(payload,snapshot['evidence'].get(kind))
                parsed[kind]=(payload,comment,ids)
            else:parsed[kind]=(payload,comment,set())
        except (ValueError,KeyError,TypeError,UnicodeError) as error:
            blockers.append(kind+'_invalid:'+str(error))
    if len(parsed)==3:
        review,rc,ri=parsed['review'];qa,qc,qi=parsed['qa'];approval,_,_=parsed['authorization']
        check(review['context']!=qa['context'],'review_QA_same_context')
        check(ri==qi,'review_QA_acceptance_mismatch')
        check(len({p[0]['task_id'] for p in parsed.values()})==1 and len({p[0]['implementation_context'] for p in parsed.values()})==1,'attestation_scope_mismatch')
        check(approval['review_comment_id']==rc['id'] and approval['qa_comment_id']==qc['id'],'authorization_wrong_signoffs')
        check(approval['review_body_sha256']==digest(rc['body'].encode()) and approval['qa_body_sha256']==digest(qc['body'].encode()),'authorization_signoffs_edited')
    return {'status':'blocked' if blockers else 'eligible_for_manual_merge','blockers':blockers,'repository':REPO,'pr':pr['number'],'head_sha':pr['head']['sha'],'base_sha':pr['base']['sha'],'CI_run_id':run['id'] if run else None,'merge_executed':False,'signoff_references':{k:{'comment_id':v[1]['id'],'body_sha256':digest(v[1]['body'].encode())} for k,v in parsed.items() if k in ('review','qa')},'authority':'advisory_process_guard_owner_attestations_not_server_protection'}
