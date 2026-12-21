#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Duo packaging contract only; never discover, download, launch or install."""
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from types import MappingProxyType
import re

DUO_PROFILE = MappingProxyType({
    "schema": "bananaos.duolite.peel.update-policy.v1",
    "board": "duolite",
    "application": "peel-v0.2.11",
    "transport": "system-trial-ota-only",
    "app_checks": False,
    "app_downloads": False,
    "app_installs": False,
    "manual_destination": "bananaos.settings.updates.trial",
})
SETTINGS_ACTION = "open-system-trial-update-settings"

@dataclass(frozen=True)
class Decision:
    status: str
    destination: str | None = None
    # Intentionally no decision can give permission to run an app updater.
    offer_package: bool = field(default=False, init=False)
    allow_download: bool = field(default=False, init=False)
    allow_install: bool = field(default=False, init=False)

def valid_profile(profile):
    return (
        type(profile) is dict and profile.keys() == DUO_PROFILE.keys()
        and all(type(profile[k]) is type(v) and profile[k] == v for k, v in DUO_PROFILE.items())
    )

def decide(board, profile, action, *, local_button=False, candidate=None):
    """Call before asset discovery/selection. Board and local_button are OS context.

    A local button can yield a fixed UI destination, never a command or
    payload. Reject every candidate even if it claims Duo, trial, or signed.
    This function is not the system OTA verifier and is never used by RG DS.
    """
    if board != "duolite" or not valid_profile(profile):
        return Decision("deny_profile")
    if candidate is not None:
        return Decision("deny_external_package")
    if action == SETTINGS_ACTION and local_button is True:
        return Decision("show_local_trial_settings_only", DUO_PROFILE["manual_destination"])
    return Decision("deny_in_app_update")

_APP_ROLES = frozenset({"profile", "frontend", "core", "probe", "resource", "notice", "license", "docs"})
_OFFICIAL_ASSET = re.compile(r"peel-3ds-v[0-9]+\.[0-9]+\.[0-9]+-bananaos-aarch64\.zip(\..*)?\Z")
_UPDATER_COMPONENT = {"update.py", "updater.py", "build-updater.sh", "peel-updater", "peel-update", "peel_update"}

def valid_bundle_inventory(profile, entries):
    """Static package-assembly gate for declared (path, role) entries.

    The inventory must come from the build, not from a downloaded asset.
    This guard is not a signature, code audit, or runtime permit for a
    renamed binary. Normal build provenance and system OTA checks still apply.
    """
    if not valid_profile(profile) or type(entries) not in (list, tuple) or not entries:
        return False
    seen = set()
    has_profile = False
    for row in entries:
        if type(row) not in (list, tuple) or len(row) != 2:
            return False
        path, role = row
        if type(path) is not str or type(role) is not str or not path or not role:
            return False
        # Prefer a canonical, relative, unambiguous archive file name.
        parts = path.split("/")
        if any(p in ("", ".", "..") for p in parts) or "\\" in path or ":" in path or any(ord(c) < 32 for c in path):
            return False
        norm = PurePosixPath(path).as_posix().casefold()
        leaf = parts[-1].casefold()
        if (norm in seen or role not in _APP_ROLES
                or any(part.casefold() in _UPDATER_COMPONENT for part in parts)
                or _OFFICIAL_ASSET.fullmatch(leaf)):
            return False
        seen.add(norm)
        if path == "duo-trial-update-profile.json" and role == "profile":
            has_profile = True
    return has_profile
