"""Run the same bounded checks locally and on hosted CI; never launches OBS."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from repo_checks import CheckFailure,inspect_file,check_pins

ROOT=Path(__file__).resolve().parents[2]

def execute(args):
    print('> '+subprocess.list2cmdline([sys.executable,*args]),flush=True)
    subprocess.run([sys.executable,*args],cwd=ROOT,check=True)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--suite',choices=['portable','windows'],required=True);args=parser.parse_args()
    config=json.loads((ROOT/'tools/ci/checks.json').read_text())
    if args.suite=='portable':
        files=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=ROOT).decode().split('\0')
        count=0
        for name in sorted(set(filter(None,files))):
            path=ROOT/name
            if path.is_symlink():
                raise CheckFailure('symlink forbidden: '+name)
            inspect_file(name,path.read_bytes());count+=1
        print(f'repository_hygiene: files={count}, frozen_pins={check_pins(ROOT)}, passed',flush=True)
        execute(['-B','-m','unittest','discover','-s','tools/ci','-p','test_*.py'])
        for script in config['portable_validators']:
            execute(['-B','tools/'+script])
    else:
        if sys.platform!='win32':
            raise CheckFailure('Windows suite requires actual Windows; not skipped as success')
        execute(['-B','-m','unittest','discover','-s','tools','-p','test_*.py'])
    print(f'ci_suite={args.suite}: passed; OBS_runtime_device_delivery=not_run',flush=True)

if __name__=='__main__':
    main()
