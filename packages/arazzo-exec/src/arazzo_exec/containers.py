from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator


@contextmanager
def postgres_container(image: str = "postgres:16-alpine") -> Iterator[str]:
    try:
        from testcontainers.postgres import PostgresContainer  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("Install arazzo-exec with [containers] or [all] to use Testcontainers helpers.") from exc
    with PostgresContainer(image) as container:
        yield container.get_connection_url()


@contextmanager
def mysql_container(image: str = "mysql:8.4") -> Iterator[str]:
    try:
        from testcontainers.mysql import MySqlContainer  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("Install arazzo-exec with [containers] or [all] to use Testcontainers helpers.") from exc
    with MySqlContainer(image) as container:
        yield container.get_connection_url()


@contextmanager
def redpanda_container(image: str = "docker.redpanda.com/redpandadata/redpanda:v25.3.15") -> Iterator[str]:
    # Testcontainers Python versions differ in their Redpanda module naming.
    # This helper intentionally tries the common import first and falls back to a generic container.
    try:
        from testcontainers.redpanda import RedpandaContainer  # type: ignore
        with RedpandaContainer(image) as container:
            yield container.get_bootstrap_server()
            return
    except ImportError:
        pass
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(f"Failed to start RedpandaContainer: {exc}") from exc
    try:
        from testcontainers.core.container import DockerContainer  # type: ignore
        from testcontainers.core.waiting_utils import wait_for_logs  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("Install arazzo-exec with [containers] or [all] to use Testcontainers helpers.") from exc
    command = (
        "redpanda start --overprovisioned --smp 1 --memory 512M --reserve-memory 0M "
        "--node-id 0 --check=false --kafka-addr PLAINTEXT://0.0.0.0:9092 "
        "--advertise-kafka-addr PLAINTEXT://127.0.0.1:9092"
    )
    with DockerContainer(image).with_exposed_ports(9092).with_command(command) as container:
        wait_for_logs(container, "Started Kafka API server")
        host = container.get_container_host_ip()
        port = container.get_exposed_port(9092)
        yield f"{host}:{port}"
