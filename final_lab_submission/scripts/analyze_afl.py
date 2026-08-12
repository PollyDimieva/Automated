#!/usr/bin/env python3
import argparse
import os
import subprocess
import re
from typing import Optional


def get_start_time(directory: str):
    stats_file = os.path.join(directory, 'fuzzer_stats')
    assert os.path.exists(stats_file), 'AFL\'s fuzzer_stats not found'
    with open(stats_file) as f:
        start_times = re.findall(r'start_time\s+:\s+(\d+)', f.read())
        assert len(start_times) == 1
        return float(start_times[0])


def get_coverage(directory: str):
    stats_file = os.path.join(directory, 'fuzzer_stats')
    assert os.path.exists(stats_file), 'AFL\'s fuzzer_stats not found'
    with open(stats_file) as f:
        text = f.read()
    m = re.search(r'bitmap_cvg\s+:\s+([0-9]+(?:\.[0-9]+)?)%', text)
    if not m:
        m = re.search(r'bitmap_cvg\s+:\s+([0-9]+(?:\.[0-9]+)?)', text)
    if not m:
        return None
    return float(m.group(1))


def get_errors(directory: str, binary: str):
    print('[INFO] getting errors from', directory)
    assert os.path.isfile(binary), "Binary must be a file"
    assert os.path.isdir(directory), "Directory must be a directory"
    crash_path = os.path.join(directory, 'crashes')
    assert os.path.isdir(crash_path), "AFL output dir must contain a 'crashes' directory"
    for crash_file in os.listdir(crash_path):
        if not crash_file.startswith('id:'):
            continue
        crash_file = os.path.join(crash_path, crash_file)
        p = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        print(f'[INFO] running {crash_file=}')
        with open(crash_file, "rb") as f:
            content = f.read()
            _, err = p.communicate(content)
            err = err.decode()
            print('[INFO] stderr:', err)
            errs = re.findall(r'(error_\d+)', err)
            for err in errs:
                time = os.path.getctime(crash_file)
                print(f'[INFO] Found: "{err}" at "{time=:.2f}" for {content=}')
                yield (err, time)
            if len(errs) == 0:
                print(f'[WARN] no error found in {crash_file=}')


def print_errors(errors, directory, start_time: float, coverage: Optional[float]):
    error_dict = dict()
    for error, time in errors:
        if error not in error_dict or time < error_dict[error]:
            error_dict[error] = time
    print('\nSummary:')
    if coverage is not None:
        print(f'Coverage: {coverage:.2f}% bitmap coverage')
    errors = set(errors)
    for error, time in sorted(error_dict.items()):
        print(f'{error} found in {time-start_time:.2f}s')
    print(f'Found {len(error_dict)} unique errors in "{directory}"')


def main():
    parser = argparse.ArgumentParser(description="Utility for finding error codes after running AFL on the RERS challenges")
    parser.add_argument('directory', type=str, help='the output directory of afl')
    parser.add_argument('binary', type=str, help='the binary to run the test files through')
    args = parser.parse_args()
    errors = list(get_errors(args.directory, args.binary))
    start_time = get_start_time(args.directory)
    coverage = get_coverage(args.directory)
    print_errors(errors, args.directory, start_time, coverage)


if __name__ == '__main__':
    main()
