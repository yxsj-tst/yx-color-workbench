"""Disposable trusted lab controller process; not a production CLI or IPC API."""
import argparse
import json
import os
from pathlib import Path

import command_request_codec as request
from protected_restore_catalog import ProtectedRestoreCatalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True)
    parser.add_argument('--installation', required=True)
    parser.add_argument('--operation', choices=['bootstrap', 'enroll', 'load', 'inspect', 'confirm'], required=True)
    parser.add_argument('--ticket')
    parser.add_argument('--pin')
    parser.add_argument('--ticket-id')
    parser.add_argument('--query')
    parser.add_argument('--response')
    parser.add_argument('--crash-at', choices=['temp_written', 'replaced'])
    parser.add_argument('--completion-crash-at', choices=['prefix_written', 'record_closed', 'published', 'before_response'])
    parser.add_argument('--completion-fail-at', choices=['before_open', 'prefix_written', 'record_closed'])
    args = parser.parse_args()
    catalog = ProtectedRestoreCatalog(args.root, installation_id=args.installation)
    result = dict(pid=os.getpid(), write_gate='blocked')
    def fault(stage):
        if args.crash_at == stage:
            os._exit(77)  # Only this helper process, never OBS or another process.
    if args.operation == 'bootstrap':
        catalog.bootstrap(session_can_register=True, fault=fault)
    elif args.operation == 'enroll':
        result['ticket_id'] = catalog.enroll(args.ticket, ticket_pin=args.pin, session_can_register=True, fault=fault)
    elif args.operation == 'load':
        value = catalog.load()
        result.update(entries=len(value['entries']), generation=value['generation'])
    else:
        service = catalog.resolve(args.ticket_id)
        query = request.decode(Path(args.query).read_bytes())
        # Trusted test harness has independently restarted the portable OBS.
        raw = Path(args.response).read_bytes()
        if args.operation == 'confirm':
            def completion_fault(stage):
                if args.completion_crash_at == stage:
                    os._exit(77)
                if args.completion_fail_at == stage:
                    raise OSError('injected completion writer failure')
            result['response'] = json.loads(service.confirm(raw, query=query, restart_verified=True,
                                 session_can_confirm=True, fault=completion_fault))
        else:
            result['response'] = json.loads(service.inspect(raw, query=query, restart_verified=True))
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
