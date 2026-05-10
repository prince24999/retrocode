#connect.py
from os import stat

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
    try:
        return stat.S_ISDIR(sftp.stat(path).st_mode)
    except:
        return False