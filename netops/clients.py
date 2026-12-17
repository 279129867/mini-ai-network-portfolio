from __future__ import annotations

from pathlib import Path

from .config import Device, RoceHost, get_secret


class ClientError(RuntimeError):
    """Raised when a real device client is unavailable or a command fails."""


class FixtureClient:
    """Return local fixture files instead of opening a network connection.

    This is the only client used by the zero-cost demo. It makes the demo
    deterministic and makes the report's synthetic origin obvious.
    """

    def __init__(self, fixtures_dir: str | Path, command_map: dict[str, str]):
        self.fixtures_dir = Path(fixtures_dir)
        self.command_map = command_map

    def send_command(self, device: Device, command: str) -> str:
        pattern = self.command_map.get(command)
        if pattern is None:
            raise ClientError(f"fixture command is not mapped: {command}")
        path = self.fixtures_dir / pattern.format(device=device.name)
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise ClientError(f"fixture not found: {path}") from exc


class NetmikoClient:
    """Read-only SSH client for Arista EOS and compatible devices.

    netmiko is imported lazily so the zero-cost demo has no third-party
    dependency. Only show commands are issued by this project.
    """

    def send_command(self, device: Device, command: str) -> str:
        try:
            from netmiko import ConnectHandler
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise ClientError(
                "Real-device mode needs netmiko. Install requirements-real.txt first."
            ) from exc

        password = get_secret(device.password_env, label=f"{device.name} password")
        params: dict[str, object] = {
            "device_type": device.device_type,
            "host": device.host,
            "port": device.port,
            "username": device.username,
            "password": password or "",
            "conn_timeout": 10,
        }
        if device.ssh_key:
            params["use_keys"] = True
            params["key_file"] = device.ssh_key

        try:
            with ConnectHandler(**params) as connection:
                return connection.send_command(command, read_timeout=90)
        except Exception as exc:  # noqa: BLE001 - surface the vendor error to the operator
            raise ClientError(f"{device.name}: command failed: {command}: {exc}") from exc


class LinuxSshClient:
    """Small Paramiko wrapper for read-only Linux commands over SSH."""

    def run(self, host: RoceHost, command: str) -> str:
        try:
            import paramiko
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise ClientError(
                "Real host mode needs paramiko. Install requirements-real.txt first."
            ) from exc

        password = get_secret(host.password_env, label=f"{host.name} password")
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            client.connect(
                hostname=host.host,
                port=host.port,
                username=host.username,
                password=password,
                key_filename=host.ssh_key,
                timeout=10,
                look_for_keys=bool(host.ssh_key),
                allow_agent=False,
            )
            stdin, stdout, stderr = client.exec_command(command, timeout=30)
            del stdin
            output = stdout.read().decode("utf-8", errors="replace")
            error = stderr.read().decode("utf-8", errors="replace")
            if error.strip():
                raise ClientError(f"{host.name}: {error.strip()}")
            return output
        except ClientError:
            raise
        except Exception as exc:  # noqa: BLE001 - surface the SSH error to the operator
            raise ClientError(f"{host.name}: SSH command failed: {exc}") from exc
        finally:
            client.close()
