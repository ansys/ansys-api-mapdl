"""Synchronize the proto files from an ansGRPC checkout into this repository.

Usage::

    python scripts/sync_protos.py /path/to/ansysDV/ansGRPC

The script:

* copies the shipped proto files from ``<ansGRPC>/proto`` into
  ``ansys/api/mapdl/v0``, rewriting the ``ansys_kernel.proto`` imports to the
  package path,
* removes any other ``.proto`` file from ``ansys/api/mapdl/v0``,
* reads ``<ansGRPC>/proto/API_VERSION`` (``MAJOR.MINOR``) and, when it is newer
  than the ``MAJOR.MINOR`` of ``ansys/api/mapdl/VERSION``, sets ``VERSION`` to
  ``MAJOR.MINOR.dev0``,
* prints the upstream commit to reference in the pull request.
"""

import argparse
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROTO_DIR = ROOT / "ansys" / "api" / "mapdl" / "v0"
VERSION_FILE = ROOT / "ansys" / "api" / "mapdl" / "VERSION"

# Proto files shipped in ansys-api-mapdl. MapdlUser.proto is intentionally excluded.
SHIPPED_PROTOS = ("ansys_kernel.proto", "mapdl.proto", "mapdl_db.proto")
IMPORT_PREFIX = "ansys/api/mapdl/v0/"

API_VERSION_RE = re.compile(r"^(\d+)\.(\d+)$")
VERSION_RE = re.compile(r"^(\d+)\.(\d+)(?:\.(\d+)|\.dev(\d+))$")


def parse_api_version(text):
    match = API_VERSION_RE.match(text.strip())
    if not match:
        raise ValueError("API_VERSION must be 'MAJOR.MINOR', got %r" % text.strip())
    return int(match.group(1)), int(match.group(2))


def parse_package_major_minor(text):
    match = VERSION_RE.match(text.strip())
    if not match:
        raise ValueError(
            "VERSION must be 'MAJOR.MINOR.PATCH' or 'MAJOR.MINOR.devN', got %r" % text.strip()
        )
    return int(match.group(1)), int(match.group(2))


def rewrite_imports(content):
    def _fix(match):
        path = match.group(1)
        if path.startswith("google/") or path.startswith(IMPORT_PREFIX):
            return match.group(0)
        return 'import "%s%s"' % (IMPORT_PREFIX, path)

    return re.sub(r'import\s+"([^"]+)"', _fix, content)


def upstream_commit(ansgrpc):
    try:
        out = subprocess.check_output(
            ["git", "-C", str(ansgrpc), "log", "-1", "--format=%H %cd", "--date=short", "--", "proto"],
            stderr=subprocess.DEVNULL,
        )
        return out.decode().strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ansgrpc", type=pathlib.Path, help="Path to the ansGRPC directory")
    args = parser.parse_args(argv)

    upstream_proto = args.ansgrpc / "proto"
    api_version_file = upstream_proto / "API_VERSION"
    if not api_version_file.is_file():
        sys.exit("ERROR: %s not found" % api_version_file)

    api = parse_api_version(api_version_file.read_text())
    current = VERSION_FILE.read_text().strip()
    current_api = parse_package_major_minor(current)

    if api < current_api:
        sys.exit(
            "ERROR: upstream API_VERSION %d.%d is older than this repository's VERSION %s"
            % (api + (current,))
        )

    for name in SHIPPED_PROTOS:
        source = upstream_proto / name
        if not source.is_file():
            sys.exit("ERROR: %s not found" % source)
        content = rewrite_imports(source.read_text(encoding="utf-8"))
        with open(str(PROTO_DIR / name), "w", encoding="utf-8", newline="\n") as fid:
            fid.write(content)
        print("Synced   %s" % name)

    for path in sorted(PROTO_DIR.glob("*.proto")):
        if path.name not in SHIPPED_PROTOS:
            path.unlink()
            print("Removed  %s (not shipped upstream)" % path.name)

    if api > current_api:
        new_version = "%d.%d.dev0" % api
        VERSION_FILE.write_text(new_version + "\n")
        print("VERSION  %s -> %s" % (current, new_version))
    else:
        print("VERSION  %s (API %d.%d unchanged)" % ((current,) + api))

    commit = upstream_commit(args.ansgrpc)
    if commit:
        print("\nReference this upstream ansGRPC commit in the pull request:\n  %s" % commit)

    print(
        "\nNext: review 'git diff', then run 'python scripts/check_versions.py' "
        "and 'buf breaking' as described in README.md."
    )


if __name__ == "__main__":
    main()
