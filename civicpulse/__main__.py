"""Load monthly files or verify the twelve-month dataset."""
import argparse
from pathlib import Path
from civicpulse.loader import load, monthly_files, verify


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input-dir', type=Path, default=Path('.'))
    parser.add_argument('--output-dir', type=Path, default=Path('data'))
    parser.add_argument('--month', help='Load one month, YYYY-MM')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify(args.input_dir, args.output_dir)
    else:
        files = ([args.input_dir / f'VUVL_dockets_{args.month.replace("-", "_")}.csv']
                 if args.month else monthly_files(args.input_dir))
        for path in files:
            load(path, args.output_dir)
        print(f'Loaded {len(files)} file(s). See {args.output_dir}/run_log.csv')


if __name__ == '__main__':
    main()
