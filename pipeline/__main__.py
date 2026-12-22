"""Cross-platform equivalents of every Make target, without GNU Make."""
import argparse
import subprocess
import sys
from pathlib import Path

from civicpulse.__main__ import main as civicpulse_main

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['install','ingest','validate','warehouse','dashboard',
                                          'test','rebuild','demo','demo-dashboard'])
    parser.add_argument('arguments', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    forwarded = args.arguments[1:] if args.arguments[:1] == ['--'] else args.arguments
    if args.command == 'install':
        command = [sys.executable,'-m','pip','install','--disable-pip-version-check',
                   '-r',str(ROOT/'requirements.txt'),*forwarded]
    elif args.command == 'test':
        command = [sys.executable,'-m','pytest',*(forwarded or ['-v'])]
    elif args.command in ('dashboard','demo-dashboard'):
        entry = 'public_demo.py' if args.command == 'demo-dashboard' else 'app.py'
        command = [sys.executable,'-m','streamlit','run',str(ROOT/'dashboard'/entry),*forwarded]
    else:
        names = {'ingest':'load-all','warehouse':'build'}
        return civicpulse_main([names.get(args.command,args.command),*forwarded])
    return subprocess.run(command,cwd=ROOT).returncode


if __name__ == '__main__':
    raise SystemExit(main())
