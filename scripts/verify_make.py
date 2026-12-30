"""Execute every Make target with synthetic inputs; keep actual results private."""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


def main():
    root=Path('data/final_release/make')
    root.mkdir(parents=True,exist_ok=True)
    make=Path('data/final_release/tools/make.exe').resolve()
    python=Path(sys.executable).resolve().as_posix()
    output=(root/'output').resolve()
    environment=os.environ.copy()
    environment['CIVICPULSE_DB']=str(output/'civicpulse.duckdb')
    environment['TEMP']=environment['TMP']=str((root.parent/'tmp').resolve())
    base=[str(make),f'PYTHON={python}','INPUT_DIR=data/demo/synthetic_inputs',
          'OUTPUT_DIR='+output.as_posix()]
    results=[]
    for target,args in [('install','--no-index'),('ingest',''),('validate',''),('warehouse',''),
                        ('test','tests/test_repeat_load.py tests/test_descriptive.py -v'),('rebuild','')]:
        command=base+[target]+(['ARGS='+args] if args else [])
        began=time.perf_counter()
        with (root/(target+'.log')).open('w',encoding='utf-8') as log:
            result=subprocess.run(command,env=environment,stdout=log,stderr=subprocess.STDOUT,timeout=600)
        results.append({'target':target,'argv':command,'exit_code':result.returncode,
                        'seconds':time.perf_counter()-began})
        print(target+': '+str(result.returncode),flush=True)
        if result.returncode:break
    if all(r['exit_code']==0 for r in results) and len(results)==6:
        command=base+['dashboard','ARGS=--server.address=127.0.0.1 --server.port=8503 --server.fileWatcherType=none']
        with (root/'dashboard.log').open('w',encoding='utf-8') as log:
            process=subprocess.Popen(command,env=environment,stdout=log,stderr=subprocess.STDOUT)
            success=False
            cleanup=True
            try:
                deadline=time.monotonic()+60
                while time.monotonic()<deadline and process.poll() is None:
                    try:
                        with urllib.request.urlopen('http://127.0.0.1:8503/_stcore/health',timeout=1) as response:
                            success=response.status==200
                        if success:break
                    except OSError:pass
                    time.sleep(.25)
            finally:
                if process.poll() is None:
                    subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True)
                try:process.wait(timeout=20)
                except subprocess.TimeoutExpired:cleanup=False
        results.append({'target':'dashboard','health_passed':success,'cleanup_passed':cleanup,'argv':command})
    record={'dataset_kind':'SYNTHETIC_ONLY','test_scope':'Make delegates selected regression tests; complete suite verified separately',
            'steps':results,'passed':len(results)==7 and all(r.get('exit_code',0)==0 for r in results)
            and results[-1].get('health_passed',False) and results[-1].get('cleanup_passed',False)}
    (root/'verification.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    print('Make verification: '+str(record['passed']))
    return 0 if record['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
