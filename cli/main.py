"""
HBH CLI — Phase 0.

Subcommands:
    init        Initialize HBH home, database, schema, policy.
    status      Show HBH internal status.
    policy show Show loaded policy (readable).
"""

from __future__ import annotations

import os
import sys
import tempfile
from importlib.resources import files as resource_files
from pathlib import Path

from hbh.core.config import load_config
from hbh.core.database import Database, ensure_schema, is_initialized, validate_schema_version
from hbh.core.policy import load_policy, show_policy, PolicyError

# M4: bundled default policy resource (package data, see pyproject.toml).
_DEFAULT_POLICY_RESOURCE = ("config", "default_policy.yaml")


class ProvisioningError(Exception):
    """Raised when the default policy cannot be safely provisioned."""


def _read_default_policy_resource() -> bytes:
    """Read the default policy YAML shipped inside the hbh package."""
    return resource_files("hbh").joinpath(*_DEFAULT_POLICY_RESOURCE).read_bytes()


def _classify_policy_target(target: str) -> str:
    """
    Classify the policy target path (T6 correction, J-A4-F).

    Returns one of:
        "file"   - regular file, or symlink resolving to a regular file
                   (consistent with core.policy.load_policy's is_file() check)
        "dir"    - directory, including a symlink resolving to a directory
        "other"  - name occupied by anything else (broken symlink, fifo, ...)
        "absent" - name not present at all (follows symlinks; a broken
                   symlink IS present via lexists and must not read absent,
                   because os.link publication would fail with EEXIST)
    """
    if os.path.isdir(target):
        return "dir"
    if os.path.isfile(target):
        return "file"
    if os.path.lexists(target):
        return "other"
    return "absent"


def _policy_target_error(target: str, state: str) -> "ProvisioningError":
    """Build the explicit ProvisioningError for an invalid target state."""
    if state == "dir":
        return ProvisioningError(
            f"policy target path is a directory, not a file: {target}"
        )
    if state == "other":
        return ProvisioningError(
            f"policy target path exists but is not a regular file: {target}"
        )
    # state == "absent" after a publication race: name changed under us
    return ProvisioningError(
        f"policy target path state changed concurrently: {target}"
    )


def _provision_default_policy(config) -> str:
    """
    Ensure the default policy exists at config.policy_path (M4 hybrid init).

    Atomic no-overwrite protocol:
      1. fast path: classify the target. A regular file -> user config
         preserved, no writes ("exists"). A directory or any other
         non-file occupant -> explicit ProvisioningError (never treated
         as valid configuration, never deleted or modified).
      2. write resource bytes to a temp file in the TARGET directory,
         flush + fsync, close.
      3. publish via os.link(tmp, target): atomic, fails with FileExistsError
         if the target already exists (never overwrites, unlike os.replace).
      4. if another process won the race, re-classify the target: a regular
         file -> keep it ("exists"); a directory/other occupant -> explicit
         error (no false success).
      5. the temp file is always removed (success, race, or failure).

    Returns:
        "created" - default policy written
        "exists"  - configuration already present, left byte-for-byte untouched
    Raises:
        ProvisioningError: resource unavailable, invalid target path, or
        publish failed; no empty file is created and existing user
        configuration is never modified.
    """
    target = config.policy_path
    target_dir = os.path.dirname(target) or "."

    state = _classify_policy_target(target)
    if state == "file":
        return "exists"
    if state != "absent":
        raise _policy_target_error(target, state)

    try:
        data = _read_default_policy_resource()
    except Exception as e:
        raise ProvisioningError(
            f"default policy resource unavailable: {e}"
        ) from e
    if not data:
        raise ProvisioningError("bundled default policy resource is empty")

    try:
        fd, tmp = tempfile.mkstemp(
            prefix=".default_policy.", suffix=".tmp", dir=target_dir
        )
    except OSError as e:
        raise ProvisioningError(
            f"cannot create temporary file in {target_dir}: {e}"
        ) from e

    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        try:
            os.link(tmp, target)
        except FileExistsError:
            # Concurrent process created the target after our fast-path
            # check: re-classify instead of assuming a valid config file.
            raced = _classify_policy_target(target)
            if raced == "file":
                return "exists"  # concurrent init won; preserve its target
            raise _policy_target_error(target, raced) from None
        return "created"
    except OSError as e:
        raise ProvisioningError(
            f"failed to publish default policy at {target}: {e}"
        ) from e
    finally:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass


