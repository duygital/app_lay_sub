# Media2MD Studio — Bản chạy trên Windows 10 / 11

## Yêu cầu
- Windows 10/11 và Python 3.10+ (khi cài nhớ tích “Add Python to PATH”).
- FFmpeg được cung cấp qua `imageio-ffmpeg`; không cần cài thủ công.

## Cài đặt & sử dụng
1. Giải nén thư mục dự án.
2. Chạy `CaiDat_Windows.bat` một lần để cài dependencies.
3. Chạy `Chay_Media2MD_Studio.bat` để mở công cụ chuyển đổi tài liệu/media.
4. Chạy `Chay_Subtitle_Studio.bat` để mở công cụ tạo và biên tập phụ đề song ngữ.

## Tính năng Media2MD
- Video/audio sang Markdown và TXT bằng faster-whisper.
- Link YouTube, Shorts, TikTok, Facebook Reels, Instagram (tuỳ khả năng truy cập của nền tảng).
- PDF, PDF scan OCR, ảnh, DOCX, XLSX, PPTX, HTML, CSV, SRT/VTT và TXT.
- Quét kênh/playlist và xử lý hàng loạt.

## Subtitle Studio
- Whisper word-level timestamps, cue grouping theo dấu câu, pause gap và max chars.
- Dịch cue sang tiếng Việt; cue lỗi dịch giữ nguyên ngôn ngữ gốc.
- Preview/edit cue bằng giao diện Tkinter; double-click cột English hoặc Tiếng Việt để sửa.
- Xuất SRT song ngữ và JSON có `start`, `end`, `en`, `vi`, `words[]`.
- Adapter SRT/VTT/TXT. TXT thuần không có timing thì timestamps để `null`, không suy đoán timecode.
- CLI ví dụ: `python subtitle_studio.py "D:\\Videos\\sample.mp4" --translate-vi`.

## Kiểm thử
`python -m unittest discover -s tests`
