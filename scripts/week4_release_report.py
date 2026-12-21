"""Assemble the private Week 4 submission and evidence-based readiness report."""
import json
import hashlib
import shutil
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from pathlib import Path


def main():
    project=Path(__file__).resolve().parents[1]
    data=project/'data'
    week=data/'week4'
    submission=week/'submission'
    submission.mkdir(parents=True,exist_ok=True)
    def read(path):
        return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}
    tests_path=week/'final-tests.xml'
    tests={}
    if tests_path.exists():
        cases=list(ET.parse(tests_path).getroot().iter('testcase'))
        tests={'cases':len(cases),'failed':sum(c.find('failure') is not None or c.find('error') is not None for c in cases),
               'skipped':sum(c.find('skipped') is not None for c in cases)}
    repro=read(week/'reproducibility.json')
    privacy=read(data/'privacy_audit.json')
    git_privacy=read(data/'git_privacy_audit.json')
    health=read(week/'dashboard_verification.json')
    source=read(week/'source_manifest.json')
    findings=read(data/'reports'/'management_findings_evidence.json')
    visual=read(week/'visual_review.json')
    reviewed={str(Path(item['file']).resolve()):item['sha256'] for item in visual.get('files',[])}
    unreviewed=[]
    for item in privacy.get('release_text_scan',{}).get('unverified_media',[]):
        path=Path(item['file']).resolve()
        if not path.exists() or reviewed.get(str(path))!=hashlib.sha256(path.read_bytes()).hexdigest():
            unreviewed.append(item)
    ci=read(week/'remote_checks.json')
    rows=[
        ('1','Twelve original monthly files reconcile to 36,518 source rows',
         'PASS' if repro.get('table_fingerprints',{}).get('reconciliation')==[12,36518,0] else 'NOT VERIFIED',
         'Fresh-environment fingerprint and monthly run log; receipt/quality coverage are separate'),
        ('2','Repeat loading preserves analytical records',
         'PASS' if repro.get('analytical_outputs_identical') else 'NOT VERIFIED',
         'Two fresh-environment rebuild snapshots; operational attempt counts may increase'),
        ('3','Three review figures reproduced in client review','NOT VERIFIED',
         'Independent SQL/shared-query agreement verified locally; live client review not performed'),
        ('4','Chosen storm-day docket/event hand count agrees','BLOCKED',
         'Client event rules and real hand count unavailable'),
        ('5','Chosen monthly statement agrees with hand calculation','BLOCKED',
         'Synthetic manual calculation passes; real regulatory decisions/hand calculation missing'),
        ('6','April statement unchanged after October load','BLOCKED',
         'Synthetic historical stability and frozen revisions tested; final real statement awaits approved rules'),
        ('7','No names/phones outside original raw','NOT VERIFIED' if unreviewed else
         ('PASS' if privacy.get('passed') and git_privacy.get('passed') else 'FAIL'),
         'Known-value schema/text/PDF/history scans and hash-bound manual chart/cover review; external linkage and Docker remain outside scope'),
        ('8','One-command rebuild on clean machine','NOT VERIFIED',
         'Fresh isolated venv on same host: '+repro.get('status','NOT RUN')+'; different clean machine/Docker not executed'),
        ('9','Central rural/urban question answered with checkable evidence','BLOCKED',
         'PDF reports operational facts and explicitly withholds unsupported regulatory conclusions'),
        ('10','Client five-question dashboard walkthrough','NOT VERIFIED',
         'Synthetic and actual-data local page checks are not the client walkthrough'),
    ]
    acceptance=['# Client acceptance checklist and release readiness','',
                '**Release decision: BLOCKED / NOT READY FOR FINAL CLIENT ACCEPTANCE.**','',
                '| # | Official condition | Status | Actual evidence / outstanding dependency |','|---|---|---|---|']
    acceptance += [f'| {a} | {b} | {c} | {d} |' for a,b,c,d in rows]
    acceptance += ['', 'PASS is limited to the evidence described. NOT VERIFIED is not a failure result, and synthetic tests do not substitute for client-selected real hand counts.', '']
    (week/'client_acceptance_checklist.md').write_text('\n'.join(acceptance),encoding='utf-8')
    scope=privacy.get('release_text_scan',{})
    privacy_md=['# Week 4 privacy audit report','',
        'Automated text/schema result: '+str(privacy.get('passed','NOT RUN'))+'. This is not a blanket media/OCR certification.',
        'Git/history known-value result: '+str(git_privacy.get('passed','NOT RUN'))+'.', '',
        f"DuckDB tables checked: {privacy.get('tables_checked','unknown')}; generated typed files checked: {privacy.get('generated_files_checked','unknown')}.",
        f"Forbidden columns: {privacy.get('forbidden_column_hits','unknown')}; exact known values: {privacy.get('exact_known_personal_value_hits','unknown')}.",
        f"Additional text/PDF/log files: {len(scope.get('files_checked',[]))}; known-value hit files: {len(scope.get('known_value_hit_files',[]))}.",
        f"Exact installed vendor Plotly script blocks excluded: {scope.get('exact_vendor_plotly_bundles_excluded',0)}. Business figure scripts are scanned.", '',
        '## Scope and limitations','',
        'Original raw CSVs and private client PDFs stay outside Git/Docker. Automated checks cover downstream DuckDB/Parquet, rejects, logs, report downloads, documentation, test source, reachable local Git history and extractable PDF text. Synthetic tests deliberately leak personal sentinels into logs, HTML, PDF and a table to verify detection.',
        'Image/video files are inventoried, not silently certified by a text scan. Generated chart provenance and visual review are separately recorded. Docker image contents are NOT VERIFIED because Docker is unavailable. No demo recording is invented. Known-value scanning does not detect all transformed values or external-linkage risks.', '',
        f'Manual visual review recorded {len(reviewed)} chart/cover files. Remaining unreviewed or changed media: {len(unreviewed)}. Hashes bind the visual review to the actual file bytes; this is not OCR certification.', '',
        '## Automated media inventory (separate manual review is recorded above)','']
    privacy_md += [f"- {item['file']}: {item['reason']}" for item in scope.get('unverified_media',[])] or ['None inventoried.']
    privacy_md += ['', 'Publication must stop if a personal-value hit is found. No history rewriting or repository visibility change was performed.', '']
    (week/'privacy_audit_report.md').write_text('\n'.join(privacy_md),encoding='utf-8')
    required={
      'management_findings.pdf':data/'reports'/'management_findings.pdf',
      'management_findings.md':data/'reports'/'management_findings.md',
      'management_findings_evidence.json':data/'reports'/'management_findings_evidence.json',
      'design_document.md':project/'docs'/'design_document.md',
      'data_dictionary.md':project/'docs'/'data_dictionary.md',
      'measure_definitions.md':project/'docs'/'measure_definitions.md',
      'decision_log.md':project/'docs'/'decision_log.md',
      'change_request_log.md':project/'docs'/'change_request_log.md',
      'change_request_response_template.md':project/'docs'/'change_request_response_template.md',
      'data_quality_report.md':project/'docs'/'data_quality_report.md',
      'run_log.csv':data/'run_log.csv','load_attempts.csv':data/'load_attempts.csv',
      'baseline_loading_verification.json':data/'verification.json',
      'automated_tests.xml':tests_path,'repeat_load_test.log':week/'repeat-load.log',
      'privacy_audit_report.md':week/'privacy_audit_report.md',
      'privacy_audit.json':data/'privacy_audit.json','git_privacy_audit.json':data/'git_privacy_audit.json',
      'reproducibility.json':week/'reproducibility.json','source_manifest.json':week/'source_manifest.json',
      'raw_integrity.json':week/'raw_integrity.json',
      'release_notes.md':project/'RELEASE_NOTES.md',
      'requirements_traceability.md':project/'docs'/'requirements_traceability.md',
      'client_acceptance_checklist.md':week/'client_acceptance_checklist.md',
      'demo_video_script.md':project/'docs'/'demo_video_script.md',
      'feedback_video_script.md':project/'docs'/'feedback_video_script.md',
      'final_rehearsal_guide.md':project/'docs'/'final_rehearsal_guide.md',
      'dashboard_verification.json':week/'dashboard_verification.json',
      'remote_checks.json':week/'remote_checks.json',
      'visual_review.json':week/'visual_review.json',
      'pdf-cover.png':week/'pdf-cover.png',
    }
    copied,missing=[],[]
    for name,path in required.items():
        if path.exists():
            shutil.copy2(path,submission/name)
            copied.append(name)
        else:
            missing.append(name)
    for path in (data/'reports').glob('management_*.png'):
        shutil.copy2(path,submission/path.name)
    for path in (data/'reports').glob('management_*.csv'):
        shutil.copy2(path,submission/path.name)
    drafts=submission/'draft_official_reports'
    drafts.mkdir(exist_ok=True)
    for pattern in ('draft_*.html','draft_*.csv'):
        for path in (data/'reports').glob(pattern):
            shutil.copy2(path,drafts/path.name)
    if repro.get('isolated_environment'):
        evidence_root=Path(repro['isolated_environment']).resolve().parent
        if not evidence_root.is_relative_to(data.resolve()):
            raise ValueError('Reproducibility evidence is outside the local data workspace')
        destination=submission/'rebuild_evidence'
        destination.mkdir(exist_ok=True)
        for name in ('snapshot_1.json','snapshot_2.json','verification.json','environment_identity.log',
                     'install_dependencies.log','dependency_consistency.log','rebuild_1.log','rebuild_2.log'):
            path=evidence_root/name
            if path.exists():
                shutil.copy2(path,destination/name)
    if (week/'reproducibility_initial_failure.json').exists():
        shutil.copy2(week/'reproducibility_initial_failure.json',submission/'initial_network_failure.json')
    inventory=[
        ('1','Reviewed source code','NOT VERIFIED','Working-tree source archive and manifest; independent PR review pending'),
        ('2','Tagged release candidate','PASS' if source.get('tag_created') else 'BLOCKED','source_manifest.json; never tag obsolete/uncommitted source'),
        ('3','Verified live dashboard URL','NOT VERIFIED','Local URL verified if dashboard_verification.json says so; authenticated external host unavailable'),
        ('4','Management findings PDF','PASS' if (data/'reports'/'management_findings.pdf').exists() else 'NOT VERIFIED','management_findings.pdf; provisional, not final regulatory approval'),
        ('5','Design document','PASS','design_document.md; proposed, client approval pending'),
        ('6','Data dictionary','PASS','data_dictionary.md'),
        ('7','Measure definitions','PASS','measure_definitions.md; unresolved definitions disclosed'),
        ('8','Decision log','PASS','decision_log.md; no fabricated answers'),
        ('9','Change request log','BLOCKED','Log/template prepared; actual request/receipt/approval unavailable'),
        ('10','Data quality report','PASS' if (project/'docs'/'data_quality_report.md').exists() else 'NOT VERIFIED','data_quality_report.md'),
        ('11','Twelve monthly run logs','PASS' if repro.get('table_fingerprints',{}).get('reconciliation')==[12,36518,0] else 'NOT VERIFIED','run_log.csv; per-attempt log also included'),
        ('12','Automated testing evidence','PASS' if tests.get('cases',0)>0 and not tests.get('failed') else 'NOT VERIFIED','automated_tests.xml and repeat_load_test.log'),
        ('13','Privacy audit report','PASS' if privacy.get('passed') else 'NOT VERIFIED','Scoped privacy report, automated scans and separate visual review'),
        ('14','Reproducibility report',repro.get('status') if repro.get('status') in ('PASS','FAIL') else 'NOT VERIFIED','Fresh venv on same host; not a new physical machine'),
        ('15','Release notes','PASS','release_notes.md'),
        ('16','Requirements traceability','PASS','requirements_traceability.md; partial/blocked requirements retained'),
        ('17','Client acceptance checklist','PASS','Checklist prepared; overall client acceptance is BLOCKED'),
        ('18','Demo video script','PASS','demo_video_script.md; no recorded video claimed'),
        ('19','Feedback video script','PASS','feedback_video_script.md; no testimonial or recording invented'),
        ('20','Final presentation rehearsal guide','PASS','final_rehearsal_guide.md; 25 technical questions and practical exercises'),
    ]
    inventory_md=['# Twenty submission deliverable categories','',
                  'Artifact preparation is distinct from client acceptance. Scripts are not recorded videos; localhost is not external hosting.','',
                  '| # | Deliverable | Status | Evidence / limitation |','|---|---|---|---|']
    inventory_md += [f'| {a} | {b} | {c} | {d} |' for a,b,c,d in inventory]
    (week/'deliverable_inventory.md').write_text('\n'.join(inventory_md)+'\n',encoding='utf-8')
    shutil.copy2(week/'deliverable_inventory.md',submission/'deliverable_inventory.md')
    if source.get('source_files'):
        with zipfile.ZipFile(submission/'source_working_tree_snapshot.zip','w',zipfile.ZIP_DEFLATED) as archive:
            for item in source['source_files']:
                path=(project/item['file']).resolve()
                if not path.is_relative_to(project):
                    raise ValueError('Source path escapes workspace')
                archive.write(path,item['file'])
    summary={'generated_at':datetime.now(timezone.utc).isoformat(),'decision':'BLOCKED',
             'tests':tests,'reproducibility':repro.get('status','NOT RUN'),
             'automated_privacy':privacy.get('passed'),'automated_media_verification':privacy.get('full_media_verification'),
             'manual_visual_review_complete':not unreviewed,
             'dashboard':health,'change_request':'BLOCKED — actual communication unavailable',
             'tag':source.get('status','NOT VERIFIED'),'ci':ci,'copied_deliverables':copied,'missing_deliverables':missing,
             'client_acceptance':rows,'confidential_location':str(submission),
             'deliverable_inventory':inventory,
             'publication':'No push, merge, external deployment, email or visibility change performed'}
    (week/'release_status.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    s=findings.get('summary',{})
    report=['# Week 4 final execution report','', '**Decision: BLOCKED — not ready for final client acceptance.**','',
       '## Repository and changes','',
       'Existing repository and source preserved. Branch: '+source.get('branch','unknown')+'. HEAD: '+source.get('head','unknown')+'.',
       ('Local candidate tag: '+source.get('proposed_tag','unknown')+'; independent PR/client review remains unverified.' if source.get('tag_created')
        else 'The working-tree source archive is not a tagged/independently reviewed commit. Tag blockers: '+json.dumps(source.get('blockers',[]))),
       'No pull request was opened or publication performed by this workflow.',
       'Current working-tree status: '+json.dumps(source.get('working_tree_status',[])),
       'Week 4 adds a reproducible management PDF and four charts, extended log/HTML/PDF privacy checks, a fresh-environment verification script, local deployment preparation, change-control templates and release/rehearsal material.', '',
       '## Actual findings','',
       f"Validated cohort: {s.get('received','unavailable')}; closed duration sample: {findings.get('duration_sample_size','unavailable')}; median closure hours: {s.get('median_closure_hours')}; P90: {s.get('p90_closure_hours')}; period-end backlog: {s.get('open_backlog')}.",
       f"Known urban/rural records: {findings.get('known_area_records','unavailable')}. The central regulatory question and its gap trend cannot be answered without confirmed inputs. The PDF states this directly, includes at most six charts and three recommendations, and retains SQL/sample evidence.", '',
       '## Actual tests and audits','',
       json.dumps(tests)+'; full current suite. Separate repeat-load result is in repeat_load_test.log.',
       'Automated privacy: '+str(privacy.get('passed'))+'. See scoped report and remaining media/image limitations.',
       'GitHub workflow result: '+str(ci.get('workflow_status','NOT VERIFIED'))+'. No remote success is inferred from local tests.', '',
       '## Rebuild verification','',
       'Fresh venv on same host: '+repro.get('status','NOT RUN')+'. This is not a new physical machine. Initial network/download failures and any retries remain recorded.',
       'Steps: '+json.dumps([{'step':x['step'],'exit_code':x['exit_code'],'seconds':round(x['seconds'],3)} for x in repro.get('steps',[])]),
       'Deterministic analytical outputs identical: '+str(repro.get('analytical_outputs_identical'))+'. Raw bytes unchanged: '+str(repro.get('raw_bytes_unchanged'))+'.',
       'Docker runtime and image inspection are NOT VERIFIED; the executable is unavailable.', '',
       '## Dashboard and change request','',
       'Dashboard verification: '+json.dumps(health)+'. A localhost URL is not authenticated external deployment.',
       'Change request: BLOCKED. No actual request/receipt date/approval was supplied or located locally; connected search was authentication-blocked. Response template is prepared, not sent. Two-working-day SLA cannot be assessed without receipt evidence.', '',
       '## Deliverables and remaining actions','',
       f'{len(copied)} files copied into the ignored local submission directory. Missing artifact files: '+(', '.join(missing) or 'none')+'.',
       'The twenty requested deliverable categories are mapped by the package and checklist; tag, independent review, hosted URL, actual video recordings and client acceptance are not falsely claimed complete.',
       'Irigenera Alliance: review the code/report and supply Git identity for a correct local commit/tag; rehearse assigned ingestion/repeat-load contribution. Team lead/client liaison (person not confirmed): obtain six open-point answers, complete shutdown data and actual change request/approval; agree rule ownership. Warehouse/measure/dashboard owners (names not assigned here): validate their domains and complete real hand calculations, authenticated hosting, Docker and the client walkthrough. Do not assign work to invented teammates.', '',
       '## Final acceptance matrix','']+acceptance[4:]
    (week/'final_execution_report.md').write_text('\n'.join(report),encoding='utf-8')
    shutil.copy2(week/'final_execution_report.md',submission/'final_execution_report.md')
    print('Prepared private Week 4 submission; final acceptance remains BLOCKED.')


if __name__=='__main__':
    main()
