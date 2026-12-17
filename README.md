# Sendok Perak Reels — Automation & Render Pipeline

Repositori resmi untuk log progres, skrip otomatisasi voice clone (**Fish Audio API**), dan skrip render **Full HD 1080×1920 @ 30fps** (FFmpeg + ASS subtitles + lip-sync presisi) untuk seri **Sendok Perak** (Facebook Reels / TikTok / YouTube Shorts).

## Struktur Repositori
- `CHAT_LOG_FACEBOOK.md` — Catatan progres, kalibrasi episode, dan aturan auto-update (sinkron otomatis ke Google Drive **`LOG SCRIPT ANTIGRAFITY`**).
- `scripts/sendok_perak_auto_voice.py` — Generator otomatis `v01.mp3`–`v07.mp3` dari `scenes.json` via Fish Audio API lalu upload langsung ke folder Google Drive `Episode X`.
- `scripts/ep4/` — Skrip render & kalibrasi lip-sync Episode 4 (`build_ep4.py`, `rebuild_lipsync.py`, `rebuild_v245.py`, `rebuild_s03.py`).

## Alur Produksi Otomatis (Mulai Episode 5)
1. Siapkan `scenes.json`, naskah, dan gambar visual di folder Google Drive `Episode X`.
2. Jalankan `scripts/sendok_perak_auto_voice.py --folder-id <DRIVE_FOLDER_ID>` (membutuhkan environment variable `FISH_API_KEY` — jangan simpan API key di dalam repositori).
3. Unggah 3 video Flow AI (`01.mp4`, `03.mp4`, `07.mp4`) ke folder Google Drive `Episode X`.
4. Render video final Full HD 1080p dengan auto lip-sync & subtitle rapi, lalu auto-update `CHAT_LOG_FACEBOOK.md`.
