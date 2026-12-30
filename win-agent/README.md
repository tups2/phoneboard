# win-agent

AI chạy trên DGX Spark, điều khiển chuột và bàn phím của một máy Windows cùng mạng LAN.

## 1. Trên DGX Spark

```bash
bash win-agent/spark/setup.sh
```

Lần đầu tải Docker image và khoảng 23 GB mô hình. Khi xong, script in ra **địa chỉ** và **API key**.
Dừng mô hình: `bash win-agent/spark/setup.sh stop`.

## 2. Trên Windows

Cài [Python 3](https://www.python.org/downloads/), mở thư mục `win-agent\windows` rồi nhấp đúp `run.bat`.
Lần đầu nhập địa chỉ và API key ở bước 1 (lưu trong `config.json`, xoá file này để nhập lại).

```bat
run.bat "Mở Notepad và gõ xin chào"
run.bat --auto "Mở Notepad và gõ xin chào"
```

- Mặc định hỏi trước **mọi** thao tác. `--auto` chỉ hỏi trước thao tác bị coi là nguy hiểm.
- **Dừng khẩn cấp:** `Ctrl+Alt+Q`, hoặc đẩy chuột vào góc màn hình.

## Giới hạn

- Chỉ dùng màn hình chính. Không điều khiển được hộp thoại UAC hay ứng dụng chạy quyền Administrator.
- Bộ lọc nguy hiểm của `--auto` không chặn được mọi trường hợp. Hãy thử trong máy ảo hoặc tài khoản phụ trước.
- `runs/` lưu ảnh chụp màn hình từng bước (để gỡ lỗi, sau này fine-tune). Ảnh có thể chứa thông tin riêng tư.
- Kết nối trong LAN là HTTP không mã hoá. Không mở cổng 8000 ra Internet.

## Kiểm thử

```bash
python -m unittest discover -s win-agent/tests
```
