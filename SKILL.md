---
name: olean2lean
description: Use a source project's pinned Lean and Lake toolchain to inspect a compiled declaration, export its retained proof term, and validate a port on a target toolchain.
---

# Olean To Lean

Use this skill when a proof must move between Lean versions.

## Rules

- Use the **source** project's existing `lean-toolchain` and `lake-manifest.json` files. Record the source revision and exact dependency revisions.
- Use matching `lean` and `lake` binaries. Do not add the target project's caches to the source search path.
- Run the tool from the source Lake project. Use only trusted projects and artifacts: export loads Lean environment extensions and can run their initializers.
- Set `LEAN_NUM_THREADS=1` unless the project requires another limit.
- Inspect the declaration before export.
- Export one named declaration at a time.
- Write JSON output outside this repository.
- Never copy `.olean`, Lean source, Mathlib source, or exported proof JSON into this repository.
- Treat exported text as a migration aid, not as proof of compilation.
- Recompile the migrated Lean source with the target toolchain and run its normal checks.
- Stop if the project uses a channel or nightly toolchain instead of an exact release.

## Procedure

1. Select the source project and read `lean-toolchain`.
2. Select the matching toolchain `bin` directory.
3. Run `tools/read_expr.lean` only when you need a quick declaration-size and constant-reference inventory. It does not print proof bodies.
4. Run `tools/olean2lean.py` in `inspect` mode.
5. Check `olean`, `definedIn`, and `hasBody` in the JSON record. Review the direct constant references.
6. If the body is absent, check the original build output and its private sidecars. Do not add an axiom.
7. Run `tools/olean2lean.py` in `export` mode. Select a new output path outside this repository.
8. Keep the target statement. Use the exported type to compare it with the source statement.
9. Adapt the proof and its imports in a separate target worktree. Fix renamed constants and changed types first.
10. Run the target project's normal Lean checks. Check its final declarations and allowed axioms.
11. Keep the exported JSON and all build results outside this repository.

## Commands

```sh
python3 tools/olean2lean.py \
  --project /path/to/source-project \
  --toolchain-bin /opt/lean/bin \
  --output /tmp/declaration.inspect.json \
  inspect Module.Name declarationName

python3 tools/olean2lean.py \
  --project /path/to/source-project \
  --toolchain-bin /opt/lean/bin \
  --output /tmp/declaration.export.json \
  export Module.Name declarationName
```

`inspect` reports the declaration kind, source module, type and body availability, and referenced constants.
`export` also reports pretty-printed type and body text.
