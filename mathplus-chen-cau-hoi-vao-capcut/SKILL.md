---
name: mathplus-chen-cau-hoi-vao-capcut
description: "Chèn đề bài (chữ đen nền trắng, cỡ chữ to, đặt sát đáy video) vào dự án CapCut bài giảng Toán. Đầu vào: tên dự án CapCut + file Word (.docx / link Google Drive) chứa các câu hỏi 'Câu 1, Câu 2...'. Tự lấy nội dung từng câu (bỏ phần nguồn đề/dạng toán/mức độ), dựng ảnh overlay có công thức toán, tìm mốc bắt đầu từng câu theo chữ 'Câu N' thầy viết ở góc trên bên trái bảng, rồi thêm 1 track overlay vào timeline CapCut. Kích hoạt khi người dùng nói 'chèn câu hỏi vào CapCut', 'thêm đề bài dưới video', 'copy nội dung câu hỏi từ file word vào video CapCut'."
---

# MathPlus – Chèn câu hỏi vào CapCut

## Đầu vào / đầu ra
- **Vào:** (1) tên dự án CapCut (thư mục trong `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/`), (2) file Word chứa câu hỏi (đường dẫn local hoặc link Drive/Docs — dùng CLI `gdrive`).
- **Ra:** dự án CapCut đó có thêm **1 track overlay** phía trên track video: mỗi câu là 1 ảnh PNG trong suốt (hộp trắng, viền mảnh, chữ đen Times New Roman 29px) hiển thị trong đúng khoảng thời gian thầy giảng câu đó. Ảnh lưu tại `<thư mục video>/overlays/cau_NN.png`. Bản sao lưu: `<dự án>/.backup_before_overlay/`.

## Quy ước file Word
Mỗi câu: đoạn `Câu N. [Nguồn đề] – Dạng toán: ... (Mức độ ...)` + xuống dòng + đề; sau đó các đoạn `a) ...`, `b) ...`, `c) ...`. Dừng khi gặp hình vẽ / "LỜI GIẢI" / câu kế tiếp. Công thức OMML (căn, phân số, mũ, chỉ số, dấu ′, góc ^...) được chuyển sang HTML. Phần `[Đề ...] – Dạng toán: ...` **luôn bị bỏ**.

## Quy trình cho Agent

### Bước 1 – Xác định mốc bắt đầu từng câu (`--starts`)
Thầy viết tiêu đề `Câu 1: Dạng bài "..."` ở **góc trên bên trái bảng**; Câu N bắt đầu khi tiêu đề đổi sang "Câu N" (sang bảng mới).
```bash
S=/Volumes/data/code/skills/mathplus-chen-cau-hoi-vao-capcut/scripts
# 1) quét thô toàn timeline mỗi 20s -> ra các contact-sheet (mỗi hàng = 1 mốc giây)
python3 $S/sample_titles.py --project "<TÊN DỰ ÁN>" --step 20
# 2) mở từng sheet (read_file) để biết tiêu đề đổi ở khoảng nào, rồi soi kỹ từng mốc:
python3 $S/sample_titles.py --project "<TÊN DỰ ÁN>" --from 170 --to 185 --step 1
```
Chọn mốc = giây (trên **timeline CapCut**) bắt đầu hiện tiêu đề "Câu N" mới (nên chọn lúc bảng đã chuyển, sát chỗ cắt giữa 2 câu). Câu đầu tiên mặc định bắt đầu ở 0s. Ghi nhớ: mỗi overlay kéo dài đến mốc câu kế tiếp, câu cuối kéo dài đến hết timeline.

> Nếu một câu có cả nhiều video/đoạn nối nhau, thời gian trên timeline = cộng dồn các đoạn (sample_titles đã tự quy đổi).

### Bước 2 – Chạy chèn
```bash
python3 $S/insert_questions.py \
  --project "<TÊN DỰ ÁN>" \
  --docx "<file.docx hoặc link Drive>" \
  --starts "1=0,2=178,3=396.883,4=647.483,5=870.967"
```
Script sẽ: đọc Word → dựng PNG bằng Chrome headless → **đóng CapCut** (CapCut ghi đè draft nếu đang mở) → sao lưu → sửa `draft_info.json` (cả bản trong `Timelines/<id>/`), `draft_meta_info.json`, `draft_virtual_store.json` → mở lại CapCut. Chạy lại nhiều lần an toàn (overlay cũ `cau_*` được gỡ trước khi chèn).

Tùy chọn: `--only 1,2` (chỉ vài câu), `--keep-existing` (giữ nguyên các overlay đã chèn, chỉ nối thêm câu mới vào đoạn chưa có ảnh), `--font-size 32`, `--inline-limit 150` (xếp a), b) cùng 1 dòng nếu ngắn), `--out-dir`, `--render-only` (chỉ xuất ảnh, không động tới CapCut), `--no-restart`.

### Bước 3 – Kiểm tra & báo cáo
1. Xem thử overlay: `--render-only --out-dir /tmp/ov`, ghép lên 1 khung hình bằng ffmpeg (`-filter_complex overlay=0:0`) để chắc chữ không che nét viết cuối của thầy (nếu che: giảm `--font-size` hoặc `--inline-limit`).
2. Báo người dùng bảng: Câu → khoảng thời gian → file ảnh; nhắc mở dự án trong CapCut để kiểm tra.
3. Câu nào không có trong `--starts` sẽ bị bỏ qua (script cảnh báo).

## Yêu cầu hệ thống
macOS + CapCut Desktop, `ffmpeg`/`ffprobe`, Google Chrome (hoặc Chromium/Edge/Vivaldi), Python 3 (chỉ thư viện chuẩn), CLI `gdrive` nếu dùng link Drive.

## Lưu ý
- Không đụng tới video gốc/track chính; chỉ thêm 1 track ảnh. Muốn bỏ overlay: xóa track đó trong CapCut hoặc khôi phục từ `.backup_before_overlay/`.
- Ảnh overlay tham chiếu bằng đường dẫn tuyệt đối — đừng xóa/di chuyển thư mục `overlays/`.
- Cỡ chữ mặc định 29px cho video 1920×1080; người dùng từng yêu cầu "to hơn" nên giữ ≥ 29.
