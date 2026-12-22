"""Load monthly files or verify the twelve-month dataset."""
import argparse
import sys
from pathlib import Path
from civicpulse.loader import load, monthly_files, verify


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('command', nargs='?', choices=['load', 'load-all', 'validate', 'build', 'rebuild', 'profile', 'review', 'statement', 'benchmark', 'findings', 'privacy', 'demo'])
    parser.add_argument('--input-dir', type=Path, default=Path('data/raw'))
    parser.add_argument('--output-dir', type=Path, default=Path('data'))
    parser.add_argument('--month', help='Load one month, YYYY-MM')
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--file', type=Path, help='Load a single monthly CSV')
    parser.add_argument('--expected-sha256', help='Current source checksum required for replacement')
    parser.add_argument('--approval-reference', help='Opaque approval ID required for replacement')
    parser.add_argument('--policy', type=Path, help='Explicit JSON policy; absent decisions stay unresolved')
    parser.add_argument('--provisional-aliases', action='store_true', help='Opt in to proposed spelling mappings')
    parser.add_argument('--quarantine-malformed', action='store_true',
                        help='Set aside width-mismatched CSV records; ambiguous quoting still fails the file')
    parser.add_argument('--event-window', choices=['anchored', 'successive'], help='Explicit exploratory event grouping')
    parser.add_argument('--shutdowns', type=Path, help='Client shutdown CSV, if supplied')
    parser.add_argument('--statement-month', help='Month to snapshot, YYYY-MM')
    parser.add_argument('--statement-revision', default='v1')
    args = parser.parse_args(argv)
    if args.file and args.month:
        parser.error('Choose --file or --month, not both')
    if args.command == 'load' and not (args.file or args.month):
        parser.error('load requires --file or --month')
    if args.command == 'load-all' and (args.file or args.month):
        parser.error('load-all does not accept --file or --month')
    if bool(args.expected_sha256) != bool(args.approval_reference):
        parser.error('--expected-sha256 and --approval-reference must be supplied together')
    if args.expected_sha256 and not (args.file or args.month):
        parser.error('Replacement approval must target a single file or month')
    try:
        from civicpulse.config import read_policy
        policy = read_policy(args.policy)
        if args.provisional_aliases:
            policy.provisional_aliases = True
        if args.event_window:
            policy.event_window = args.event_window
        if args.command == 'demo':
            from civicpulse.demo import create_demo
            target = args.output_dir if args.output_dir != Path('data') else Path('data/demo')
            create_demo(target)
            print('Synthetic demonstration generated separately; no original client files were read.')
        elif args.command == 'validate':
            from civicpulse.validation_check import check
            result = check(args.output_dir,policy)
            print(f"Validation completed: {result['source_rows']} source rows, {result['eligible']} operationally eligible. See validation_report.json.")
        elif args.verify:
            verify(args.input_dir, args.output_dir)
        elif args.command == 'profile':
            from civicpulse.profiling import profile
            result = profile(args.input_dir, args.output_dir)
            print(f"Profiled {result['raw_rows']} raw rows. See profile.json in the output directory.")
        elif args.command in ('review', 'statement', 'benchmark', 'findings', 'privacy'):
            import duckdb
            from civicpulse.reports import publish_statement
            from civicpulse.review import review
            con = duckdb.connect(str(args.output_dir / 'civicpulse.duckdb'), read_only=True)
            try:
                if args.command == 'privacy':
                    from civicpulse.privacy import audit
                    result = audit(con, args.input_dir, args.output_dir)
                    print(f"Privacy audit passed: {result['passed']}. See privacy_audit.json for scope.")
                    if not result['passed']:
                        return 1
                elif args.command == 'benchmark':
                    from civicpulse.benchmark import benchmark
                    result = benchmark(con, args.output_dir)
                    print(f"Measured {result['cases']} query bundles; maximum {result['max_seconds']:.3f} seconds.")
                elif args.command == 'findings':
                    from civicpulse.findings import findings
                    findings(con, args.output_dir)
                    print('Management PDF, reproducible source, evidence and chart files written under the output reports directory.')
                elif args.command == 'review':
                    print(review(con, args.output_dir))
                else:
                    if not args.statement_month:
                        raise ValueError('statement requires --statement-month')
                    publish_statement(con, args.output_dir, args.statement_month, args.statement_revision)
                    print('Local statement snapshot saved. Existing revisions are never overwritten.')
            finally:
                con.close()
        else:
            files = ([] if args.command == 'build' else [args.file] if args.file else
                     [args.input_dir / f'VUVL_dockets_{args.month.replace("-", "_")}.csv']
                     if args.month else monthly_files(args.input_dir))
            if args.command != 'build':
                for path in files:
                    load(path, args.output_dir, expected_sha256=args.expected_sha256,
                         approval_reference=args.approval_reference,
                         quarantine_malformed=args.quarantine_malformed)
                print(f'Processed {len(files)} file(s). See the output run_log.csv and load_attempts.csv')
            if args.command in ('build', 'rebuild'):
                from civicpulse.warehouse import build
                result = build(args.output_dir, args.input_dir / 'VUVL_dockets_targets.csv', policy, args.shutdowns)
                print(f"Analytical build complete: {result['validation']['eligible']} eligible dockets. "
                      f"Regulatory figures available: {result['compliance_ready']}.")
                from civicpulse.loader import connect
                from civicpulse.reports import export_layouts
                con = connect(args.output_dir)
                try:
                    export_layouts(con, args.output_dir)
                    if args.command == 'rebuild':
                        from civicpulse.benchmark import benchmark
                        from civicpulse.findings import findings
                        from civicpulse.privacy import audit
                        from civicpulse.profiling import profile
                        from civicpulse.review import review
                        profile(args.input_dir, args.output_dir)
                        review(con, args.output_dir)
                        findings(con, args.output_dir)
                        benchmark(con, args.output_dir)
                        if not audit(con, args.input_dir, args.output_dir)['passed']:
                            raise ValueError('Privacy audit failed; outputs must not be published')
                        print('Profiling, review evidence, draft reports, findings, benchmark and privacy audit complete.')
                finally:
                    con.close()
    except Exception as error:
        # Do not echo exceptions that may contain malformed source records or PII.
        print(f'Pipeline failed ({type(error).__name__}). Check the safe load_attempts audit.',
              file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
