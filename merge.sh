#!/bin/bash

# Bật chế độ dừng script nếu có lỗi xảy ra
set -e

echo "=== 1. Cập nhật danh sách branch mới nhất từ GitHub ==="
git fetch --prune

echo "=== 2. Đồng bộ đè thẳng tay: test -> main ==="
# Chuyển sang branch main
git checkout main

# Reset thẳng main về vị trí của test trên local
git reset --hard test

# Nếu muốn chắc chắn main giống hệt test bản trên GitHub (phòng xa):
# git reset --hard origin/test

echo "=== 3. Ép GitHub cập nhật theo main mới (Force Push) ==="
git push origin main --force

echo "=== 4. Dọn dẹp (Purge) các branch local mồ côi ==="
# Lệnh này tìm các branch mà ở cột tracking ghi là [gone] (đã bị xóa trên GitHub) và xóa sạch
git branch -vv | grep ': gone]' | awk '{print $1}' | xargs -r git branch -D
git switch test

echo "=== HOÀN THÀNH ==="
echo "Branch main hiện tại đã giống hệt test. Các branch thừa trên local đã bị xóa."
