#!/usr/bin/env python3
import os
import shutil
import subprocess
from pathlib import Path


def cleanup():
    shutil.rmtree(".venv", ignore_errors=True)


def get_info(service):
    Path(f"logs/{service}").mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["AIRFLOW_UID"] = str(os.getuid())
    result = subprocess.check_output(
        ["docker", "compose", "run", "--rm", service, "bash", "/app/analyze.sh"],
        env=env,
        text=True,
    )
    Path(f"logs/{service}/container_info").write_text(result)


def lsd(path):
    result = subprocess.check_output(["ls", "-la", path], text=True)
    lines = []
    for line in result.splitlines():
        parts = line.split()
        if len(parts) >= 9:
            lines.append(f"{parts[0]} {parts[2]} {parts[3]} {parts[8]}")
    return "\n".join(lines)


def host_info():
    return f"# Details of .venv path\n{lsd('.venv')}"


def test_service(service):
    get_info(service)
    env = os.environ.copy()
    env["AIRFLOW_UID"] = str(os.getuid())
    subprocess.run(
        ["docker", "compose", "run", "--rm", service, "bash", "-c", "ruff check --diff || true && pytest"], env=env
    )
    Path(f"logs/{service}/host_info").write_text(host_info())

def build(service):
    subprocess.check_call(["docker", "compose", "build", service])

if __name__ == "__main__":
    cleanup()
    build("dev1")
    test_service("dev1")
