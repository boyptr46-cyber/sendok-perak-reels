#!/usr/bin/env python3
"""
Rebuild Sendok Perak Episode 4 with updated voiceovers v02, v04, v05_06:
- Keeps lip-synced host scenes s01 (7.05s), s03 (5.867s), s07 (7.59s)
- Re-normalizes v02, v04, v05_06 and ensures exact 0ms A/V duration match per scene
- Re-renders Ken Burns narration scenes s02, s04, s05_06 aligned to exact sentence pauses
- Rebuilds clean small ASS subtitles aligned to new timings
"""

import os
import subprocess

ASSETS_DIR = "/home/antigravity/ep4/assets"
WORK_DIR = "/home/antigravity/ep4/work"
OUT_VIDEO = "/home/antigravity/ep4/sendok_perak_ep4_reels_1080p.mp4"
ASS_PATH = os.path.join(WORK_DIR, "subtitles.ass")

W, H, FPS = 1080, 1920, 30
SCENE_GAP = 0.12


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


def normalize_narration_audio(src_mp3, out_wav, pad_end=SCENE_GAP):
    """Normalize voiceover to -16 LUFS, 48kHz mono, with trailing pause."""
    af = f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad=pad_dur={pad_end:.4f}"
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", src_mp3,
        "-af", af,
        "-ac", "1", "-ar", "48000",
        out_wav,
    ])
    return get_duration(out_wav)


def pad_wav_exact(src_wav, out_wav, exact_dur):
    """Ensure wav matches exact video duration so there is 0ms cumulative drift."""
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", src_wav,
        "-af", f"apad=whole_dur={exact_dur:.4f}",
        "-t", f"{exact_dur:.4f}",
        "-ac", "1", "-ar", "48000",
        out_wav,
    ])


def make_ken_burns_clip(img_path, dur, out_path, mode="zoom_in"):
    """Render a smooth 1080x1920@30fps Ken Burns clip from a still image."""
    frames = max(1, int(round(dur * FPS)))
    sw, sh = int(W * 1.5), int(H * 1.5)
    if mode == "zoom_in":
        z_expr = f"1.0+0.07*(on/{frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif mode == "zoom_out":
        z_expr = f"1.07-0.07*(on/{frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif mode == "pan_right":
        z_expr = "1.06"
        x_expr = f"(iw-iw/zoom)*(0.2+0.6*(on/{frames}))"
        y_expr = "ih/2-(ih/zoom/2)"
    else:
        z_expr = "1.06"
        x_expr = f"(iw-iw/zoom)*(0.8-0.6*(on/{frames}))"
        y_expr = "ih/2-(ih/zoom/2)"

    vf = (
        f"scale={sw}:{sh}:force_original_aspect_ratio=increase,"
        f"crop={sw}:{sh},"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={W}x{H}:fps={FPS},"
        f"format=yuv420p"
    )
    run([
        "ffmpeg", "-y", "-v", "error",
        "-loop", "1", "-i", img_path,
        "-vf", vf,
        "-t", f"{dur:.4f}",
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-an", out_path,
    ])


def concat_with_xfade(clip_paths, durations, out_path, xfade_dur=0.25):
    inputs = []
    for p in clip_paths:
        inputs += ["-i", p]

    fc_parts = []
    cur_label = "[0:v]"
    cur_dur = durations[0]
    for i in range(1, len(clip_paths)):
        offset = max(0.05, cur_dur - xfade_dur)
        next_label = f"[v{i}]" if i < len(clip_paths) - 1 else "[vout]"
        fc_parts.append(
            f"{cur_label}[{i}:v]xfade=transition=fade:duration={xfade_dur:.3f}:offset={offset:.4f}{next_label}"
        )
        cur_label = next_label
        cur_dur = offset + durations[i]

    run([
        "ffmpeg", "-y", "-v", "error",
        *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", "[vout]",
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-pix_fmt", "yuv420p",
        "-an", out_path,
    ])