def _usage() -> None:
    sys.stderr.write(
        "Usage: python -m hbh.cli <command>\n"
        "Commands: init, status, policy show\n"
    )


def run() -> int:
    args = sys.argv[1:]

    if not args:
        _usage()
        return 2

    command = args[0]
    subcommand = args[1] if len(args) > 1 else None

    if command == "init":
        return _cmd_init(subcommand)
    elif command == "status":
        return _cmd_status(subcommand)
    elif command == "policy":
        if subcommand != "show":
            sys.stderr.write("Usage: hbh policy show\n")
            return 2
        return _cmd_policy_show()
    else:
        _usage()
        return 2


def _cmd_init(_subcommand: str | None) -> int:
    config = load_config()
    config.ensure_home()

    # M4: provision default policy (atomic, never overwrites user config).
    try:
        policy_status = _provision_default_policy(config)
    except ProvisioningError as e:
        sys.stderr.write(f"ERROR: default policy provisioning failed: {e}\n")
        return 1

    from datetime import datetime, timezone
    db_path = config.db_path

    db = Database.create(config)

    try:
        ensure_schema(db)
        db.close()
    except Exception as e:
        sys.stderr.write(f"ERROR: database initialization failed: {e}\n")
        try:
            db.close()
        except Exception:
            pass
        return 1

    sys.stdout.write(f"HBH initialized.\n")
    sys.stdout.write(f"Home: {config.home}\n")
    sys.stdout.write(f"Database: {db_path}\n")
    sys.stdout.write(f"Schema: v1\n")
    if policy_status == "created":
        sys.stdout.write(f"Policy: default written to {config.policy_path}\n")
    else:
        sys.stdout.write(
            f"Policy: existing configuration preserved at {config.policy_path}\n"
        )
    return 0


def _cmd_status(_subcommand: str | None) -> int:
    config = load_config()
    db_path = config.db_path

    # Check database
    if not Path(db_path).is_file():
        sys.stderr.write("ERROR: database not found. Run 'hbh init' first.\n")
        return 1

    try:
        db = Database.connect(db_path)
    except Exception as e:
        sys.stderr.write(f"ERROR: cannot open database: {e}\n")
        return 1

    try:
        validate_schema_version(db)
        initialized = is_initialized(db)
        schema_version = 1 if initialized else 0
    except Exception as e:
        db.close()
        sys.stderr.write(f"ERROR: database validation failed: {e}\n")
        return 1

    db.close()

    # Check policy
    policy_ok = _check_policy(config)

    sys.stdout.write("HBH\n")
    sys.stdout.write(f"Database: {'OK' if initialized else 'NOT INITIALIZED'}\n")
    sys.stdout.write(f"Schema: v{schema_version}\n")
    sys.stdout.write(f"Policy: {'OK' if policy_ok else 'INVALID'}\n")

    return 0 if (initialized and policy_ok) else 1


def _check_policy(config) -> bool:
    try:
        policy = load_policy(config.policy_path)
        return True
    except PolicyError:
        return False


def _cmd_policy_show() -> int:
    config = load_config()

    try:
        policy = load_policy(config.policy_path)
    except PolicyError as e:
        sys.stderr.write(f"ERROR: Policy validation failed: {e}\n")
        return 1

    sys.stdout.write(show_policy(policy))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(run())
