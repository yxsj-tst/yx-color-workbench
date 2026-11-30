"""Two-process AF_PIPE lab adapter. Bytes/JSON only, no pickle or write backend.

Ephemeral shared authkey arrives on parent stdin, never argv/files/logs.
Not production SID/PID/DACL authentication, encryption or a C wire protocol.
"""
import argparse
import json
from multiprocessing import AuthenticationError
from multiprocessing.connection import Client, Listener
import os
from pathlib import Path
import uuid
import time

from command_result_codec import MAX_BYTES, ProtocolError
from control_session_lab import SCHEMA, RecordedObservation, ReadonlySession, encode, validate_reply


def emit(value):
    print(json.dumps(value, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['server', 'client'], required=True)
    args = parser.parse_args()
    init = json.loads(input())  # Trusted harness channel only; never logged.
    key = bytes.fromhex(init['key'])
    address = init['address']
    if args.mode == 'server':
        if init.get('live_observer'):
            from live_obs_observation import LiveObsObservation
            provider = LiveObsObservation(init['live_observer'])
        else:
            provider = RecordedObservation(json.loads(Path(init['fixture']).read_text()))
        instance = str(uuid.uuid4())
        outcomes = []
        verified = bool(init.get('peer_policies'))
        if verified:
            from windows_pipe_identity import VerifiedPipeListener, PeerIdentityError
            listener_context = VerifiedPipeListener(address, expected_peer=init['peer_policies'][0], authkey=key)
        else:
            listener_context = Listener(address, family='AF_PIPE', authkey=key)
            PeerIdentityError = type('UnusedPeerIdentityError', (PermissionError,), {})
        with listener_context as listener:
            emit(dict(event='ready', pid=os.getpid(), server_instance_id=instance,
                      pipe_security=listener.security if verified else None))
            for index in range(init['connections']):
                session = None
                if verified:
                    listener.expected = init['peer_policies'][index]
                try:
                    connection = listener.accept()
                except AuthenticationError:
                    outcomes.append(dict(outcome='authentication_denied'))
                    continue
                except PeerIdentityError:
                    outcomes.append(dict(outcome='peer_identity_denied'))
                    continue
                except (EOFError, OSError):
                    outcomes.append(dict(outcome='connection_closed_before_session'))
                    continue
                try:
                    session = ReadonlySession(provider, server_instance_id=instance)
                    while True:
                        if verified and not listener.guard.alive():
                            raise PeerIdentityError('original peer exited')
                        raw = connection.recv_bytes(MAX_BYTES)
                        connection.send_bytes(session.handle(raw))
                except (EOFError, OSError, ProtocolError):
                    pass
                finally:
                    if session:
                        session.close()
                        outcomes.append(dict(outcome='closed', session_id=session.session_id, binding_cleared=session.bound is None,
                            peer_identity=listener.guard.actual if verified and listener.guard else None))
                    connection.close()
        emit(dict(event='finished', pid=os.getpid(), reads=provider.reads, outcomes=outcomes,
                  write_gate='blocked', fixture_mutations=0 if provider.kind == 'recorded_test_observation' else None,
                  protocol_mutations=0, backend_kind=provider.kind))
        if hasattr(provider, 'close'):
            provider.close()
        return
    scenario = init['scenario']
    results = []
    try:
        if init.get('expected_peer'):
            from windows_pipe_identity import verified_client, PeerIdentityError
            client_context = verified_client(address, expected_peer=init['expected_peer'], authkey=key)
        else:
            PeerIdentityError = type('UnusedPeerIdentityError', (PermissionError,), {})
            client_context = Client(address, family='AF_PIPE', authkey=key)
        with client_context as connection:
            context = {}
            def send(message):
                connection.send_bytes(encode(message))
                result = validate_reply(connection.recv_bytes(MAX_BYTES), request_id=message['request_id'],
                            operation=message['operation'], session_id=message.get('session_id'),
                            server_instance_id=message.get('server_instance_id'), binding_epoch=message.get('binding_epoch'),
                            expected_binding=init['binding'], expected_input_hash=context.get('input_hash'),
                            expected_kind=init.get('expected_kind', 'recorded_test_observation'))
                if result['status'] == 'readonly_bound':
                    context['input_hash'] = result['payload']['input_semantics_hash']
                results.append(result)
                return result
            def message(operation, **extra):
                value = dict(schema=SCHEMA, operation=operation, request_id=str(uuid.uuid4()))
                value.update(extra)
                return value
            if scenario == 'bad_schema':
                send(dict(message('hello', versions=[1]), schema='unknown'))
            elif scenario == 'claim_role':
                send(message('hello', versions=[1], role='technician'))
            elif scenario == 'oversize':
                connection.send_bytes(b'x'*(MAX_BYTES+1))
                connection.recv_bytes(MAX_BYTES)
            else:
                hello = send(message('hello', versions=[1]))
                tokens = dict(session_id=hello['session_id'], server_instance_id=hello['server_instance_id'])
                if scenario == 'before_bind':
                    send(message('observe', **tokens, binding_epoch=str(uuid.uuid4())))
                elif scenario == 'write_rejected':
                    send(message('submit', **tokens, role='technician'))
                else:
                    bound = send(message('bind', **tokens, requested_binding=init['binding']))
                    if scenario == 'peer_exit':
                        os._exit(77)  # Only this helper client, never OBS.
                    if scenario == 'obs_exit':
                        Path(init['lab_stop_path']).write_text('stop', encoding='ascii')
                        time.sleep(0.5)  # Trusted test action, not a protocol operation.
                    send(message('observe', **tokens, binding_epoch=bound['binding_epoch']))
                    if scenario == 'repeat_observe':
                        send(message('observe', **tokens, binding_epoch=bound['binding_epoch']))
            emit(dict(pid=os.getpid(), outcome='completed', responses=results, write_gate='blocked',
                      peer_identity=getattr(connection, 'verified_peer', None)))
    except PeerIdentityError:
        emit(dict(pid=os.getpid(), outcome='peer_identity_denied', responses=[], write_gate='blocked'))
    except AuthenticationError:
        emit(dict(pid=os.getpid(), outcome='authentication_denied', responses=[], write_gate='blocked'))
    except (EOFError, OSError, ProtocolError):
        emit(dict(pid=os.getpid(), outcome='closed', responses=results, write_gate='blocked'))


if __name__ == '__main__':
    main()
