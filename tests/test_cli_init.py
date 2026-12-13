"""
Tests for M4 hybrid initialization — default-policy provisioning (J-A4-I).

Coverage:
  T1  first initialization provisions the bundled default policy
  T2  existing user configuration is never overwritten
  T3  provisioning is idempotent (no duplicates, no changes)
  T4  concurrent initializations: exactly one winner, no overwrite
  T5  missing package resource fails clearly, no empty file
  T6  filesystem failure is reported, temp files cleaned, user file intact
  T7  policy loader finds the provisioned file at config.policy_path
"""

from __future__ import annotations

import os
import threading
from importlib.resources import files
from pathlib import Path

import pytest

from hbh.cli.main import (
    ProvisioningError,
    _cmd_init,
    _provision_default_policy,
)
from hbh.core.config import load_config
from hbh.core.policy import load_policy


def _expected_resource_bytes() -> bytes:
    return files("hbh").joinpath("config", "default_policy.yaml").read_bytes()


def _config_dir(cfg) -> Path:
    return Path(cfg.home) / "config"


# --------------------------------------------------------------------- T1


def test_t1_first_init_provisions_default(monkeypatch, tmp_path):
    """T1: init creates the default policy, byte-identical to the resource."""
    monkeypatch.setenv("HBH_HOME", str(tmp_path / "home"))
    rc = _cmd_init(None)
    assert rc == 0

    target = tmp_path / "home" / "config" / "default_policy.yaml"
    assert target.is_file()
    assert target.read_bytes() == _expected_resource_bytes()


# --------------------------------------------------------------------- T2


def test_t2_existing_user_config_not_overwritten(monkeypatch, tmp_path):
    """T2: a pre-existing user policy survives init byte-for-byte."""
    home = tmp_path / "home"
    monkeypatch.setenv("HBH_HOME", str(home))
    cfg = load_config()
    cfg.ensure_home()
    target = Path(cfg.policy_path)
    custom = b"# hand-edited user policy\nversion: 99\n"
    target.write_bytes(custom)

    rc = _cmd_init(None)
    assert rc == 0
    assert target.read_bytes() == custom


# --------------------------------------------------------------------- T3


def test_t3_provisioning_idempotent(tmp_path):
    """T3: second provisioning reports 'exists', file unchanged, no temps."""
    cfg = load_config(hbhome=str(tmp_path / "home"))
    cfg.ensure_home()

    assert _provision_default_policy(cfg) == "created"
    first = Path(cfg.policy_path).read_bytes()
    assert _provision_default_policy(cfg) == "exists"
    assert Path(cfg.policy_path).read_bytes() == first
    assert first == _expected_resource_bytes()

    leftovers = [p for p in _config_dir(cfg).iterdir()
                 if p.name != "default_policy.yaml"]
    assert leftovers == []


# --------------------------------------------------------------------- T4


def test_t4_concurrent_provisioning_single_winner(tmp_path):
    """T4: N racing threads -> exactly one 'created', target valid."""
    cfg = load_config(hbhome=str(tmp_path / "home"))
    cfg.ensure_home()

    n = 8
    barrier = threading.Barrier(n)
    results: list[str] = []
    lock = threading.Lock()

    def worker():
        barrier.wait()
        try:
            status = _provision_default_policy(cfg)
        except ProvisioningError as e:  # pragma: no cover - failure path
            status = f"error:{e}"
        with lock:
            results.append(status)

    threads = [threading.Thread(target=worker) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert results.count("created") == 1, results
    assert results.count("exists") == n - 1, results

    target = Path(cfg.policy_path)
    assert target.read_bytes() == _expected_resource_bytes()
    leftovers = [p for p in _config_dir(cfg).iterdir()
                 if p.name != "default_policy.yaml"]
    assert leftovers == []


# --------------------------------------------------------------------- T5


def test_t5_missing_resource_fails_clearly(monkeypatch, tmp_path, capsys):
    """T5: unavailable resource -> ProvisioningError, no empty target file."""
    import hbh.cli.main as cli_main

    cfg = load_config(hbhome=str(tmp_path / "home"))
    cfg.ensure_home()

    def _boom():
        raise FileNotFoundError("resource gone")

    monkeypatch.setattr(cli_main, "_read_default_policy_resource", _boom)

    with pytest.raises(ProvisioningError, match="resource unavailable"):
        _provision_default_policy(cfg)

    target = Path(cfg.policy_path)
    assert not target.exists()  # no empty file created

    # CLI surfaces the failure without claiming success
    monkeypatch.setenv("HBH_HOME", str(tmp_path / "home"))
    rc = _cmd_init(None)
    assert rc == 1
    err = capsys.readouterr().err
    assert "default policy provisioning failed" in err


# --------------------------------------------------------------------- T6


def test_t6_filesystem_error_reported_and_cleaned(monkeypatch, tmp_path):
    """T6: publish failure -> error, temp cleaned, existing user file intact."""
    import hbh.cli.main as cli_main

    cfg = load_config(hbhome=str(tmp_path / "home"))
    cfg.ensure_home()
    target = Path(cfg.policy_path)

    # (a) mid-write failure: temp file created, then fsync blows up
    def _bad_fsync(fd):
        raise OSError(30, "read-only filesystem")

    monkeypatch.setattr(os, "fsync", _bad_fsync)
    with pytest.raises(ProvisioningError, match="failed to publish"):
        _provision_default_policy(cfg)
    assert not target.exists()  # no partial/empty target
    assert [p for p in _config_dir(cfg).iterdir()] == []  # temp cleaned

    monkeypatch.undo()

    # (b) existing user file: fast path protects it even if publish layer broken
    custom = b"# user policy kept\n"
    target.write_bytes(custom)

    def _bad_link(src, dst):
        raise OSError(30, "read-only filesystem")

    monkeypatch.setattr(os, "link", _bad_link)
    assert _provision_default_policy(cfg) == "exists"
    assert target.read_bytes() == custom


# --------------------------------------------------------------------- T7


def test_t7_policy_loader_finds_provisioned_file(monkeypatch, tmp_path):
    """T7: after init, load_policy resolves the provisioned file via config."""
    monkeypatch.setenv("HBH_HOME", str(tmp_path / "home"))
    rc = _cmd_init(None)
    assert rc == 0

    cfg = load_config()
    assert cfg.policy_path == str(tmp_path / "home" / "config"
                                  / "default_policy.yaml")
    assert Path(cfg.policy_path).is_file()

    policy = load_policy(cfg.policy_path)  # real loader (needs PyYAML)
    assert policy is not None
