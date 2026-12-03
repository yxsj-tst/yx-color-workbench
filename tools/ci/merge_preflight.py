"""Fetch live GitHub state and report a dry-run decision. Never merges or writes GitHub."""
import argparse
import base64
from datetime import datetime, timezone
import json
import subprocess
import sys
from urllib.parse import quote
from merge_policy import REPO, JOB_STEPS, GateError, decode, digest, evaluate, parse_attestation, require

PREFIX='repos/'+REPO
THREAD_QUERY='query($owner:String!,$name:String!,$number:Int!,$cursor:String){repository(owner:$owner,name:$name){pullRequest(number:$number){reviewDecision reviewThreads(first:100,after:$cursor){nodes{isResolved}pageInfo{hasNextPage endCursor}}}}}'

class GitHub:
    def command(self,args):
        if args[:2]==['api','graphql']:
            tail=args[2:];require(len(tail)%2==0,'invalid query arguments')
            fields={}
            for flag,value in zip(tail[::2],tail[1::2]):
                name,separator,data=value.partition('=')
                require(separator and name not in fields and name in ('query','owner','name','number','cursor'),'duplicate/unknown query field')
                require(flag==('-F' if name=='number' else '-f'),'invalid query flag')
                fields[name]=data
            owner,name=REPO.split('/')
            require(fields.get('query')==THREAD_QUERY and fields.get('owner')==owner and fields.get('name')==name,'only the fixed read-only query is allowed')
            require(fields.get('number','').isascii() and fields.get('number','').isdigit() and int(fields['number'])>0,'invalid query PR')
        else:
            require(args[:3]==['api','--method','GET'],'write API forbidden')
            require(len(args)>3 and (args[3]==PREFIX or args[3].startswith(PREFIX+'/')),'foreign API path')
            require(args[4:] in ([],['--paginate','--slurp']),'unexpected API option')
        try:
            p=subprocess.run(['gh',*args,'-H','Cache-Control: no-cache'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',timeout=40)
            require(p.returncode==0,'GitHub API unavailable')
            return decode(p.stdout)
        except (OSError,subprocess.TimeoutExpired) as error:
            raise GateError('GitHub API unavailable') from error

    def get(self,path):
        require(path==PREFIX or path.startswith(PREFIX+'/'),'foreign API path')
        return self.command(['api','--method','GET',path])

    def pages(self,path,key=None):
        require(path.startswith(PREFIX+'/'),'foreign API path')
        pages=self.command(['api','--method','GET',path,'--paginate','--slurp'])
        require(type(pages) is list,'invalid paginated response')
        rows=[]
        for page in pages:
            values=page[key] if key else page
            require(type(values) is list,'invalid page shape');rows.extend(values)
        return rows

    def threads(self,pr):
        owner,name=REPO.split('/');cursor=None;unresolved=0
        for _ in range(100):
            args=['api','graphql','-f','query='+THREAD_QUERY,'-f','owner='+owner,'-f','name='+name,'-F','number='+str(pr)]
            if cursor:args+=['-f','cursor='+cursor]
            reply=self.command(args);require(not reply.get('errors'),'GitHub discussion state unavailable')
            pull=reply['data']['repository']['pullRequest'];decision=pull['reviewDecision'];data=pull['reviewThreads']
            require(all(type(n['isResolved']) is bool for n in data['nodes']),'invalid thread state')
            unresolved+=sum(not n['isResolved'] for n in data['nodes'])
            if not data['pageInfo']['hasNextPage']:return {'unresolved':unresolved,'decision':decision}
            nxt=data['pageInfo']['endCursor'];require(type(nxt) is str and nxt and nxt!=cursor,'invalid discussion cursor');cursor=nxt
        raise GateError('discussion pagination limit exceeded')

    def evidence(self,reference,head):
        path=reference['path']
        data=self.get(PREFIX+'/contents/'+quote(path,safe='/')+'?ref='+head)
        require(data['type']=='file' and data['path']==path and data['encoding']=='base64','invalid remote report file')
        require(type(data['size']) is int and 0<data['size']<=1_000_000,'report too large/empty')
        raw=base64.b64decode(''.join(data['content'].split()),validate=True)
        require(len(raw)==data['size'],'report size mismatch')
        return raw

def collect(api,number,ids):
    repo=api.get(PREFIX);pr=api.get(PREFIX+'/pulls/'+str(number));head=pr['head']['sha'];base=pr['base']['sha']
    compare=api.get(PREFIX+'/compare/'+base+'...'+head)['status']
    runs=api.pages(PREFIX+'/actions/runs?head_sha='+head+'&event=pull_request&per_page=100','workflow_runs')
    candidates=[r for r in runs if r['path']=='.github/workflows/ci.yml' and any(p['number']==number for p in r['pull_requests'])]
    run=max(candidates,key=lambda r:r['id']) if candidates else None
    jobs=api.pages(PREFIX+f'/actions/runs/{run["id"]}/attempts/{run["run_attempt"]}/jobs?per_page=100','jobs') if run else []
    reviews=api.pages(PREFIX+f'/pulls/{number}/reviews?per_page=100');decisive={}
    for review in sorted(reviews,key=lambda r:r['id']):
        if review['state'] in ('APPROVED','CHANGES_REQUESTED','DISMISSED'):decisive[review['user']['id']]=review['state']
    comments={};evidence={}
    for kind,comment_id in ids.items():
        if comment_id is None:continue
        comment=api.get(PREFIX+'/issues/comments/'+str(comment_id));require(type(comment['id']) is int and comment['id']==comment_id,'comment ID mismatch');comments[kind]=comment
        # Validate the path, issuer and subject before requesting any report bytes.
        try:
            payload=parse_attestation(comment,kind,pr)
        except (ValueError,KeyError,TypeError):
            continue
        if kind in ('review','qa'):evidence[kind]=api.evidence(payload['evidence'],head)
    discussion=api.threads(number)
    return dict(repo=repo,pr=pr,compare=compare,run=run,jobs=jobs,unresolved_threads=discussion['unresolved'],native_review_decision=discussion['decision'],changes_requested='CHANGES_REQUESTED' in decisive.values(),comments=comments,evidence=evidence)

def fingerprint(snapshot):
    pr=snapshot['pr'];run=snapshot['run']
    state={'repository':snapshot['repo']['id'],'state':pr['state'],'draft':pr['draft'],'head':pr['head']['sha'],'base':pr['base']['sha'],'base_ref':pr['base']['ref'],'mergeable':pr['mergeable'],'compare':snapshot['compare'],'run':run,'jobs':snapshot['jobs'],'threads':snapshot['unresolved_threads'],'native_review':snapshot['native_review_decision'],'changes_requested':snapshot['changes_requested'],'comments':snapshot['comments'],'evidence':{k:digest(v) for k,v in snapshot['evidence'].items()}}
    return digest(json.dumps(state,sort_keys=True,separators=(',',':')).encode())

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pr',type=int,required=True)
    for kind in ('review','qa','authorization'):p.add_argument('--'+kind+'-comment',type=int)
    a=p.parse_args();ids={k:getattr(a,k+'_comment') for k in ('review','qa','authorization')}
    if a.pr<=0 or any(x is not None and x<=0 for x in ids.values()):p.error('positive PR/comment IDs required')
    report=None
    try:
        api=GitHub();first=collect(api,a.pr,ids);report=evaluate(first)
        # Always double-read: no earlier head, attempt or signoff snapshot can be silently reused.
        last=collect(api,a.pr,ids)
        if fingerprint(first)!=fingerprint(last):
            report['status']='blocked';report['blockers'].append('remote_state_changed_during_check')
    except (ValueError,KeyError,TypeError,UnicodeError) as error:
        report={'status':'blocked','blockers':['remote_state_unavailable_or_invalid:'+str(error)],'repository':REPO,'pr':a.pr,'merge_executed':False}
    report['checked_at_utc']=datetime.now(timezone.utc).isoformat();report['source']='live_GitHub_API';print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report['status']=='eligible_for_manual_merge' else 2

if __name__=='__main__':
    raise SystemExit(main())
