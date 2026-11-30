"""Verify structured responses emitted by real isolated probe callbacks."""
import hashlib
from command_result_codec import RecoveryResultGate,decode,encode
from run_context_gate_probe import ROOT,digest,load


def main():
    hashes=set()
    for version in ('30','33'):
        summary=load(ROOT/f'persistence-{version}-wire1-all-summary.json')
        results=[(f'wire1-{r["case"]}',r) for r in summary['results']]
        for mismatch in ('installation','filter'):
            label=f'wireMismatch{mismatch}-success'
            results.append((label,load(ROOT/f'persistence-{version}-{label}/result.json')))
        messages=0
        assert summary['cases']==9 and summary['checks']==235 and len(results)==11
        for label,result in results:
            directory=ROOT/f'persistence-{version}-{label}'
            assert result['structured_results'] and result['full_identity'] and result['query_updates']==0
            identity=result['identity']
            canonical=(f'installation={identity["installation_id"]};context={identity["obs_context_id"]};'
                f'source={identity["obs_source_uuid"]};filter={identity["filter_instance_id"]};input=scratch-input-v0;base=2;a=3;b=7')
            request_hash=hashlib.sha256(canonical.encode('ascii')).hexdigest()
            phase_ids=set()
            for phase,sha in result['result_stream_hashes'].items():
                path=directory/f'{phase}.results.jsonl'
                assert digest(path)==sha
                frames=[decode(line) for line in path.read_text(encoding='utf-8').splitlines()]
                assert frames
                request_id=frames[0]['request_id']
                assert request_id not in phase_ids
                phase_ids.add(request_id)
                binding=identity if phase=='begin' else load(directory/'identity-request.json')
                gate=RecoveryResultGate()
                for frame in frames:
                    validated=gate.consume(encode(frame),request_id=request_id,command_id='restore1',
                        requested_binding=binding,expected_request_hash=request_hash)
                    assert decode(encode(validated))==frame and gate.write_gate=='blocked'
                    messages+=1
                if phase=='begin':
                    expected=['accepted']+(['committed'] if result['committed_emitted'] else ([] if result['begin_exit']==77 else ['unknown']))
                    assert [f['outcome'] for f in frames]==expected
                    if result['begin_status'] in ('completion_record_failed','persistence_unknown'):
                        assert frames[-1]['execution_status']=='accepted' and frames[-1]['result']['revision']==3
                else:
                    assert len(frames)==1 and frames[0]['operation']=='query'
                    frame=frames[0]
                    assert frame['outcome']==('committed' if result['query_status']=='committed_unconfirmed' else 'unknown')
                    if result['query_status']=='identity_mismatch':
                        assert frame['request_status']=='rejected' and frame['execution_status']=='unknown'
                        assert frame['result'] is frame['observed'] is frame['request_hash'] is None
            assert len(phase_ids)==3
            hashes.add(result['dll_sha256'])
        assert messages==41
        print(f'command_result_wire: obs={version}, live_cases=11, structured_messages=41, strict_roundtrip=passed, client_gate=blocked, query_updates=0')
    assert len(hashes)==1
    print(f'same_dll_sha256={hashes.pop()}')
    print('transport=isolated_response_files; general_request_parser_ipc_auth_and_historical_commit_producer=not_implemented')


if __name__=='__main__':main()