def main():
    xf = 0.25

    # 1. Align host audio files to exact host video durations (0ms drift!)
    s01_vdur = get_duration(os.path.join(WORK_DIR, "s01.mp4"))
    s03_vdur = get_duration(os.path.join(WORK_DIR, "s03.mp4"))
    s07_vdur = get_duration(os.path.join(WORK_DIR, "s07.mp4"))

    pad_wav_exact(os.path.join(WORK_DIR, "a_01.wav"), os.path.join(WORK_DIR, "a_01_sync.wav"), s01_vdur)
    pad_wav_exact(os.path.join(WORK_DIR, "a_03.wav"), os.path.join(WORK_DIR, "a_03_sync.wav"), s03_vdur)
    pad_wav_exact(os.path.join(WORK_DIR, "a_06.wav"), os.path.join(WORK_DIR, "a_06_sync.wav"), s07_vdur)

    # 2. Normalize new v02, v04, v05_06
    a02_path = os.path.join(WORK_DIR, "a_02_new.wav")
    a04_path = os.path.join(WORK_DIR, "a_04_new.wav")
    a05_path = os.path.join(WORK_DIR, "a_05_new.wav")
    d2 = normalize_narration_audio(os.path.join(ASSETS_DIR, "v02.mp3"), a02_path)
    d4 = normalize_narration_audio(os.path.join(ASSETS_DIR, "v04.mp3"), a04_path)
    d5 = normalize_narration_audio(os.path.join(ASSETS_DIR, "v05_06.mp3"), a05_path)

    # 3. Rebuild Scene 2 (02a -> 02b -> 02c) aligned to v02 pauses (5.05s, 8.10s)
    d2_total = d2 + 2 * xf
    d2a, d2b = 5.10, 4.40
    d2c = d2_total - d2a - d2b
    c2a = os.path.join(WORK_DIR, "c2a.mp4")
    c2b = os.path.join(WORK_DIR, "c2b.mp4")
    c2c = os.path.join(WORK_DIR, "c2c.mp4")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "02a_hp_malam.jpg"), d2a, c2a, "zoom_in")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "02b_kota_malam.jpg"), d2b, c2b, "zoom_out")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "02c_jendela_bintang.jpg"), d2c, c2c, "zoom_in")
    s02_path = os.path.join(WORK_DIR, "s02.mp4")
    concat_with_xfade([c2a, c2b, c2c], [d2a, d2b, d2c], s02_path, xf)
    s02_vdur = get_duration(s02_path)
    pad_wav_exact(a02_path, os.path.join(WORK_DIR, "a_02_sync.wav"), s02_vdur)

    # 4. Rebuild Scene 4 (04a -> 04b) aligned to v04 sentence break (6.70s)
    d4_total = d4 + xf
    d4a = 6.75
    d4b = d4_total - d4a
    c4a = os.path.join(WORK_DIR, "c4a.mp4")
    c4b = os.path.join(WORK_DIR, "c4b.mp4")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "04a_fajar_peternakan.jpg"), d4a, c4a, "zoom_in")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "04b_boots_ember_susu.jpg"), d4b, c4b, "pan_right")
    s04_path = os.path.join(WORK_DIR, "s04.mp4")
    concat_with_xfade([c4a, c4b], [d4a, d4b], s04_path, xf)
    s04_vdur = get_duration(s04_path)
    pad_wav_exact(a04_path, os.path.join(WORK_DIR, "a_04_sync.wav"), s04_vdur)

    # 5. Rebuild Scene 5_6 (05a -> 05b -> 06) aligned to v05_06 sentence break (7.10s)
    d5_total = d5 + 2 * xf
    d5a, d5b = 3.55, 3.85
    d5c = d5_total - d5a - d5b
    c5a = os.path.join(WORK_DIR, "c5a.mp4")
    c5b = os.path.join(WORK_DIR, "c5b.mp4")
    c5c = os.path.join(WORK_DIR, "c5c.mp4")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "05a_tomat_embun_pagi.jpg"), d5a, c5a, "zoom_in")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "05b_sapi_padang_rumput.jpg"), d5b, c5b, "pan_left")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "06_raka_yakin.jpg"), d5c, c5c, "zoom_in")
    s05_path = os.path.join(WORK_DIR, "s05_06.mp4")
    concat_with_xfade([c5a, c5b, c5c], [d5a, d5b, d5c], s05_path, xf)
    s05_vdur = get_duration(s05_path)
    pad_wav_exact(a05_path, os.path.join(WORK_DIR, "a_05_sync.wav"), s05_vdur)

    scene_durs = [s01_vdur, s02_vdur, s03_vdur, s04_vdur, s05_vdur, s07_vdur]
    print("Exact synced scene durations:", [round(x, 3) for x in scene_durs])

    # 6. Concat synced audio
    audio_files = [os.path.join(WORK_DIR, f"a_{i:02d}_sync.wav") for i in range(1, 7)]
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

    # 7. Concat synced video
    scene_videos = [
        os.path.join(WORK_DIR, "s01.mp4"),
        s02_path,
        os.path.join(WORK_DIR, "s03.mp4"),
        s04_path,
        s05_path,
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

    # 8. Build ASS subtitles aligned to exact silence timestamps of new v02, v04, v05_06
    offsets = []
    acc = 0.0
    for d in scene_durs:
        offsets.append(acc)
        acc += d

    def add_scene_cues(base_t, chunks):
        return [(base_t + s, base_t + e, txt) for s, e, txt in chunks]

    cues = []
    # Scene 1 (lip-synced host 01)
    cues += add_scene_cues(offsets[0], [
        (0.15, 2.95, "Baru aja Raka mulai nyaman\\Ndi SMK Pertanian,"),
        (3.30, 5.10, "eh tiba-tiba datang\\Nkejutan besar"),
        (5.10, 6.85, "dari keluarganya\\Ndi kota!"),
    ])

    # Scene 2 (new v02.mp3 = 13.74s; silences: 1.89-2.47, 4.65-5.40, 7.71-8.40, end 13.40)
    cues += add_scene_cues(offsets[1], [
        (0.05, 2.05, "Di Sendok Perak\\Nepisode empat,"),
        (2.40, 4.85, "handphone Raka berdering\\Ntengah malam."),
        (5.30, 7.85, "Ayahnya yang tegas\\Nmenanyakan satu hal:"),
        (8.30, 10.75, "kapan dia mau serius\\Nbelajar lagi"),
        (10.75, 13.45, "dan kembali ke jalur\\Nsekolah favorit di kota?"),
    ])

    # Scene 3 (host 03)
    cues += add_scene_cues(offsets[2], [
        (0.05, 1.70, "Di situlah Raka sadar..."),
        (2.00, 3.75, "tekanan dari kota"),
        (3.75, 5.50, "ternyata belum\\Nbenar-benar pergi!"),
    ])

    # Scene 4 (new v04.mp3 = 14.03s; silences: 1.89-2.38, 6.30-7.08, 10.54-11.00, end 13.71)
    cues += add_scene_cues(offsets[3], [
        (0.05, 2.05, "Semalaman dia\\Nnggak bisa tidur,"),
        (2.30, 6.45, "terus kepikiran apakah pilihannya\\Nkabur ke sekolah ini salah."),
        (7.00, 10.65, "Tapi begitu matahari terbit\\Ndan lonceng kandang berbunyi,"),
        (10.90, 13.78, "teman-temannya sudah memanggil\\Ndengan penuh semangat."),
    ])

    # Scene 5_6 (new v05_06.mp3 = 14.86s; silences: 4.29-4.93, 6.69-7.53, 8.82-9.22, 11.06-11.87, end 14.54)
    cues += add_scene_cues(offsets[4], [
        (0.05, 4.45, "Melihat kerja keras mereka\\Nmerawat tanaman dan ternak"),
        (4.85, 6.85, "tanpa mengeluh,\\Nhati Raka perlahan tenang."),
        (7.45, 8.95, "Untuk pertama kalinya,"),
        (9.15, 11.20, "dia berani berkata\\Ndalam hati:"),
        (11.75, 14.60, "jalan hidup orang\\Nnggak harus selalu sama."),
    ])

    # Scene 7 (lip-synced host 07)
    cues += add_scene_cues(offsets[5], [
        (0.15, 1.00, "Tapi siap-siap..."),
        (1.25, 3.05, "episode lima nanti\\Nada lomba besar"),
        (3.05, 4.68, "antar sekolah pertanian!"),
        (5.05, 7.35, "Komen lanjut kalau mau\\Ncerita episode limanya!"),
    ])

    build_ass_subtitles(cues, ASS_PATH)
    print(f"Wrote {len(cues)} subtitle cues to {ASS_PATH}")

    # 9. Final 1080p render with top badge + ASS subtitles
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
    print("DONE! Rebuilt Episode 4 with latest v02/v04/v05_06:", OUT_VIDEO)


if __name__ == "__main__":
    main()
