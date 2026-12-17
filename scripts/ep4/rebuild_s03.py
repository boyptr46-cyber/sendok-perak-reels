#!/usr/bin/env python3
"""
Fast Scene 03 lip-sync rebuild for Sendok Perak Episode 4:
- Trims 03.mp4 from 0.55s (dur 6.7667s) at 1.0x native speed
- Splits v03.mp3 at the mid-sentence silence (1.75s) into Phrase 1 and Phrase 2:
    * Phrase 1: atempo=0.85, placed at t=0.25s (matches host lips 0.15s->2.35s)
    * Phrase 2: atempo=1.133, placed at t=3.45s (matches host lips 3.45s->6.45s)
- Reuses already-rendered s01, s02, s04, s05_06, s07 and their synced audio
- Updates subtitle offsets & Scene 3 cue timings and renders final 1080p MP4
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


def main():
    # 1. Re-render s03.mp4 trimmed from 0.55s, exact 6.7667s (203 frames @ 30fps)
    s03_target = 6.7667
    s03_path = os.path.join(WORK_DIR, "s03.mp4")
    vf_s03 = (
        f"scale={W}:{H}:force_original_aspect_ratio=increase,"
        f"crop={W}:{H},unsharp=5:5:0.45:5:5:0.0,fps={FPS},format=yuv420p"
    )
    run([
        "ffmpeg", "-y", "-v", "error",
        "-ss", "0.5500",
        "-i", os.path.join(ASSETS_DIR, "03.mp4"),
        "-t", f"{s03_target:.4f}",
        "-vf", vf_s03,
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-an", s03_path,
    ])
    s03_vdur = get_duration(s03_path)

    # 2. Build 2-part lip-synced audio for v03.mp3 -> a_03_sync.wav
    # First normalize v03.mp3 cleanly, then split Phrase 1 (0..1.70s) & Phrase 2 (2.00..5.65s)
    v03_norm = os.path.join(WORK_DIR, "v03_norm.wav")
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", os.path.join(ASSETS_DIR, "v03.mp3"),
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000",
        "-ac", "1", "-ar", "48000",
        v03_norm,
    ])

    a03_sync = os.path.join(WORK_DIR, "a_03_sync.wav")
    # Phrase 1: trim 0..1.70s -> atempo=0.85 -> adelay 250ms (plays 0.25s..2.02s)
    # Phrase 2: trim 2.00..5.65s -> atempo=1.133 -> adelay 3450ms (plays 3.45s..6.45s)
    fc_a03 = (
        "[0:a]atrim=0:1.70,asetpts=PTS-STARTPTS,atempo=0.85,adelay=250|250[p1];"
        "[0:a]atrim=2.00:5.65,asetpts=PTS-STARTPTS,atempo=1.133,adelay=3450|3450[p2];"
        "[p1][p2]amix=inputs=2:duration=longest:normalize=0,"
        f"apad=whole_dur={s03_vdur:.4f},atrim=0:{s03_vdur:.4f}[aout]"
    )
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", v03_norm,
        "-filter_complex", fc_a03,
        "-map", "[aout]",
        "-ac", "1", "-ar", "48000",
        a03_sync,
    ])

    # 3. Probe exact durations of all 6 synced scenes
    scene_videos = [
        os.path.join(WORK_DIR, "s01.mp4"),
        os.path.join(WORK_DIR, "s02.mp4"),
        s03_path,
        os.path.join(WORK_DIR, "s04.mp4"),
        os.path.join(WORK_DIR, "s05_06.mp4"),
        os.path.join(WORK_DIR, "s07.mp4"),
    ]
    audio_files = [os.path.join(WORK_DIR, f"a_{i:02d}_sync.wav") for i in range(1, 7)]
    scene_durs = [get_duration(v) for v in scene_videos]
    print("Scene video durations:", [round(d, 3) for d in scene_durs])
    print("Scene audio durations:", [round(get_duration(a), 3) for a in audio_files])

    # 4. Re-concat full_audio.wav and raw_video.mp4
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

    # 5. Rebuild ASS subtitles with updated offsets & exact Scene 3 cues
    offsets = []
    acc = 0.0
    for d in scene_durs:
        offsets.append(acc)
        acc += d

    def add_scene_cues(base_t, chunks):
        return [(base_t + s, base_t + e, txt) for s, e, txt in chunks]

    cues = []
    # Scene 1
    cues += add_scene_cues(offsets[0], [
        (0.15, 2.95, "Baru aja Raka mulai nyaman\\Ndi SMK Pertanian,"),
        (3.30, 5.10, "eh tiba-tiba datang\\Nkejutan besar"),
        (5.10, 6.85, "dari keluarganya\\Ndi kota!"),
    ])

    # Scene 2
    cues += add_scene_cues(offsets[1], [
        (0.05, 2.05, "Di Sendok Perak\\Nepisode empat,"),
        (2.40, 4.85, "handphone Raka berdering\\Ntengah malam."),
        (5.30, 7.85, "Ayahnya yang tegas\\Nmenanyakan satu hal:"),
        (8.30, 10.75, "kapan dia mau serius\\Nbelajar lagi"),
        (10.75, 13.45, "dan kembali ke jalur\\Nsekolah favorit di kota?"),
    ])

    # Scene 3 (lip-synced 2-part: P1 0.25-2.05s, pause 2.05-3.45s, P2 3.45-6.45s)
    cues += add_scene_cues(offsets[2], [
        (0.25, 2.25, "Di situlah Raka sadar..."),
        (3.45, 4.95, "tekanan dari kota"),
        (4.95, 6.55, "ternyata belum\\Nbenar-benar pergi!"),
    ])

    # Scene 4
    cues += add_scene_cues(offsets[3], [
        (0.05, 2.05, "Semalaman dia\\Nnggak bisa tidur,"),
        (2.30, 6.45, "terus kepikiran apakah pilihannya\\Nkabur ke sekolah ini salah."),
        (7.00, 10.65, "Tapi begitu matahari terbit\\Ndan lonceng kandang berbunyi,"),
        (10.90, 13.78, "teman-temannya sudah memanggil\\Ndengan penuh semangat."),
    ])

    # Scene 5_6
    cues += add_scene_cues(offsets[4], [
        (0.05, 4.45, "Melihat kerja keras mereka\\Nmerawat tanaman dan ternak"),
        (4.85, 6.85, "tanpa mengeluh,\\Nhati Raka perlahan tenang."),
        (7.45, 8.95, "Untuk pertama kalinya,"),
        (9.15, 11.20, "dia berani berkata\\Ndalam hati:"),
        (11.75, 14.60, "jalan hidup orang\\Nnggak harus selalu sama."),
    ])

    # Scene 7
    cues += add_scene_cues(offsets[5], [
        (0.15, 1.00, "Tapi siap-siap..."),
        (1.25, 3.05, "episode lima nanti\\Nada lomba besar"),
        (3.05, 4.68, "antar sekolah pertanian!"),
        (5.05, 7.35, "Komen lanjut kalau mau\\Ncerita episode limanya!"),
    ])

    build_ass_subtitles(cues, ASS_PATH)
    print(f"Wrote {len(cues)} synced subtitle cues to {ASS_PATH}")

    # 6. Final 1080p encode with badge + subtitles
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
    print("DONE! Rebuilt with Scene 03 lip-sync:", OUT_VIDEO)


if __name__ == "__main__":
    main()
