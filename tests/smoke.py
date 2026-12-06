#!/usr/bin/env python3
"""Test a generated proof in a temporary Lake project. No output is retained."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

TOOL = Path(__file__).resolve().parents[1] / 'tools' / 'olean2lean.py'


def main():
    bins = Path(sys.argv[1]).resolve(strict=True)
    lean = str(bins / 'lean')
    lake = str(bins / 'lake')
    with tempfile.TemporaryDirectory(prefix='olean2lean-smoke-') as folder:
        root = Path(folder)
        env = dict(os.environ, PATH=str(bins) + os.pathsep + os.environ.get('PATH', ''), LEAN_NUM_THREADS='1')
        for key in ('LEAN_PATH', 'LEAN_SRC_PATH', 'LEAN_SYSROOT', 'ELAN_TOOLCHAIN', 'LAKE_HOME', 'LEAN', 'LAKE'):
            env.pop(key, None)
        version = subprocess.check_output([lean, '--version'], env=env, text=True)
        pin = re.search(r'\bversion ([^,\s]+)', version)[1]
        project = root / 'project'
        project.mkdir()
        def write(name, data):
            (project / name).write_text(data, encoding='utf-8')
        def run(args, *, check=True, **kwargs):
            return subprocess.run(args, cwd=project, env=env, check=check, **kwargs)
        write('lean-toolchain', f'leanprover/lean4:v{pin}\n')
        write('lakefile.toml', 'name = "fixture"\n[[lean_lib]]\nname = "Fixture"\n')
        write('Fixture.lean', 'import Lean\n\nnamespace Fixture\n\ntheorem exampleProof (n : Nat) : n = n := rfl\naxiom noBody : True\n\nend Fixture\n')
        run([lake, 'build', 'Fixture'])
        command = [sys.executable, str(TOOL), '--project', str(project), '--toolchain-bin', str(bins)]
        def read(mode, decl, output, *, check=True):
            return run(command + ['--output', str(output), mode, 'Fixture', decl], check=check)
        inspect = root / 'inspect.json'
        export = root / 'export.json'
        absent = root / 'absent.json'
        read('inspect', 'Fixture.exampleProof', inspect)
        info = json.loads(inspect.read_bytes())
        assert info['hasBody'] and info['definedIn'] == 'Fixture' and 'body' not in info
        read('export', 'Fixture.exampleProof', export)
        result = json.loads(export.read_bytes())
        assert result['sourceToolchain'] == f'leanprover/lean4:v{pin}'
        write('Replay.lean', f'import Fixture\n\ntheorem replayed : {result["type"]} :=\n  {result["body"]}\n')
        run([lake, 'env', lean, 'Replay.lean'])
        if len(sys.argv) == 3:
            # Check the exported text in a separate project with no source-version artifacts.
            target = root / 'target'
            target.mkdir()
            target_lean = str(Path(sys.argv[2]).resolve(strict=True) / 'lean')
            (target / 'Replay.lean').write_text(
                f'theorem replayed : {result["type"]} :=\n  {result["body"]}\n', encoding='utf-8')
            subprocess.run([target_lean, 'Replay.lean'], cwd=target, env=env, check=True)
            print(f'Lean {pin} export replayed on the target toolchain.')
        assert read('export', 'Fixture.noBody', absent, check=False).returncode != 0 and not absent.exists()
        old_output = export.read_bytes()
        assert read('export', 'Fixture.exampleProof', export, check=False).returncode != 0
        assert export.read_bytes() == old_output
        write('lean-toolchain', 'leanprover/lean4:v0.0.0\n')
        assert read('inspect', 'Fixture.exampleProof', absent, check=False).returncode != 0 and not absent.exists()
        print(f'Lean {pin}: pin check, inspect, export, replay, and failure checks passed.')


if __name__ == '__main__':
    main()
