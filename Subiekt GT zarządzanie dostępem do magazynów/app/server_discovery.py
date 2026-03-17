from __future__ import annotations

import os
import socket
import subprocess
import sys
from collections.abc import Callable, Mapping


REGISTRY_SQL_INSTANCE_PATHS = (
    r"HKLM\SOFTWARE\Microsoft\Microsoft SQL Server\Instance Names\SQL",
    r"HKLM\SOFTWARE\WOW6432Node\Microsoft\Microsoft SQL Server\Instance Names\SQL",
)


def parse_sql_instance_names(registry_output: str) -> list[str]:
    instances: list[str] = []
    for line in registry_output.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("HKEY_"):
            continue
        parts = stripped.split()
        if len(parts) >= 3 and parts[1].startswith("REG_"):
            instances.append(parts[0])
    return instances


def detect_local_computer_name(
    env: Mapping[str, str] | None = None,
    hostname_getter: Callable[[], str] | None = None,
) -> str:
    source = env or os.environ
    candidates = [
        source.get("COMPUTERNAME", "").strip(),
        source.get("HOSTNAME", "").strip(),
    ]
    if hostname_getter is not None:
        candidates.append(hostname_getter().strip())
    else:
        try:
            candidates.append(socket.gethostname().strip())
        except OSError:
            pass

    for value in candidates:
        if value:
            return value
    return "localhost"


def _default_command_runner(command: list[str]) -> str:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if result.returncode != 0:
        return ""
    return (result.stdout or "").strip()


def build_server_candidates(
    computer_name: str,
    instance_names: list[str] | None = None,
) -> list[str]:
    host = computer_name.strip() or "localhost"
    ordered: list[str] = []
    seen: set[str] = set()

    def add(value: str) -> None:
        normalized = value.strip()
        if not normalized:
            return
        lowered = normalized.casefold()
        if lowered in seen:
            return
        seen.add(lowered)
        ordered.append(normalized)

    add(host)
    add("localhost")
    add(".")
    add("(local)")

    deduped_instances: list[str] = []
    for instance_name in instance_names or []:
        normalized = instance_name.strip()
        if not normalized or normalized.casefold() in {item.casefold() for item in deduped_instances}:
            continue
        deduped_instances.append(normalized)

    has_default_instance = any(name.casefold() == "mssqlserver" for name in deduped_instances)
    if not deduped_instances:
        for base in (host, "localhost", "."):
            add(f"{base}\\SQLEXPRESS")
        return ordered

    if has_default_instance:
        add(host)
        add("localhost")
        add(".")
        add("(local)")

    for instance_name in deduped_instances:
        if instance_name.casefold() == "mssqlserver":
            continue
        for base in (host, "localhost", "."):
            add(f"{base}\\{instance_name}")
    return ordered


def discover_sql_server_candidates(
    env: Mapping[str, str] | None = None,
    command_runner: Callable[[list[str]], str] | None = None,
    hostname_getter: Callable[[], str] | None = None,
) -> list[str]:
    host = detect_local_computer_name(env=env, hostname_getter=hostname_getter)
    runner = command_runner
    if runner is None and sys.platform.startswith("win"):
        runner = _default_command_runner

    instance_names: list[str] = []
    if runner is not None:
        for path in REGISTRY_SQL_INSTANCE_PATHS:
            output = runner(["reg", "query", path])
            instance_names.extend(parse_sql_instance_names(output))

    return build_server_candidates(host, instance_names)
