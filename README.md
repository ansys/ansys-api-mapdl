### ansys-api-mapdl gRPC Interface Package

This Python package contains the auto-generated gRPC Python interface files for
mapdl.


#### Installation

Provided that these wheels have been published to public PyPI, they can be
installed with:

```
pip install ansys-api-mapdl
```

Otherwise, see the


#### Build

To build the gRPC packages, run:

```
pip install build
python -m build
```

This will create both the source distribution containing just the protofiles
along with the wheel containing the protofiles and build Python interface
files.

Note that the interface files are identical regardless of the version of Python
used to generate them, but the last pre-built wheel for ``grpcio~=1.17`` was
Python 3.7, so to improve your build time, use Python 3.7 when building the
wheel.


#### Manual Deployment

After building the packages, manually deploy them with:

```
pip install twine
twine upload dist/*
```

Note that this is automatically done through CI/CD.


#### Automatic Deployment

This repository contains GitHub CI/CD that enables the automatic building of
source and wheel packages for these gRPC Python interface files. By default,
these are built on PRs, the main branch, and on tags when pushing. Artifacts
are uploaded for each PR.

Releases to PyPI are published from tags; see [Release workflow](#release-workflow).


#### Versioning

The MAPDL gRPC interface involves several components. They share one version
family: **`MAJOR.MINOR` is always the API version**.

| Component | Version | Source of truth | Example |
|---|---|---|---|
| gRPC API (proto files) | `MAJOR.MINOR` | `ansGRPC/proto/API_VERSION` | `0.7` |
| ansGRPC delivery (MAPDL gRPC server) | `MAJOR.MINOR.PATCH`, PATCH = server fixes | `S_PlugRelease` in `ansGRPC/gRPCKernel/inc/AnsGrpcVersion.h` | `0.7.1` |
| `ansys-api-mapdl` (this package) | `MAJOR.MINOR.PATCH`, PATCH = packaging fixes | `ansys/api/mapdl/VERSION` | `0.7.2` |
| PyMAPDL | independent | PyMAPDL repository | `0.72.0` |
| MAPDL product | independent | MAPDL release | 2027 R2 |

The third digit means different things in the server and in this package, and
the two are unrelated: server `0.7.3` and package `0.7.1` both implement API
`0.7`. Only `MAJOR.MINOR` describes compatibility.

At runtime, the package exposes both values:

```python
>>> from ansys.api.mapdl import __version__, __api_version__
>>> __version__, __api_version__
('0.7.2', '0.7')
```

##### API version rules

ansGRPC owns the API version. One version covers all the shipped proto files
(`ansys_kernel.proto`, `mapdl.proto` and `mapdl_db.proto`).

- **MINOR**: any change to the generated code that is backward compatible, such
  as a new RPC, service, message, field or enum value, or a deprecation
  (`[deprecated = true]`). Removed fields must be `reserved`.
- **No bump**: changes to comments or formatting only.
- **MAJOR**: anything that breaks existing clients, such as removing or renaming
  a field, message, RPC, service or file; changing a field type or number; or
  changing the streaming mode of an RPC.

`v0` is stable: breaking changes are **not allowed** in `ansys/api/mapdl/v0`.
A breaking change requires a new API major version. All three proto files are
copied to `ansys/api/mapdl/v1/` (proto packages `ansys.api.mapdl.v1`,
`ansys.api.mapdl_db.v1` and `ansys.api.kernel.v1`), the API version becomes
`1.0`, and `v0` keeps being shipped and served alongside `v1`.

To change a field's type compatibly, add a new field and deprecate the old one
(a MINOR change).

##### Package version rules

- `MAJOR.MINOR.devN` (for example `0.8.dev0`): a new API version is in
  progress (set by the proto synchronization). Development versions are not
  published.
- `MAJOR.MINOR.0`: first release of an API version.
- `MAJOR.MINOR.PATCH`: packaging-only releases (dependency ranges, protobuf or
  gRPC tooling fixes, Python support). The proto files must not change.
- Post-releases (`.postN`) are not used.

After a release, `VERSION` stays at the released value until the next change.
A packaging fix sets the next PATCH directly in its pull request, for example
`0.8.1`.

##### Server version queries

The MAPDL gRPC server reports its versions through the `Ctrl` RPC:

| `Ctrl` key | Returns | Example |
|---|---|---|
| `API_VERSION` | API version | `0.7` |
| `VERSION` | ansGRPC delivery version | `0.7.1` |
| `PLUGIN_VERSION` | ansGRPC delivery version (alias of `VERSION`) | `0.7.1` |

Servers released before API `0.7` do not know `API_VERSION`, and their
`VERSION` returns the old API version, for example `0.5.dev0` in MAPDL 2027 R1.

##### Client compatibility (PyMAPDL)

Clients should check compatibility as follows:

1. Read `Ctrl("API_VERSION")`. If the server does not support it, use the first
   two components of `Ctrl("VERSION")`, ignoring suffixes (`0.5.dev0` means API
   `0.5`).
2. If the server API MAJOR differs from `ansys.api.mapdl.__api_version__`
   MAJOR, raise an error. Any MINOR difference is compatible: RPCs missing on
   older servers fail with `UNIMPLEMENTED`.
3. Gate features on the server API version, for example
   `server_api >= (0, 7)`.
4. Use the delivery version (`Ctrl("VERSION")`) only for logging and for
   working around specific server bugs.
5. Depend on a range of this package, for example
   `ansys-api-mapdl>=0.7,<1`, never on an exact version.

##### Compatibility table

| API | `ansys-api-mapdl` | ansGRPC delivery | First MAPDL release |
|---|---|---|---|
| 0.7 | 0.7.x | 0.7.x | 2027 R2 (expected) |

Before API `0.7`, versions were not aligned. The server `VERSION` returned
`0.3.0` (2021 R2), `0.4.0`, `0.4.1` and then `0.5.dev0` (2022 R2 to 2027 R1),
while this package was released independently up to `0.6.0`.


#### Proto synchronization

The proto files are developed in ansGRPC (`ansGRPC/proto` in the MAPDL source
tree) and copied here. Every proto change in ansGRPC must be replicated in this
repository. `MapdlUser.proto` is not shipped.

1. In ansGRPC, the proto change and the `proto/API_VERSION` bump are made in the
   same change, checked with `ansGRPC/scripts/check_api.py`.
2. In this repository, on a new branch, run:

   ```bash
   python scripts/sync_protos.py /path/to/ansysDV/ansGRPC
   ```

   The script copies the shipped proto files, rewrites their imports to
   `ansys/api/mapdl/v0/...`, removes proto files that are no longer shipped
   and, if the API version changed, sets `VERSION` to `MAJOR.MINOR.dev0`.
3. Check the result locally (requires [buf](https://buf.build/docs/installation)):

   ```bash
   python scripts/check_versions.py
   ```

4. Open a pull request that references the upstream ansGRPC commit printed by
   the script.


#### Release workflow

Syncing does not trigger a release. Proto changes are released when the MAPDL
release that serves them is frozen, so a published API version can no longer
change.

1. In a pull request, set `VERSION` to the final version (`0.8.dev0` becomes
   `0.8.0`; for a packaging fix, `0.8.0` becomes `0.8.1`) and update the
   [Compatibility table](#compatibility-table) when the API version changes.
2. After merging, tag and push from an up-to-date `main`:

   ```bash
   git tag v0.8.0
   git push origin v0.8.0
   ```

3. CI builds the package, checks that the tag equals `v` + `VERSION`, and
   publishes it to PyPI and to GitHub releases.


#### CI checks

The `versions` job runs `python scripts/check_versions.py` on every pull
request and push. It compares the current state with the latest final
`vX.Y.Z` tag lower than `VERSION`:

- `buf breaking` with the `FILE` rules (see `buf.yaml`) must pass.
- If the proto descriptors changed (ignoring comments and formatting),
  `MAJOR.MINOR` must be greater than the baseline's.
- If they did not change, only PATCH may change.
- On tag pushes, the tag must equal `v` + `VERSION`, and `VERSION` must not be
  a development version.
