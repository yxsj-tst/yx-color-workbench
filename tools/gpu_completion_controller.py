"""Trusted isolated controller CLI; query mode never invokes confirmation."""
import argparse
import hashlib
import os
from pathlib import Path
import sys
from gpu_command_save_service import GPUCommandSaveService
from gpu_completion_attempt_service import GPUCompletionAttemptService
from gpu_completion_delivery import SCHEMA
from restore_recovery_service import canonical,strict_json

def execute(config,operation):
 cls=GPUCompletionAttemptService if operation=='confirm' else GPUCommandSaveService
 service=cls(config['ticket_path'],ticket_pin=config['ticket_pin'])
 observed=strict_json(Path(config['observation_path']).read_bytes())
 kwargs=dict(query=config['query'],reader_pid=config['reader_pid'],reader_returncode=config['reader_returncode'],reader_prefix=config['reader_prefix'])
 payload=service.confirm(observed,session_can_confirm=True,**kwargs) if operation=='confirm' else service.inspect(observed,**kwargs)
 q=config['query'];return dict(schema=SCHEMA,operation=operation,request_id=q['request_id'],command_id=q['command_id'],requested_binding=q['requested_binding'],expected_request_hash=q['expected_request_hash'],payload=payload)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',required=True);p.add_argument('--operation',choices=['query','confirm'],required=True);p.add_argument('--delivery',choices=['normal','drop','truncate'],default='normal');a=p.parse_args()
 config=strict_json(Path(a.config).read_bytes());envelope=execute(config,a.operation);encoded=canonical(envelope)
 # Oracle is test provenance only, and is NEVER an input to the delivery gate.
 audit=dict(pid=os.getpid(),operation=a.operation,envelope=envelope,encoded_sha256=hashlib.sha256(encoded).hexdigest())
 Path(config['audit_path']).write_bytes(canonical(audit))
 if a.delivery=='drop':os._exit(77)
 if a.delivery=='truncate':os.write(sys.stdout.fileno(),encoded[:len(encoded)//2]);os._exit(77)
 sys.stdout.buffer.write(encoded);sys.stdout.buffer.flush()
if __name__=='__main__':main()
