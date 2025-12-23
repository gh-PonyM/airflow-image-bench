#!/usr/bin/env python3
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def get_compose_config():
    """Get docker-compose config as JSON and return dict of service names to image names"""
    result = subprocess.check_output(
        ["docker", "compose", "config", "--format=json"],
        text=True,
    )
    config = json.loads(result)
    services = config.get("services", {})
    return {name: service.get("image", "") for name, service in services.items()}


def cleanup():
    shutil.rmtree(".venv", ignore_errors=True)


def get_info(service):
    Path(f"logs/{service}").mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        ["docker", "compose", "run", "--rm", service, "bash", "/app/analyze.sh"], text=True, capture_output=True
    )
    is_error = result.returncode != 0
    if is_error:
        print(result.stderr)
    Path(f"logs/{service}/container_info").write_text(result.stdout)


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
    subprocess.run(["docker", "compose", "run", "--rm", service, "bash", "-c", "ruff check --diff || true && pytest"])
    Path(f"logs/{service}/host_info").write_text(host_info())


@lru_cache(maxsize=1)
def get_dev_services() -> dict[str, str]:
    """Get all services from docker-compose that start with 'dev'

    Returns:
        dict[str, str]: Dictionary mapping service names to their image names
    """
    config = get_compose_config()
    return {name: image for name, image in config.items() if name.startswith("dev")}


def reset_caches(services: dict[str, str]):
    print("Deleting images and prune caches")
    for img in services.values():
        subprocess.call(["docker", "image", "rm", img])
    subprocess.check_call(["docker", "system", "prune", "-f"])


@contextmanager
def temp_file_in_airflowlib():
    """Context manager to create and cleanup a temporary file in airflowlib"""
    temp_file = Path("airflowlib/cache_test.py")
    try:
        temp_file.write_text("# Temporary file to test Docker build caching\n")
        yield temp_file
    finally:
        if temp_file.exists():
            temp_file.unlink()


def build(service, build_type="initial"):
    """Build service and measure build time and final image size

    Args:
        service: Service name to build
        build_type: Type of build ('initial' or 'cached')
    """
    start_time = time.time()
    subprocess.check_call(["docker", "compose", "build", service])
    build_time = time.time() - start_time

    # Get the image name from cached docker-compose config
    config = get_compose_config()
    image_name = config.get(service)

    if not image_name:
        raise ValueError(f"No image found for service '{service}' in docker-compose config")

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

    build_info = f"""
Build Time: {build_time:.2f} seconds
Image Size: {size_human} ({size_bytes:,} bytes)
"""

    if build_type == "initial":
        title = f"Build Metrics for {service}"
        Path(f"logs/{service}/build_metrics").write_text(title + build_info)
    else:
        with open(f"logs/{service}/build_metrics", "a") as f:
            title = f"Cached Build Metrics for {service} (with source code changed)"
            f.write(title + build_info)

    print(f"  {build_type.capitalize()} build time: {build_time:.2f}s, Image size: {size_human}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build and test Docker Compose services")
    parser.add_argument(
        "service",
        nargs="?",
        help="Specific service to process (must start with 'dev'). If not provided, all dev services will be processed.",
    )
    args = parser.parse_args()

    cleanup()
    Path(".env").write_text(f"AIRFLOW_UID={os.getuid()}")
    dev_services = get_dev_services()
    # must delete all image to free attachment to shared cache layers
    reset_caches(dev_services)
    # Filter services based on argument
    if args.service:
        if args.service not in dev_services:
            print(f"Error: Service '{args.service}' not found in docker-compose config.")
            print(f"Available dev services: {', '.join(dev_services.keys())}")
            sys.exit(1)
        dev_services = {args.service: dev_services[args.service]}
    for service, image in dev_services.items():
        print(f"Processing service: {service} (image: {image})")

        build(service, build_type="initial")
        print(f"Testing cache performance for {service}...")
        with temp_file_in_airflowlib():
            build(service, build_type="cached")

        test_service(service)
