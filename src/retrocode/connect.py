# src/retrocode/connect.py
import os
import shutil
import shlex
import subprocess
import tempfile
from typing import Optional, Tuple, List

SSH_OPTIONS = [
    "-o",
    "StrictHostKeyChecking=no",
    "-o",
    "UserKnownHostsFile=/dev/null",
    "-o",
    "ConnectTimeout=10",
]


def _ssh_command(host: str, user: str, pwd: Optional[str] = None) -> List[str]:
    if pwd and shutil.which("sshpass"):
        return ["sshpass", "-p", pwd, "ssh"] + SSH_OPTIONS + [f"{user}@{host}"]
    return ["ssh"] + SSH_OPTIONS + [f"{user}@{host}"]


def _run_ssh(
    host: str,
    user: str,
    pwd: Optional[str],
    remote_cmd: str,
    input_text: Optional[str] = None,
) -> subprocess.CompletedProcess:
    args = _ssh_command(host, user, pwd) + ["sh", "-lc", remote_cmd]
    return subprocess.run(
        args,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=60,
    )


def connect_ssh(host: str, user: str, pwd: Optional[str] = None) -> bool:
    if pwd and not shutil.which("sshpass"):
        return False
    try:
        result = _run_ssh(host, user, pwd, "echo CONNECTED")
        return result.returncode == 0
    except subprocess.SubprocessError:
        return False


def remote_pwd(host: str, user: str, pwd: Optional[str] = None) -> str:
    try:
        result = _run_ssh(host, user, pwd, "pwd")
        if result.returncode == 0:
            return result.stdout.strip()
    except subprocess.SubprocessError:
        pass
    return "."


def _parse_find_list(raw: str) -> List[Tuple[str, bool]]:
    items: List[Tuple[str, bool]] = []
    for part in raw.split("\0"):
        if not part:
            continue
        if "\t" not in part:
            continue
        name, filetype = part.rsplit("\t", 1)
        if name in (".", ".."):
            continue
        items.append((name, filetype == "d"))
    return items


def remote_listdir(
    host: str, user: str, pwd: Optional[str], path: str = "."
) -> List[Tuple[str, bool]]:
    quoted = shlex.quote(path)
    commands = [
        f"find {quoted} -maxdepth 1 -mindepth 1 -printf '%f\t%y\0'",
        f'cd {quoted} && for item in * .[^.]*; do [ "$item" = . ] || [ "$item" = .. ] || if [ -d "$item" ]; then printf \'%s\td\0\' "$item"; else printf \'%s\tf\0\' "$item"; fi; done',
    ]
    for cmd in commands:
        try:
            result = _run_ssh(host, user, pwd, cmd)
            if result.returncode == 0:
                return _parse_find_list(result.stdout)
        except subprocess.SubprocessError:
            continue
    return []


def remote_read_file(host: str, user: str, pwd: Optional[str], path: str) -> str:
    if pwd and not shutil.which("sshpass"):
        raise RuntimeError("sshpass is required for password-based SCP")

    with tempfile.NamedTemporaryFile(delete=False) as tmp_file:
        tmp_path = tmp_file.name

    try:
        remote_source = f"{user}@{host}:{shlex.quote(path)}"
        args = _scp_command(host, user, pwd) + [remote_source, tmp_path]
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            raise RuntimeError(
                result.stderr.strip() or "Failed to read remote file via SCP"
            )
        with open(tmp_path, "r", encoding="utf-8") as file:
            return file.read()
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass


def _scp_command(host: str, user: str, pwd: Optional[str] = None) -> List[str]:
    if pwd and shutil.which("sshpass"):
        return ["sshpass", "-p", pwd, "scp"] + SSH_OPTIONS
    return ["scp"] + SSH_OPTIONS


def remote_write_file(
    host: str, user: str, pwd: Optional[str], path: str, content: str
) -> None:
    if pwd and not shutil.which("sshpass"):
        raise RuntimeError("sshpass is required for password-based SCP")

    with tempfile.NamedTemporaryFile(
        delete=False, mode="w", encoding="utf-8"
    ) as tmp_file:
        tmp_file.write(content)
        tmp_path = tmp_file.name

    try:
        remote_target = f"{user}@{host}:{shlex.quote(path)}"
        args = _scp_command(host, user, pwd) + [tmp_path, remote_target]
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            raise RuntimeError(
                result.stderr.strip() or "Failed to write remote file via SCP"
            )
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
