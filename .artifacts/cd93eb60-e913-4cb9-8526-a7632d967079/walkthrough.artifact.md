# Sửa lỗi crash khi tải thư mục SSH vào RetroDirectoryTree

## Thay đổi đã thực hiện

Để khắc phục sự cố ứng dụng bị crash khi tải thư mục SSH lên `RetroDirectoryTree`, tôi đã tập trung vào việc cải thiện khả năng tương thích của các lớp `RemotePath` và `RemoteRootEntry` với `DirectoryTree` của Textual.

### `src/retrocode/app.py`

#### `RetroDirectoryTree`

Tôi đã sửa đổi lớp `RemotePath` để đảm bảo nó cung cấp tất cả các thuộc tính và phương thức cần thiết mà `DirectoryTree` của Textual mong đợi, đặc biệt là thuộc tính `path` dưới dạng `pathlib.PurePosixPath`.

```diff
--- a/src/retrocode/app.py
+++ b/src/retrocode/app.py
@@ -72,13 +72,17 @@
                 # Nó cần `.name` để hiển thị trên cây, và chính nó sẽ được nhét vào DirEntry(path)
                 class RemotePath:
                     def __init__(self, full_path, name, is_directory):
-                        self._full_path = full_path
+                        self.path = pathlib.PurePosixPath(full_path) # Textual mong đợi một đối tượng Path
                         self.name = name
                         self._is_dir = is_directory

                     def is_dir(self):
                         return self._is_dir

-                    def __str__(self):
-                        return self._full_path
+                    def is_file(self):
+                        return not self._is_dir
+
+                    # Textual có thể gọi repr() để debug hoặc hiển thị
+                    def __repr__(self):
+                        return f"<RemotePath path='{self.path}' is_dir={self._is_dir}>"

                 content = []
                 for item, is_dir in items:
@@ -102,10 +106,12 @@
         class RemoteRootEntry:
             def __init__(self, p):
                 self.path = p
+                self.name = posixpath.basename(p) or p # Thêm name để hiển thị đúng trên root node
             def is_dir(self):
                 return True
+
+            def is_file(self):
+                return False

         self.root.label = posixpath.basename(target_path) or target_path
         self.root.data = RemoteRootEntry(remote_path_obj)
```

## Kế hoạch xác minh

Vui lòng làm theo các bước sau để xác minh rằng sự cố đã được giải quyết:

1.  **Chạy lại ứng dụng:** Khởi động lại ứng dụng RetroCode của bạn.
2.  **Kết nối SSH:** Sử dụng chức năng SSH của ứng dụng để kết nối với một máy chủ từ xa.
3.  **Duyệt thư mục SSH:** Thử duyệt qua các thư mục khác nhau trên máy chủ SSH trong `RetroDirectoryTree` để đảm bảo rằng ứng dụng không còn bị crash và cây thư mục hiển thị chính xác các tệp và thư mục từ xa.
