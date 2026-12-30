"""Install into a new isolated venv and compare two real, one-command rebuilds."""
import hashlib
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

FINGERPRINT = r'''
import duckdb,hashlib,json,sys
c=duckdb.connect(sys.argv[1],read_only=True)
tables=['complaints','row_audit','quality_audit','validated_complaints','dim_category',
        'dim_subdivision','dim_calendar','dim_targets','fact_complaints','daily_complaints',
        'docket_events','fact_feeder_events','data_quality_summary','transformations',
        'source_record_audit','planned_shutdowns','quality_flags','validation_mapping_audit','structural_rejects']
result={}
for name in tables:
 rows=c.execute('SELECT * FROM '+name+' ORDER BY ALL').fetchall()
 result[name]={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows,default=str).encode()).hexdigest()}
rows=c.execute('SELECT * EXCLUDE(build_id,rejected_at) FROM rejects ORDER BY ALL').fetchall()
result['rejects']={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows,default=str).encode()).hexdigest()}
result['reconciliation']=c.execute('SELECT count(*),sum(rows_read),sum(rows_read-rows_loaded-rows_set_aside) FROM run_log').fetchone()
result['duplicate_keys']=c.execute('SELECT count(*)-count(DISTINCT docket_no) FROM fact_complaints').fetchone()[0]
result['attempts']=c.execute('SELECT count(*) FROM load_attempts').fetchone()[0]
json.dump(result,open(sys.argv[2],'w'),indent=2)
'''


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--evidence-dir',type=Path,default=Path('data/week4'))
    parser.add_argument('--test',action='store_true',help='Run the full synthetic suite in the fresh environment')
    args=parser.parse_args()
    project=Path(__file__).resolve().parents[1]
    evidence=args.evidence_dir.resolve()
    if not evidence.is_relative_to((project/'data').resolve()):
        raise ValueError('Reproducibility evidence must stay under ignored data/')
    root=evidence/'repro'/uuid4().hex
    root.mkdir(parents=True)
    env=root/'environment'
    output=root/'output'
    report_path=evidence/'reproducibility.json'
    record={'started_at':datetime.now(timezone.utc).isoformat(),'scope':'fresh venv and fresh output on this same Windows host',
            'clean_machine_verified':False,'isolated_environment':str(env),'output':str(output),'steps':[],
            'status':'RUNNING','operational_metadata_excluded':['load_attempts','build_metadata','build_id','rejected_at','seconds']}
    record['source_head']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=project,text=True).strip()
    environment=os.environ.copy()
    environment.pop('PYTHONPATH',None)
    environment.pop('PYTHONHOME',None)
    environment['PYTHONNOUSERSITE']='1'
    environment['MPLCONFIGDIR']=str(root/'matplotlib-cache')
    temporary=root/'tmp'
    temporary.mkdir()
    environment['TEMP']=environment['TMP']=str(temporary)
    def save():
        payload=json.dumps(record,indent=2)+'\n'
        report_path.write_text(payload,encoding='utf-8')
        (root/'verification.json').write_text(payload,encoding='utf-8')
    def run(label,args,timeout=900):
        started=time.perf_counter()
        with (root/f'{label}.log').open('w',encoding='utf-8') as log:
            result=subprocess.run(args,cwd=project,env=environment,stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
        record['steps'].append({'step':label,'argv':list(map(str,args)),'exit_code':result.returncode,
                                'seconds':time.perf_counter()-started,'log':str(root/f'{label}.log')})
        save()
        print(label+': exit '+str(result.returncode),flush=True)
        if result.returncode:
            raise RuntimeError('Verification stage failed: '+label)
    sources=sorted((project/'data'/'raw').glob('VUVL_dockets_*.csv'))
    original={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    save()
    try:
        run('create_environment',[sys.executable,'-m','venv',str(env)])
        python=env/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        install=[str(python),'-m','pip','install','--disable-pip-version-check','--progress-bar','off',
                 '--no-compile','--retries','5','--timeout','60','-r',str(project/'requirements.txt')]
        try:
            run('install_dependencies',install)
        except RuntimeError:
            # A disconnected package download must not be mistaken for a code failure.
            # Keep both exit codes/logs and retry once without changing requirements.
            run('install_dependencies_retry',install)
        run('dependency_consistency',[str(python),'-m','pip','check'])
        run('environment_identity',[str(python),'-c',
            'import sys,site,json; assert sys.prefix!=sys.base_prefix; assert not site.ENABLE_USER_SITE; print(json.dumps({"prefix":sys.prefix,"base_prefix":sys.base_prefix,"python":sys.version}))'])
        command=[str(python),'-m','civicpulse','rebuild','--input-dir',str(project/'data'/'raw'),'--output-dir',str(output)]
        for index in (1,2):
            run(f'rebuild_{index}',command)
            run(f'fingerprint_{index}',[str(python),'-c',FINGERPRINT,str(output/'civicpulse.duckdb'),str(root/f'snapshot_{index}.json')])
        first=json.loads((root/'snapshot_1.json').read_text())
        second=json.loads((root/'snapshot_2.json').read_text())
        record['attempt_counts']=[first.pop('attempts'),second.pop('attempts')]
        record['analytical_outputs_identical']=first==second
        record['table_fingerprints']=second
        record['raw_bytes_unchanged']=original=={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
        record['pdf_generated']=(output/'reports'/'management_findings.pdf').is_file()
        record['privacy_audits_passed']=json.loads((output/'privacy_audit.json').read_text())['passed']
        if args.test:
            run('complete_tests',[str(python),'-m','pytest','-v','--junitxml='+str(evidence/'final-tests.xml')])
        record['status']='PASS' if (first==second and second['reconciliation']==[12,36518,0]
            and second['duplicate_keys']==0 and record['raw_bytes_unchanged'] and record['pdf_generated']
            and record['privacy_audits_passed']) else 'FAIL'
    except Exception as error:
        record['status']='FAIL'
        record['error_type']=type(error).__name__
        raise
    finally:
        record['finished_at']=datetime.now(timezone.utc).isoformat()
        save()
    print('Reproducibility: '+record['status'])
    if record['status']!='PASS':
        raise SystemExit(1)


if __name__=='__main__':
    main()
