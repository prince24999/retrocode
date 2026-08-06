#!/bin/bash

# Dừng script ngay lập tức nếu có bất kỳ lệnh nào bị lỗi
set -e

echo "🚀 Bắt đầu quá trình đồng bộ force từ main -> test..."

# 1. Kiểm tra xem có thay đổi nào chưa commit không
if [ -n "$(git status --porcelain)" ]; then
  echo "⚠️  Cảnh báo: Bạn đang có file chưa commit!"
  echo "Vui lòng commit hoặc dùng 'git stash' trước khi chạy script này."
  exit 1
fi

# 2. Chuyển về main và pull code mới nhất
echo "📥 1/4. Đang chuyển về main và pull code mới nhất..."
git checkout main
git pull origin main

# 3. Chuyển sang nhánh test
echo "🔄 2/4. Đang chuyển sang nhánh test..."
git checkout test

# 4. Hard reset nhánh test về giống hệt main
echo "🔥 3/4. Đang force reset nhánh test về theo main..."
git reset --hard main

# 5. Push force đè lên GitHub/Remote
echo "📤 4/4. Đang push force đè nhánh test lên remote..."
git push origin test --force

echo "✅ Thành công! Nhánh 'test' hiện tại đã hoàn toàn giống hệt nhánh 'main'."