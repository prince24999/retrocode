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
    # THAY "sh", "-lc" THÀNH "sh", "-c"
    args = _ssh_command(host, user, pwd) + ["sh", "-c", remote_cmd]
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
        result = _run_ssh(host, user, pwd, "echo CONNECTED")
        return result.returncode == 0
    except subprocess.SubprocessError:
        return False


def remote_pwd(host: str, user: str, pwd: Optional[str] = None) -> str:
    try:
        result = _run_ssh(host, user, pwd, "pwd")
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
            
        # Nếu cuối dòng có dấu / -> đó là thư mục
        if line.endswith("/"):
            name = line[:-1] # cắt bỏ dấu /
            is_dir = True
        else:
            # Có thể có các ký tự đặc biệt khác của ls -F như *, @, |, ký tự thường thì giữ nguyên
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
    """Duyệt file từ xa có in kèm log debug ra console/stderr để bắt lỗi"""
    import sys
    
    # Ép đường dẫn sạch sẽ
    path_clean = path.strip().replace("\0", "")
    quoted = shlex.quote(path_clean)
    
    # log thử xem Textual đang truyền cái gì vào đây
    print(f"\n[DEBUG RetroCode] Đang gọi listdir cho path gốc: '{path}' -> sau khi quote: {quoted}", file=sys.stderr)
    
    # Chuỗi lệnh kiểm tra: In ra đường dẫn hiện tại của shell TRƯỚC và SAU khi cd để xem có bị lỗi không
    cmd = f"echo '--- TRƯỚC CD:'; pwd; cd {quoted} 2>&1 && echo '--- SAU CD:' && pwd && ls -1AF 2>&1"
    
    try:
        result = _run_ssh(host, user, pwd, cmd)
        
        # In toàn bộ kết quả thô từ server trả về ra terminal chạy app để anh nhìn thấy
        print(f"[DEBUG RetroCode] Kết quả thô từ server:\n{result.stdout}", file=sys.stderr)
        
        if result.returncode == 0 and result.stdout.strip():
            # Parse nội dung (chỉ lấy phần sau khi đã cd thành công)
            lines = result.stdout.strip().split("\n")
            
            # Tìm xem vị trí danh sách file thực sự bắt đầu từ đâu
            start_parsing = False
            raw_file_lines = []
            for line in lines:
                if "--- SAU CD:" in line:
                    start_parsing = True
                    continue
                if start_parsing:
                    # Bỏ qua dòng hiển thị pwd của câu lệnh echo pwd phía trên
                    if line.startswith("/") or not line.strip():
                        continue
                    raw_file_lines = [] if "--- TRƯỚC CD:" in line else raw_file_lines
                    raw_file_lines.append(line)
            
            # Nếu không tìm thấy dấu mốc, chứng tỏ câu lệnh cd thất bại hoặc bị văng cấu hình
            if not start_parsing:
                print(f"[DEBUG RetroCode] CẢNH BÁO: Không tìm thấy mốc 'SAU CD'. Lệnh cd có thể đã lỗi!", file=sys.stderr)
                raw_file_lines = lines # fallback dùng tạm toàn bộ
                
            items = _parse_ls_f("\n".join(raw_file_lines))
            return sorted(items, key=lambda x: x[0])
    except subprocess.SubprocessError as e:
        print(f"[DEBUG RetroCode] Lỗi Subprocess: {e}", file=sys.stderr)
    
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
