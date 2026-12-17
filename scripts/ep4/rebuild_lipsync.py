#!/usr/bin/env python3
"""
Fast lip-sync rebuild for Sendok Perak Episode 4:
- Re-syncs Scene 01 (v01.mp3 at 1.1584x + 0.15s delay against 01.mp4 trimmed from 0.55s)
- Re-syncs Scene 07 (v07.mp3 at 1.225x + 0.15s delay against 07.mp4 at 1.0x trimmed from 0.45s)
- Reuses already-rendered narration scenes (s02, s03, s04, s05_06) and their normalized audio.
"""

import os
import subprocess

ASSETS_DIR = "/home/antigravity/ep4/assets"
WORK_DIR = "/home/antigravity/ep4/work"
OUT_VIDEO = "/home/antigravity/ep4/sendok_perak_ep4_reels_1080p.mp4"
ASS_PATH = os.path.join(WORK_DIR, "subtitles.ass")

W, H, FPS = 1080, 1920, 30


def run(cmd):
    print(">>", " ".join(cmd))
    subprocess.check_call(cmd)


def get_duration(path):
    cmd = [
        "ffprobe", "-v", "quiet",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        path,
    ]
    return float(subprocess.check_output(cmd).decode().strip())


def format_ass_time(sec):
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_ass_subtitles(cues, out_path):
    header = f"""[Script Info]
Title: Sendok Perak Episode 4
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,42,&H0000E6FF,&H0000E6FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,96,96,350,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for start, end, text in cues:
        lines.append(
            f"Dialogue: 0,{format_ass_time(start)},{format_ass_time(end)},Default,,0,0,0,,{text}\n"
        )
    with open(out_path, "w", encoding="utf-8") as f:
        f.writelines(lines)


def make_synced_audio(src_mp3, out_wav, tempo, delay_ms, target_dur):
    """Apply atempo, leading delay, loudnorm, and exact target duration."""
    af = (
        f"atempo={tempo:.5f},"
        f"adelay={delay_ms}|{delay_ms},"
        f"loudnorm=I=-16:TP=-1.5:LRA=11,"
        f"aresample=48000,"
        f"apad=whole_dur={target_dur:.4f}"
    )
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", src_mp3,
        "-af", af,
        "-t", f"{target_dur:.4f}",
        "-ac", "1", "-ar", "48000",
        out_wav,
    ])


def make_trimmed_host_video(src_mp4, out_mp4, start_sec, dur_sec):
    """Trim host video at 1.0x native speed and scale cleanly to 1080x1920@30fps."""
    vf = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,"
        f"crop={W}:{H},unsharp=5:5:0.45:5:5:0.0,fps={FPS},format=yuv420p"
    )
    run([
        "ffmpeg", "-y", "-v", "error",
        "-ss", f"{start_sec:.4f}",
        "-i", src_mp4,
        "-t", f"{dur_sec:.4f}",
        "-vf", vf,
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-an", out_mp4,
    ])


def main():
    # --- Scene 01: exact lip-sync ---
    # 01.mp4 active speech: 0.702s -> 7.318s (6.616s)
    # Trim 01.mp4 start by 0.55s => lips start at 0.152s, end at 6.768s; total scene = 7.05s
    s01_dur = 7.05
    make_trimmed_host_video(
        os.path.join(ASSETS_DIR, "01.mp4"),
        os.path.join(WORK_DIR, "s01.mp4"),
        start_sec=0.55,
        dur_sec=s01_dur,
    )
    make_synced_audio(
        os.path.join(ASSETS_DIR, "v01.mp3"),
        os.path.join(WORK_DIR, "a_01.wav"),
        tempo=1.1584,
        delay_ms=150,
        target_dur=s01_dur,
    )

    # --- Scene 07: exact lip-sync ---
    # 07.mp4 active speech: 0.606s -> 7.696s (7.090s)
    # Trim 07.mp4 start by 0.45s => lips start at 0.156s, end at 7.246s; total scene = 7.59s
    s07_dur = 7.59
    make_trimmed_host_video(
        os.path.join(ASSETS_DIR, "07.mp4"),
        os.path.join(WORK_DIR, "s07.mp4"),
        start_sec=0.45,
        dur_sec=s07_dur,
    )
    make_synced_audio(
        os.path.join(ASSETS_DIR, "v07.mp3"),
        os.path.join(WORK_DIR, "a_06.wav"),
        tempo=1.2250,
        delay_ms=150,
        target_dur=s07_dur,
    )

    # Probe exact durations of all 6 audio segments
    audio_files = [os.path.join(WORK_DIR, f"a_{i:02d}.wav") for i in range(1, 7)]
    scene_durs = [get_duration(p) for p in audio_files]
    print("Updated scene durations:", [round(d, 3) for d in scene_durs])

    # Re-concat full_audio.wav
    audio_list = os.path.join(WORK_DIR, "audio_list.txt")
    with open(audio_list, "w") as f:
        for w in audio_files:
            f.write(f"file '{w}'\n")
    full_audio = os.path.join(WORK_DIR, "full_audio.wav")
    run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", audio_list,
        "-c:a", "pcm_s16le", full_audio,
    ])

    # Re-concat raw_video.mp4
    scene_videos = [
        os.path.join(WORK_DIR, "s01.mp4"),
        os.path.join(WORK_DIR, "s02.mp4"),
        os.path.join(WORK_DIR, "s03.mp4"),
        os.path.join(WORK_DIR, "s04.mp4"),
        os.path.join(WORK_DIR, "s05_06.mp4"),
        os.path.join(WORK_DIR, "s07.mp4"),
    ]
    video_list = os.path.join(WORK_DIR, "video_list.txt")
    with open(video_list, "w") as f:
        for sv in scene_videos:
            f.write(f"file '{sv}'\n")
    raw_video = os.path.join(WORK_DIR, "raw_video.mp4")
    run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", video_list,
        "-c", "copy", raw_video,
    ])

    # Rebuild ASS subtitles with exact updated offsets & sped-up timings for Scene 1 and 7
    offsets = []
    acc = 0.0
    for d in scene_durs:
        offsets.append(acc)
        acc += d

    def add_scene_cues(base_t, chunks):
        return [(base_t + s, base_t + e, txt) for s, e, txt in chunks]

    cues = []
    # Scene 1 (v01 at 1.1584x + 0.15s delay: ends at 6.77s)
    cues += add_scene_cues(offsets[0], [
        (0.15, 2.95, "Baru aja Raka mulai nyaman\\Ndi SMK Pertanian,"),
        (3.30, 5.10, "eh tiba-tiba datang\\Nkejutan besar"),
        (5.10, 6.85, "dari keluarganya\\Ndi kota!"),
    ])

    # Scene 2 (unchanged)
    cues += add_scene_cues(offsets[1], [
        (0.15, 1.70, "Di Sendok Perak\\Nepisode empat,"),
        (1.95, 3.85, "handphone Raka berdering\\Ntengah malam."),
        (4.45, 6.45, "Ayahnya yang tegas\\Nmenanyakan satu hal:"),
        (6.65, 8.95, "kapan dia mau serius\\Nbelajar lagi"),
        (8.95, 11.00, "dan kembali ke jalur\\Nsekolah favorit di kota?"),
    ])

    # Scene 3 (unchanged)
    cues += add_scene_cues(offsets[2], [
        (0.05, 1.70, "Di situlah Raka sadar..."),
        (2.00, 3.75, "tekanan dari kota"),
        (3.75, 5.50, "ternyata belum\\Nbenar-benar pergi!"),
    ])

    # Scene 4 (unchanged)
    cues += add_scene_cues(offsets[3], [
        (0.18, 1.75, "Semalaman dia\\Nnggak bisa tidur,"),
        (1.95, 4.85, "terus kepikiran apakah pilihannya\\Nkabur ke sekolah ini salah."),
        (5.50, 8.30, "Tapi begitu matahari terbit\\Ndan lonceng kandang berbunyi,"),
        (8.45, 11.35, "teman-temannya sudah memanggil\\Ndengan penuh semangat."),
    ])

    # Scene 5_6 (unchanged)
    cues += add_scene_cues(offsets[4], [
        (0.15, 3.15, "Melihat kerja keras mereka\\Nmerawat tanaman dan ternak"),
        (3.35, 4.95, "tanpa mengeluh,\\Nhati Raka perlahan tenang."),
        (5.55, 6.75, "Untuk pertama kalinya,"),
        (6.90, 9.00, "dia berani berkata\\Ndalam hati:"),
        (9.00, 11.35, "jalan hidup orang\\Nnggak harus selalu sama."),
    ])

    # Scene 7 (v07 at 1.225x + 0.15s delay: P1 0.15-0.86, P2 1.31-4.59, P3 5.13-7.24)
    cues += add_scene_cues(offsets[5], [
        (0.15, 1.00, "Tapi siap-siap..."),
        (1.25, 3.05, "episode lima nanti\\Nada lomba besar"),
        (3.05, 4.68, "antar sekolah pertanian!"),
        (5.05, 7.35, "Komen lanjut kalau mau\\Ncerita episode limanya!"),
    ])

    build_ass_subtitles(cues, ASS_PATH)
    print(f"Wrote {len(cues)} synced subtitle cues to {ASS_PATH}")

    # Final encode with badge + subtitles
    badge_font = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    badge_text = "SENDOK PERAK  \u2022  EP. 04"
    vf_final = (
        f"drawtext=fontfile='{badge_font}':text='{badge_text}':"
        f"fontcolor=white:fontsize=30:x=(w-text_w)/2:y=115:"
        f"box=1:boxcolor=black@0.92:boxborderw=18,"
        f"ass='{ASS_PATH}'"
    )

    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", raw_video,
        "-i", full_audio,
        "-vf", vf_final,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-profile:v", "high", "-level", "4.2",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "1",
        "-movflags", "+faststart",
        "-shortest",
        OUT_VIDEO,
    ])
    print("DONE! Rebuilt lip-synced video:", OUT_VIDEO)


if __name__ == "__main__":
    main()
