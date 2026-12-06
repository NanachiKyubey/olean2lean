# olean2lean

Use the Lean toolchain that built an existing project's `.olean` files to inspect declaration metadata or export one declaration's type and proof expression as Lean text.

This tool can reduce the effort required to migrate proofs between Lean versions. The exported text is a starting point. It does not guarantee that the target version accepts the code. Compile the migrated source with the target toolchain.

## Repository contents

- `tools/ExportProof.lean` imports a selected module and prints metadata or one declaration.
- `tools/read_expr.lean` preserves the original CI statistics reader. It does not export proof bodies.
- `tools/olean2lean.py` checks the project pin and exact Lean version, starts the reader, and writes JSON outside this repository.
- `SKILL.md` describes the safe migration procedure.
- `tests/smoke.py` runs an isolated synthetic fixture. It creates all test files in a temporary directory.

The repository excludes Lean and Mathlib project sources, `.olean` files, and real proof-export output. Do not commit these files.

## Requirements

- Python 3.10 or later.
- A complete Lean and Lake toolchain that matches the source project's exact `lean-toolchain` version.
- The project's existing Lake dependency and build state.

The tool does not download, install, or build a toolchain or dependency. Use the original `lake-manifest.json` and matching caches. Do not add the destination project's cache to the source search path.

Use trusted projects and artifacts only. Lake can evaluate a project configuration. Export also loads Lean environment extensions and can run their initializers.

## Inspect a declaration

```sh
python3 tools/olean2lean.py \
  --project /work/source-project \
  --toolchain-bin /opt/lean-4.36.0/bin \
  --output /tmp/declaration.inspect.json \
  inspect Example.Module Example.theoremName
```

## Export one declaration

```sh
python3 tools/olean2lean.py \
  --project /work/source-project \
  --toolchain-bin /opt/lean-4.36.0/bin \
  --output /tmp/declaration.export.json \
  export Example.Module Example.theoremName
```

`export` refuses to replace an existing output file. It does not export an entire project. Store the result outside this repository, protect it as source material, and inspect it before reuse.

An exported proof term is not proof of successful migration. Compile and check the adapted theorem in the target project. Do not replace a missing body with an axiom, `sorry`, or a skipped kernel check.

## Run the synthetic test

```sh
python3 tests/smoke.py /opt/lean-4.36.0/bin
```

This test creates a temporary Lake project, compiles a synthetic theorem, exports and replays its proof, and removes its temporary files on exit. It does not use project or Mathlib sources from this repository.
