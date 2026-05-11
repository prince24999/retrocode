# src/retrocode/connect.py
from importlib.resources import path
import stat, logging
import paramiko

def connect_ssh(host, user, pwd):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(hostname=host, username=user, password=pwd)
        return client
    except Exception as e:
        return None

def is_folder(sftp, path):
    logging.basicConfig(
    filename="retrocode.log",   # tên file log
    filemode="w",               # ghi đè mỗi lần chạy
    level=logging.DEBUG,        # mức log
    format="%(asctime)s - %(levelname)s - %(message)s"
    )
    try:
        return stat.S_ISDIR(sftp.stat(path).st_mode)
    except Exception as e:
        logging.error(f"is_folder error at {path}: {e}")
        return False