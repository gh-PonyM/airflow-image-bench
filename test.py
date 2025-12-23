#!/usr/bin/env python3
import os
import shutil
import subprocess
import time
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
    """Build service and measure build time and final image size"""
    start_time = time.time()
    subprocess.check_call(["docker", "compose", "build", service])
    build_time = time.time() - start_time

    # Get the image name from docker-compose
    # TODO: replace with cache docker compose config function that returns a list if service names and images
    result = subprocess.check_output(
        ["docker", "compose", "config"],
        text=True,
    )
    # Extract image name for the service
    image_name = None

    # Get image size
    image_size = subprocess.check_output(
        ["docker", "image", "inspect", image_name, "--format={{.Size}}"],
        text=True,
    ).strip()

    # Convert bytes to human-readable format
    size_bytes = int(image_size)
    size_mb = size_bytes / (1024 * 1024)
    size_gb = size_bytes / (1024 * 1024 * 1024)

    if size_gb >= 1:
        size_human = f"{size_gb:.2f} GB"
    else:
        size_human = f"{size_mb:.2f} MB"

    # Log build metrics
    Path(f"logs/{service}").mkdir(parents=True, exist_ok=True)
    build_info = f"""Build Metrics for {service}
Build Time: {build_time:.2f} seconds
Image Name: {image_name}
Image Size: {size_human} ({size_bytes:,} bytes)
"""
    Path(f"logs/{service}/build_metrics").write_text(build_info)
    print(f"  Build time: {build_time:.2f}s, Image size: {size_human}")


def get_dev_services():
    """Get all services from docker-compose that start with 'dev'"""
    # TODO: replace with json output using image and service name dictionary, return type is dict[str, str]
    result = subprocess.check_output(
        ["docker", "compose", "config", "--services"],
        text=True,
    )
    services = [line.strip() for line in result.splitlines() if line.strip().startswith("dev")]
    return services


if __name__ == "__main__":
    cleanup()
    dev_services = get_dev_services()

    for service in dev_services:
        print(f"Processing service: {service}")
        build(service)
        test_service(service)
