"""Manifest a reviewable source snapshot; tag only an actual clean commit."""
import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def git(*args):
    return subprocess.run(['git',*args],capture_output=True,text=True,check=True).stdout.strip()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--tag',action='store_true',help='Create the local annotated RC tag only when all guards pass')
    parser.add_argument('--name',default='v1.0.0-rc.1')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    files=git('ls-files','-co','--exclude-standard').splitlines()
    manifest=[]
    for relative in sorted(set(files)):
        path=(root/relative).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError('Source manifest path is outside the repository or missing')
        manifest.append({'file':relative,'bytes':path.stat().st_size,
                         'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    blockers=[]
    if git('status','--porcelain'):
        blockers.append('Working tree is not committed; a tag would omit current implementation')
    for field in ('user.name','user.email'):
        if subprocess.run(['git','config','--get',field],capture_output=True).returncode:
            blockers.append('Git commit author '+field+' is not configured')
    folder=root/'data'/'week4'
    folder.mkdir(parents=True,exist_ok=True)
    report={'checked_at':datetime.now(timezone.utc).isoformat(),'proposed_tag':args.name,
            'branch':git('branch','--show-current'),'head':git('rev-parse','HEAD'),
            'working_tree_status':git('status','--short').splitlines(),
            'tag_created':False,'status':'BLOCKED' if blockers else 'READY_FOR_LOCAL_TAG',
            'blockers':blockers,'source_files':manifest,'source_review':'Self-reviewed and tested; independent PR review not verified',
            'publication':'No push, merge, visibility change or public deployment performed'}
    if args.tag:
        if blockers:
            raise SystemExit('Tag blocked: commit the tested source with the correct author identity first')
        if not args.name.startswith('v1.0.0-rc.') or '/' in args.name or args.name.startswith('-'):
            raise ValueError('Use an explicit Release 1.0 release-candidate tag name')
        subprocess.run(['git','tag','-a',args.name,'-m','CivicPulse Release 1.0 candidate; client acceptance pending'],check=True)
        report.update(tag_created=True,status='LOCAL_TAG_CREATED',tag_commit=git('rev-list','-n','1',args.name))
    (folder/'source_manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('Release candidate tag status: '+report['status'])


if __name__=='__main__':
    main()
