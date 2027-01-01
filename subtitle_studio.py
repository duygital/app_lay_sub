#!/usr/bin/env python3
"""Subtitle Studio: word-timestamped bilingual subtitles for Media2MD Studio.

Usage:
  python subtitle_studio.py input.mp4 --translate-vi
  python subtitle_studio.py https://youtu.be/... --translate-vi
  python subtitle_studio.py transcript.srt --out-dir output
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
import tkinter as tk
import urllib.parse
import urllib.request
import wave
from dataclasses import asdict, dataclass, field
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Iterable

DEFAULT_MODEL = "large-v3-turbo"


@dataclass
class Word:
    text: str
    start: float | None
    end: float | None


@dataclass
class Cue:
    start: float | None
    end: float | None
    en: str
    vi: str = ""
    words: list[Word] = field(default_factory=list)


def ffmpeg_bin() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise RuntimeError("Thiếu FFmpeg. Chạy CaiDat_Windows.bat hoặc cài imageio-ffmpeg.") from exc


def to_wav(source: Path, target: Path) -> float:
    subprocess.run(
        [ffmpeg_bin(), "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", "16000",
         "-c:a", "pcm_s16le", "-loglevel", "error", str(target)],
        check=True, capture_output=True,
    )
    with wave.open(str(target), "rb") as wav:
        return wav.getnframes() / max(1, wav.getframerate())


def download_url(url: str, folder: Path) -> Path:
    try:
        import yt_dlp
    except ImportError as exc:
        raise RuntimeError("Cần yt-dlp để lấy âm thanh từ URL. Cài bằng pip install yt-dlp.") from exc
    opts = {
        "format": "bestaudio/best", "outtmpl": str(folder / "source.%(ext)s"),
        "noplaylist": True, "quiet": True, "no_warnings": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    files = [p for p in folder.glob("source.*") if p.is_file()]
    if not files:
        raise RuntimeError("Không tải được audio từ URL.")
    return files[0]


def transcribe_words(media: Path, model_name: str = DEFAULT_MODEL, language: str = "auto",
                     status=print) -> list[Word]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("Chưa cài faster-whisper. Chạy CaiDat_Windows.bat.") from exc

    with tempfile.TemporaryDirectory(prefix="subtitle_studio_") as tmp:
        wav = Path(tmp) / "audio.wav"
        status("Đang chuẩn hoá audio 16 kHz mono bằng FFmpeg...")
        to_wav(media, wav)
        status(f"Đang nạp Whisper model: {model_name}...")
        model = WhisperModel(model_name, device="auto", compute_type="int8")
        kwargs = {"word_timestamps": True, "vad_filter": True, "condition_on_previous_text": False}
        if language and language != "auto":
            kwargs["language"] = language
        segments, _info = model.transcribe(str(wav), **kwargs)
        result: list[Word] = []
        for segment in segments:
            seg_words = getattr(segment, "words", None) or []
            for item in seg_words:
                token = (item.word or "").strip()
                if token:
                    result.append(Word(token, float(item.start), float(item.end)))
            # Do not fabricate word timings if the model returned no word-level data.
            if not seg_words and (segment.text or "").strip():
                result.append(Word((segment.text or "").strip(), float(segment.start), float(segment.end)))
    return result


def group_words(words: Iterable[Word], max_chars: int = 42, pause_gap: float = 0.65,
                max_duration: float = 6.0) -> list[Cue]:
    cues: list[Cue] = []
    current: list[Word] = []

    def flush():
        nonlocal current
        if not current:
            return
        text = " ".join(w.text for w in current).strip()
        starts = [w.start for w in current if w.start is not None]
        ends = [w.end for w in current if w.end is not None]
        cues.append(Cue(min(starts) if starts else None, max(ends) if ends else None, text, "", list(current)))
        current = []

    for word in words:
        if current:
            prev = current[-1]
            candidate = " ".join(w.text for w in current + [word])
            timed_gap = (word.start - prev.end) if word.start is not None and prev.end is not None else 0.0
            duration = (word.end - current[0].start) if word.end is not None and current[0].start is not None else 0.0
            if timed_gap > pause_gap or len(candidate) > max_chars or (duration > max_duration):
                flush()
        current.append(word)
        token = word.text.rstrip()
        if re.search(r"[.!?…][”’\"')\]]*$", token):
            flush()
    flush()
    return cues


def translate_vi(text: str, source_lang: str = "auto") -> str:
    params = urllib.parse.urlencode({"client": "gtx", "sl": source_lang or "auto", "tl": "vi", "dt": "t", "q": text})
    url = "https://translate.googleapis.com/translate_a/single?" + params
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=25) as response:
        payload = json.loads(response.read().decode("utf-8"))
    translated = "".join(str(part[0]) for part in (payload[0] or []) if part and part[0])
    return translated.strip() or text


def translate_cues(cues: list[Cue], source_lang: str = "auto", status=print) -> None:
    for index, cue in enumerate(cues, 1):
        status(f"Đang dịch cue {index}/{len(cues)}...")
        try:
            cue.vi = translate_vi(cue.en, source_lang)
        except Exception as exc:
            cue.vi = cue.en
            status(f"Cảnh báo: cue {index} giữ nguyên tiếng gốc ({exc}).")


def parse_time(value: str) -> float:
    parts = value.strip().replace(",", ".").split(":")
    if len(parts) == 2:  # WebVTT mm:ss.mmm
        minutes, seconds = parts
        return int(minutes) * 60 + float(seconds)
    if len(parts) == 3:
        hours, minutes, seconds = parts
        return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    raise ValueError(f"Timestamp không hợp lệ: {value}")


def parse_srt_vtt(path: Path) -> list[Cue]:
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    timecode = re.compile(
        r"^((?:\\d{2}:)?\\d{2}:\\d{2}[,.]\\d{3})\\s+-->\\s+"
        r"((?:\\d{2}:)?\\d{2}:\\d{2}[,.]\\d{3})"
    )
    lines = raw.replace("\\r\\n", "\\n").replace("\\r", "\\n").split("\\n")
    cues: list[Cue] = []
    index = 0
    while index < len(lines):
        match = timecode.match(lines[index].strip())
        if not match:
            index += 1
            continue
        start, end = parse_time(match.group(1)), parse_time(match.group(2))
        index += 1
        text_lines = []
        while index < len(lines) and lines[index].strip():
            text_lines.append(re.sub(r"<[^>]*>", "", lines[index]).strip())
            index += 1
        text = re.sub(r"\\s+", " ", " ".join(text_lines)).strip()
        if text:
            cues.append(Cue(start, end, text))
    if not cues and path.suffix.lower() == ".txt":
        text = path.read_text(encoding="utf-8-sig", errors="replace").strip()
        if text:
            # Plain transcripts have no timing information: keep timestamps null.
            cues = [Cue(None, None, line.strip()) for line in re.split(r"(?<=[.!?])\\s+|\\n+", text) if line.strip()]
    if not cues:
        raise ValueError("Không đọc được cue từ file. Hỗ trợ SRT, VTT hoặc TXT.")
    return cues

def stamp(seconds: float | None) -> str:
    if seconds is None:
        return "00:00:00,000"
    ms = max(0, round(seconds * 1000))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def export_files(cues: list[Cue], output: Path, separator: str = " | ") -> tuple[Path, Path]:
    output.mkdir(parents=True, exist_ok=True)
    srt_path, json_path = output / "subtitles_bilingual.srt", output / "subtitles_wordlevel.json"
    srt_blocks = []
    for idx, cue in enumerate(cues, 1):
        # SRT cannot represent untimed plain-text input; omit those cues rather than invent timecodes.
        if cue.start is None or cue.end is None:
            continue
        line = cue.en + (separator + cue.vi if cue.vi else "")
        srt_blocks.append(f"{idx}\n{stamp(cue.start)} --> {stamp(cue.end)}\n{line}")
    srt_path.write_text("\n\n".join(srt_blocks) + ("\n" if srt_blocks else ""), encoding="utf-8")
    payload = {
        "schema_version": 1,
        "separator": separator,
        "cues": [
            {"start": c.start, "end": c.end, "en": c.en, "vi": c.vi,
             "words": [asdict(w) for w in c.words]}
            for c in cues
        ],
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return srt_path, json_path


class SubtitleEditor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Media2MD Studio — Subtitle Studio")
        self.geometry("1120x720")
        self.minsize(850, 560)
        self.cues: list[Cue] = []
        self._build()

    def _build(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        self.source = tk.StringVar()
        ttk.Entry(top, textvariable=self.source).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(top, text="Chọn file", command=self.pick).pack(side="left")
        self.lang = tk.StringVar(value="auto")
        ttk.Label(top, text="Ngôn ngữ:").pack(side="left", padx=(12, 4))
        ttk.Combobox(top, textvariable=self.lang, values=["auto", "en", "vi", "ja", "ko", "zh", "fr", "de"], width=7).pack(side="left")
        self.model = tk.StringVar(value=DEFAULT_MODEL)
        ttk.Label(top, text="Model:").pack(side="left", padx=(10, 4))
        ttk.Combobox(top, textvariable=self.model, values=["large-v3-turbo", "large-v3", "medium", "small", "base"], width=14).pack(side="left")
        ttk.Button(top, text="Tạo phụ đề", command=self.run).pack(side="left", padx=(8, 0))

        opts = ttk.Frame(self, padding=(10, 0, 10, 8))
        opts.pack(fill="x")
        self.translate = tk.BooleanVar(value=True)
        ttk.Checkbutton(opts, text="Dịch tiếng Việt", variable=self.translate).pack(side="left")
        ttk.Label(opts, text="Độ dài cue tối đa:").pack(side="left", padx=(16, 4))
        self.max_chars = tk.IntVar(value=42)
        ttk.Spinbox(opts, from_=20, to=80, textvariable=self.max_chars, width=5).pack(side="left")
        ttk.Label(opts, text="Ngắt khi im lặng (giây):").pack(side="left", padx=(12, 4))
        self.pause = tk.DoubleVar(value=0.65)
        ttk.Spinbox(opts, from_=0.2, to=2.5, increment=0.05, textvariable=self.pause, width=5).pack(side="left")
        ttk.Label(opts, text="Dấu phân cách:").pack(side="left", padx=(12, 4))
        self.separator = tk.StringVar(value=" | ")
        ttk.Entry(opts, textvariable=self.separator, width=8).pack(side="left")

        columns = ("start", "end", "en", "vi")
        self.table = ttk.Treeview(self, columns=columns, show="headings", selectmode="browse")
        for col, label, width in [("start", "Bắt đầu", 100), ("end", "Kết thúc", 100), ("en", "English", 390), ("vi", "Tiếng Việt", 390)]:
            self.table.heading(col, text=label)
            self.table.column(col, width=width, anchor="w")
        self.table.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        self.table.bind("<Double-1>", self.edit_cell)

        bottom = ttk.Frame(self, padding=10)
        bottom.pack(fill="x")
        self.status = tk.StringVar(value="Chọn video/audio hoặc SRT, VTT, TXT.")
        ttk.Label(bottom, textvariable=self.status).pack(side="left", fill="x", expand=True)
        ttk.Button(bottom, text="Xuất SRT + JSON", command=self.save).pack(side="right")

    def pick(self):
        path = filedialog.askopenfilename(filetypes=[("Media / Subtitle", "*.mp4 *.mkv *.mov *.mp3 *.wav *.m4a *.srt *.vtt *.txt"), ("All files", "*.*")])
        if path:
            self.source.set(path)

    def run(self):
        raw = self.source.get().strip()
        if not raw:
            messagebox.showwarning("Thiếu nguồn", "Hãy chọn file hoặc nhập đường dẫn.")
            return
        try:
            if raw.lower().startswith(("http://", "https://")):
                with tempfile.TemporaryDirectory(prefix="subtitle_url_") as tmp:
                    media = download_url(raw, Path(tmp))
                    words = transcribe_words(media, self.model.get(), self.lang.get(), self.set_status)
                    self.cues = group_words(words, self.max_chars.get(), self.pause.get())
            elif Path(raw).suffix.lower() in (".srt", ".vtt", ".txt"):
                self.cues = parse_srt_vtt(Path(raw))
            else:
                self.cues = group_words(transcribe_words(Path(raw), self.model.get(), self.lang.get(), self.set_status),
                                         self.max_chars.get(), self.pause.get())
            if self.translate.get():
                translate_cues(self.cues, self.lang.get(), self.set_status)
            self.refresh()
            self.set_status(f"Hoàn tất: {len(self.cues)} cue.")
        except Exception as exc:
            messagebox.showerror("Không thể tạo phụ đề", str(exc))
            self.set_status("Có lỗi.")

    def set_status(self, message):
        self.status.set(message)
        self.update_idletasks()

    def refresh(self):
        self.table.delete(*self.table.get_children())
        for idx, cue in enumerate(self.cues):
            self.table.insert("", "end", iid=str(idx), values=(stamp(cue.start), stamp(cue.end), cue.en, cue.vi))

    def edit_cell(self, event):
        row = self.table.identify_row(event.y)
        col = self.table.identify_column(event.x)
        if not row or col not in ("#3", "#4"):
            return
        x, y, width, height = self.table.bbox(row, col)
        old = self.table.set(row, col)
        editor = ttk.Entry(self.table)
        editor.place(x=x, y=y, width=width, height=height)
        editor.insert(0, old)
        editor.focus_set()
        def commit(_event=None):
            value = editor.get()
            editor.destroy()
            idx = int(row)
            if col == "#3":
                self.cues[idx].en = value
            else:
                self.cues[idx].vi = value
            self.table.set(row, col, value)
        editor.bind("<Return>", commit)
        editor.bind("<FocusOut>", commit)

    def save(self):
        if not self.cues:
            messagebox.showwarning("Chưa có dữ liệu", "Hãy tạo hoặc mở phụ đề trước.")
            return
        folder = filedialog.askdirectory(title="Chọn thư mục lưu")
        if folder:
            srt, js = export_files(self.cues, Path(folder), self.separator.get())
            messagebox.showinfo("Đã xuất", f"Đã lưu:\n{srt}\n{js}")


def main():
    parser = argparse.ArgumentParser(description="Subtitle Studio — word timestamps, bilingual SRT and JSON")
    parser.add_argument("input", nargs="?", help="Media URL/path or SRT/VTT/TXT")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--language", default="auto")
    parser.add_argument("--translate-vi", action="store_true")
    parser.add_argument("--max-chars", type=int, default=42)
    parser.add_argument("--pause-gap", type=float, default=0.65)
    parser.add_argument("--separator", default=" | ")
    parser.add_argument("--out-dir", default="./_subtitle_output")
    args = parser.parse_args()
    if not args.input:
        SubtitleEditor().mainloop()
        return
    raw = args.input
    if raw.lower().startswith(("http://", "https://")):
        with tempfile.TemporaryDirectory(prefix="subtitle_url_") as tmp:
            media = download_url(raw, Path(tmp))
            words = transcribe_words(media, args.model, args.language)
            cues = group_words(words, args.max_chars, args.pause_gap)
    elif Path(raw).suffix.lower() in (".srt", ".vtt", ".txt"):
        cues = parse_srt_vtt(Path(raw))
    else:
        cues = group_words(transcribe_words(Path(raw), args.model, args.language), args.max_chars, args.pause_gap)
    if args.translate_vi:
        translate_cues(cues, args.language)
    srt, js = export_files(cues, Path(args.out_dir), args.separator)
    print(f"Đã lưu: {srt}\nĐã lưu: {js}")


if __name__ == "__main__":
    main()
