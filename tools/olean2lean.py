#!/usr/bin/env python3
"""Run the proof reader in an existing Lake project."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

TOOL = Path(__file__).resolve().with_name('ExportProof.lean')


def path_in(path, root):
    return path == root or root in path.parents


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True, type=Path, help='existing source-version Lake project')
    parser.add_argument('--toolchain-bin', required=True, type=Path, help='absolute path to the matching bin directory')
    parser.add_argument('--output', required=True, type=Path, help='new JSON file outside this tool repository')
    parser.add_argument('mode', choices=('inspect', 'export'))
    parser.add_argument('module')
    parser.add_argument('declaration')
    args = parser.parse_args()
    project = args.project.resolve(strict=True)
    if not args.toolchain_bin.is_absolute():
        parser.error('--toolchain-bin must be absolute')
    binaries = args.toolchain_bin.resolve(strict=True)
    output = args.output.resolve()
    if path_in(output, TOOL.parent.parent):
        parser.error('--output must be outside this tool repository')
    if output.exists() or args.output.is_symlink():
        parser.error('--output must not already exist')
    if not (project / 'lakefile.lean').is_file() and not (project / 'lakefile.toml').is_file():
        parser.error('no Lake configuration in --project')
    pin = (project / 'lean-toolchain').read_text(encoding='utf-8').strip()
    # Check the release version and use the exact project toolchain, not an elan shim.
    match = re.fullmatch(r'(?:leanprover/lean4:)?v?(\d+\.\d+\.\d+(?:-[\w.]+)?)', pin)
    if not match:
        parser.error('expected an exact Lean release in lean-toolchain; not a channel or nightly')
    for name in ('lean', 'lake'):
        if not (binaries / name).is_file():
            parser.error(f'no {name} binary in --toolchain-bin')
    env = dict(os.environ)
    for name in ('LEAN_PATH', 'LEAN_SRC_PATH', 'LEAN_SYSROOT', 'LEAN', 'LAKE', 'LAKE_HOME', 'ELAN_TOOLCHAIN'):
        env.pop(name, None)
    env['PATH'] = str(binaries) + os.pathsep + env.get('PATH', '')
    env['LEAN_NUM_THREADS'] = '1'
    lean = str(binaries / 'lean')
    lake = str(binaries / 'lake')
    version = subprocess.check_output([lean, '--version'], cwd=project, env=env, text=True)
    found = re.search(r'\bversion ([^,\s]+)', version)
    if not found or found[1] != match[1]:
        parser.error(f'source expects {pin}; selected Lean reports {version.strip()}')
    lake_version = subprocess.check_output([lake, 'env', lean, '--version'], cwd=project, env=env, text=True)
    if lake_version.strip() != version.strip():
        parser.error('Lake environment did not report the selected Lean version')
    result = subprocess.run([lake, 'env', lean, '--run', str(TOOL), args.mode, args.module, args.declaration],
                            cwd=project, env=env, stdout=subprocess.PIPE)
    if result.returncode:
        if args.mode == 'inspect':
            sys.stderr.buffer.write(result.stdout[:4096])
        result.check_returncode()
    record = json.loads(result.stdout)
    if (record.get('schema'), record.get('module'), record.get('declaration')) != (1, args.module, args.declaration):
        raise ValueError('unexpected Lean tool output')
    if args.mode == 'export' and not all(isinstance(record.get(k), str) and record[k] for k in ('type', 'body')):
        raise ValueError('export contains no type or body')
    record['sourceToolchain'] = pin
    record['leanVersion'] = version.strip()
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(output)


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f'Lean or Lake exited with status {exc.returncode}.')
    except json.JSONDecodeError:
        sys.exit('Lean did not emit a single JSON object. Check the source environment.')
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
