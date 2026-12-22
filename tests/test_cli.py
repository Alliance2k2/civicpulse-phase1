import subprocess
import sys

from conftest import docket


def test_clean_output_rebuild_and_safe_failure_exit(workspace):
    workspace.source([docket()])
    result = subprocess.run([sys.executable, '-m', 'civicpulse', 'rebuild',
                             '--input-dir', str(workspace.root), '--output-dir', str(workspace.output)],
                            capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stderr
    for name in ('build_report.json', 'profile.json', 'review_figures.json', 'privacy_audit.json', 'performance.json'):
        assert (workspace.output / name).is_file(), name
    assert (workspace.output / 'reports' / 'draft_statement_2025-11.html').is_file()
    missing = subprocess.run([sys.executable, '-m', 'civicpulse', 'load', '--file',
                              str(workspace.root / 'VUVL_dockets_2025_12.csv'),
                              '--output-dir', str(workspace.output)], capture_output=True, text=True, timeout=30)
    assert missing.returncode == 1
    assert 'FileNotFoundError' in missing.stderr
    assert 'Traceback' not in missing.stderr
