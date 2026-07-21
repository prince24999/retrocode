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

def check_is_sudoer(host: str, user: str, pwd: Optional[str] = None) -> bool:
    """Check if the user has sudo privileges"""
    try:
        # Run sudo -n true. If it succeeds, the user is a sudoer without password. If it fails, we can check groups.
        cmd = "sudo -n true"
        result = run_ssh(host, user, pwd, cmd)
        
        # If exit code = 0, the user is a sudoer without needing a password (NOPASSWD)
        if result.returncode == 0:
            return True
            
        # If the above command fails, try checking by examining the user's groups
        cmd_group = "groups"
        result_group = run_ssh(host, user, pwd, cmd_group)
        groups_output = result_group.stdout.lower()
        
        # In common Linux distributions like Ubuntu/Debian, the privileged group is 'sudo'
        # On CentOS/RHEL/Fedora, this group is named 'wheel'
        if "sudo" in groups_output or "wheel" in groups_output:
            return True
            
    except Exception:
        pass
    return False

def _ssh_command(host: str, user: str, pwd: Optional[str] = None) -> List[str]:
    if pwd and shutil.which("sshpass"):
        return ["sshpass", "-p", pwd, "ssh"] + SSH_OPTIONS + [f"{user}@{host}"]
    return ["ssh"] + SSH_OPTIONS + [f"{user}@{host}"]


def run_ssh(
    host: str,
    user: str,
    pwd: Optional[str],
    remote_cmd: str,
    input_text: Optional[str] = None,
) -> subprocess.CompletedProcess:
    # Sử dụng shlex.quote để đảm bảo remote_cmd được coi là một tham số duy nhất cho sh -c
    args = _ssh_command(host, user, pwd) + ["sh", "-c", shlex.quote(remote_cmd)]
    result = subprocess.run(
        args,
        input=input_text.encode() if input_text else None,
        capture_output=True,
        text=False,
        timeout=30,
    )
    result.stdout = result.stdout.decode('utf-8', errors='replace')
    result.stderr = result.stderr.decode('utf-8', errors='replace')
    return result


def connect_ssh(host: str, user: str, pwd: Optional[str] = None) -> bool:
    if pwd and not shutil.which("sshpass"):
        return False
    try:
        result = run_ssh(host, user, pwd, "echo CONNECTED")
        return result.returncode == 0
    except subprocess.SubprocessError:
        return False


def remote_pwd(host: str, user: str, pwd: Optional[str] = None) -> str:
    try:
        result = run_ssh(host, user, pwd, "pwd")
        if result.returncode == 0:
            # Clean up any null bytes that might have snuck in
            return result.stdout.replace("\0", "").strip()
    except subprocess.SubprocessError:
        pass
    return "."


def _parse_find_list(raw: str) -> List[Tuple[str, bool]]:
    items: List[Tuple[str, bool]] = []
    # Split by newline since null bytes might be converted during SSH
    for part in raw.strip().split("\n"):
        if not part or not part.strip():
            continue
        if "\t" not in part:
            continue
        part = part.strip()
        name, filetype = part.rsplit("\t", 1)
        name = name.replace("\0", "").strip()
        if not name or name in (".", ".."):
            continue
        items.append((name, filetype == "d"))
    return items


def _parse_ls_f(raw: str) -> List[Tuple[str, bool]]:
    items: List[Tuple[str, bool]] = []
    for line in raw.strip().split("\n"):
        line = line.strip().replace("\0", "")
        if not line or line in (".", "..", "./", "../"):
            continue
            
        # if EOL has / -> is Directory
        if line.endswith("/"):
            name = line[:-1] 
            is_dir = True
        else:
            # if there are special characters from ls -F like *, @, |, regular characters then keep as is
            if line.endswith(("*", "@", "|", "=")):
                name = line[:-1]
            else:
                name = line
            is_dir = False
            
        name = name.strip()
        if name:
            items.append((name, is_dir))
    return items

def remote_listdir(
    host: str, user: str, pwd: Optional[str], path: str = "."
) -> List[Tuple[str, bool]]:

    import sys
    
        # Clean the path to remove any null bytes and leading/trailing whitespace
    path_clean = path.strip().replace("\0", "")
    quoted = shlex.quote(path_clean)
    

    print(f"\n[DEBUG RetroCode] Call remote_listdir for path: '{path}' -> AFTER quoting: {quoted}", file=sys.stderr)
    
    
    cmd = f"echo '--- BEFORE CD:'; pwd; cd {quoted} 2>&1 && echo '--- AFTER CD:' && pwd && ls -1AF 2>&1"
    
    try:
        result = run_ssh(host, user, pwd, cmd)
        
        
        print(f"[DEBUG RetroCode] Raw result from server:\n{result.stdout}", file=sys.stderr)
        
        if result.returncode == 0 and result.stdout.strip():
            # Parse content between the markers --- BEFORE CD: and --- AFTER CD:
            lines = result.stdout.strip().split("\n")
            
            # Find the section of output that comes AFTER the CD command to ensure we are parsing the correct directory listing, especially if there are errors or unexpected output BEFORE it
            start_parsing = False
            raw_file_lines = []
            for line in lines:
                if "--- AFTER CD:" in line:
                    start_parsing = True
                    continue
                if start_parsing:
                    
                    if line.startswith("/") or not line.strip():
                        continue
                    raw_file_lines = [] if "--- BEFORE CD:" in line else raw_file_lines
                    raw_file_lines.append(line)
            
            if not start_parsing:
                print(f"[DEBUG RetroCode] WARNING: Nonexist 'AFTER CD'. cd syntax could fail!", file=sys.stderr)
                raw_file_lines = lines # fallback: try to parse everything if we can't find the markers
                
            items = _parse_ls_f("\n".join(raw_file_lines))
            return sorted(items, key=lambda x: x[0])
    except subprocess.SubprocessError as e:
        print(f"[DEBUG RetroCode] Error Subprocess: {e}", file=sys.stderr)
    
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
            text=False,
            timeout=60,
        )
        if result.returncode != 0:
            error_msg = result.stderr.decode('utf-8', errors='replace').strip() if isinstance(result.stderr, bytes) else result.stderr.strip()
            raise RuntimeError(
                error_msg or "Failed to read remote file via SCP"
            )
        with open(tmp_path, "rb") as file:
            data = file.read()
            return data.decode("utf-8", errors="replace")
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
        delete=False, mode="wb"
    ) as tmp_file:
        tmp_file.write(content.encode("utf-8"))
        tmp_path = tmp_file.name

    try:
        remote_target = f"{user}@{host}:{shlex.quote(path)}"
        args = _scp_command(host, user, pwd) + [tmp_path, remote_target]
        result = subprocess.run(
            args,
            capture_output=True,
            text=False,
            timeout=60,
        )
        if result.returncode != 0:
            error_msg = result.stderr.decode('utf-8', errors='replace').strip() if isinstance(result.stderr, bytes) else result.stderr.strip()
            raise RuntimeError(
                error_msg or "Failed to write remote file via SCP"
            )
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
