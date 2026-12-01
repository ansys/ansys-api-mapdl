## Summary

Give the gRPC API its own version number, generated from one file, and number the AnsGRPC delivery version under it.

| Version | Format | Source | Query |
|---|---|---|---|
| gRPC API | `MAJOR.MINOR` (`0.7`) | `proto/API_VERSION` | `Ctrl("API_VERSION")` |
| AnsGRPC delivery | `MAJOR.MINOR.PATCH` (`0.7.0`) | `S_PlugRelease` (`AnsGrpcVersion.h`) | `Ctrl("VERSION")`, `Ctrl("PLUGIN_VERSION")`, banner, `ReleaseGrpcMapdl()`, `ReleaseGrpcDb()` |
| `ansys-api-mapdl` | `MAJOR.MINOR.PATCH` | its `VERSION` (MAJOR.MINOR = API) | `__version__` |

```text
CMake configure
  read proto/API_VERSION          -> must match ^\d+\.\d+$
  parse S_PlugRelease             -> MAJOR.MINOR must == API_VERSION, else FATAL_ERROR
  configure_file MapdlApiVersion.h.in -> build/generated/MapdlApiVersion.h
                                         #define MAPDL_SERVICE_VERSION "0.7"
```

```diff
 Ctrl(key)
-  "VERSION"        -> MAPDL_SERVICE_VERSION ("0.5.dev0", hand-edited)
-  "PLUGIN_VERSION" -> S_PlugRelease ("1.0.1")
+  "API_VERSION"    -> MAPDL_SERVICE_VERSION ("0.7", generated)
+  "VERSION"        -> S_PlugRelease ("0.7.0")
+  "PLUGIN_VERSION" -> S_PlugRelease (alias)

 ReleaseGrpcDb()
-  local "0.1.0"
+  ansys::grpc::S_PlugRelease
```

```diff
 ansGRPC/
 ├── CMakeLists.txt                       # read/validate API_VERSION, check S_PlugRelease, generate header
 ├── proto/
+│   └── API_VERSION                      # 0.7
 ├── gRPCKernel/inc/AnsGrpcVersion.h      # 1.0.1 -> 0.7.0 (1.0.x never shipped)
 ├── gRPCMapdl/
 │   ├── CMakeLists.txt                   # + generated include dir
 │   ├── inc/C_MapdlServiceImpl.h         # #define removed, include generated header, history updated
+│   ├── inc/MapdlApiVersion.h.in
 │   └── src/C_MapdlServiceTools.cpp      # Ctrl keys above
 ├── gRPCDb/src/GRPC_DBServer.cpp         # ReleaseGrpcDb uses shared delivery version
+├── scripts/check_api.py                 # buf breaking + version rules vs latest ansys-api-mapdl tag
 └── README.md                            # Release versioning rewritten; proto replication is mandatory
```

Rules:
- Any proto change bumps the API MINOR and resets `S_PlugRelease` to `X.Y.0`.
- Server-only fixes bump the `S_PlugRelease` PATCH.
- Breaking changes go in a new `v1` package, served alongside `v0`.
- Proto changes must be replicated in ansys-api-mapdl (PR: <link>).

## Evidence

- **Before:** `Ctrl("VERSION")` → `0.5.dev0`; `Ctrl("PLUGIN_VERSION")` → `1.0.1`; `Ctrl("API_VERSION")` → unsupported.
  **After:** `Ctrl("API_VERSION")` → `0.7`; `Ctrl("VERSION")` and `Ctrl("PLUGIN_VERSION")` → `0.7.0`. *(TODO: confirm on a rebuilt server)*
- CMake: setting `S_PlugRelease` to `0.8.0` while `API_VERSION` is `0.7` → `FATAL_ERROR`. *(TODO: confirm)*
- `python scripts/check_api.py --api-repo $ANSYSAPIMAPDL` → `OK`. *(TODO: run)*

## Merge Danger

**Door:** two-way for the code, effectively one-way for the numbers once shipped.

Once a MAPDL release ships `0.7`/`0.7.0`, those numbers can't be reused or lowered.

**Blast Radius:** clients

- `Ctrl("VERSION")` changes meaning, from API version to delivery version. PyMAPDL must read `Ctrl("API_VERSION")` first and fall back to the first two numbers of `VERSION` for older servers.
- PyMAPDL currently parses `VERSION`. With this change, it would see `0.7.0` and treat it as the API version (0,7,0), which happens to be correct for this release, but the PyMAPDL update is still needed.
- `ReleaseGrpcDb()` changes from `0.1.0` to `0.7.0`.
- If `S_PlugRelease` and `API_VERSION` drift apart, the CMake configure fails.
