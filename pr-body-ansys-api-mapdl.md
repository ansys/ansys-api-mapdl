## Summary

Package `MAJOR.MINOR` now **is** the gRPC API version (ansGRPC `proto/API_VERSION`); `PATCH` is packaging-only.

```text
ansGRPC proto/API_VERSION = 0.7  ──sync_protos.py──▶  VERSION = 0.7.dev0 ──release──▶ 0.7.0
                                                      packaging fix          ──────▶ 0.7.1
```

```diff
 ansys-api-mapdl/
+├── buf.yaml                     # breaking rules: FILE (temporary C_StreamGrpc ignore)
+├── scripts/
+│   ├── sync_protos.py           # copy 3 protos from ansGRPC, rewrite imports, bump VERSION to X.Y.dev0
+│   └── check_versions.py        # enforce version rules + buf breaking vs latest release tag
 ├── .github/workflows/ci.yml     # + `versions` job; release jobs need it
 ├── ansys/api/mapdl/__init__.py  # + __api_version__
 ├── ansys/api/mapdl/v0/
-│   ├── C_StreamGrpc.proto       # not upstream, never served
 │   ├── ansys_kernel.proto       # + ArrayShape, CreateArray*, GetArray*
 │   └── mapdl.proto              # + AnsGetList*
 └── README.md                    # Versioning, rules, PyMAPDL compatibility, sync, release workflow
```

`check_versions.py` rules (baseline = highest final `vX.Y.Z` tag below `VERSION`):

```text
if protos changed (descriptor diff, comments ignored)
  require MAJOR.MINOR > baseline, final release must be X.Y.0
else
  require MAJOR.MINOR == baseline, no .devN
require buf breaking == OK
on tag: tag == "v" + VERSION, not .devN
```

## Evidence

Local runs (buf 1.75.0) against `v0.6.0`:

| Scenario | Result |
|---|---|
| current tree (`0.7.dev0`, new messages) | OK |
| packaging-only `0.6.1` | OK |
| comment/whitespace-only change | "not changed" |
| `.dev` without proto change | ERROR |
| proto addition without bump | ERROR |
| `0.7.0` release, tag `v0.7.0` | OK |
| tag ≠ VERSION / releasing `.dev` | ERROR |
| field type change | ERROR (buf breaking) |
| `C_StreamGrpc.proto` removal without `buf.yaml` ignore | ERROR (rc 100) |

## Merge Danger

**Door:** two-way

Version scheme is documentation + CI; `0.7.dev0` is not released by merging.

**Blast Radius:** CI

New `versions` job gates releases. Removing `C_StreamGrpc_pb2` from the next wheel affects anyone importing it (it was never served by MAPDL). Companion ansGRPC change: `proto/API_VERSION`, `Ctrl("API_VERSION")`, `S_PlugRelease` → `0.7.0`.
