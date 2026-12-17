#!/usr/bin/env python3
"""
Build Sendok Perak - Episode 4 (Full HD 1080x1920 @ 30fps)
Matches Episode 3 style with clean, smaller, non-clipping subtitles,
smooth Ken Burns motion on narration stills, normalized voiceover audio,
and top episode badge.
"""

import json
import os
import subprocess
import math

ASSETS_DIR = "/home/antigravity/ep4/assets"
WORK_DIR = "/home/antigravity/ep4/work"
OUT_VIDEO = "/home/antigravity/ep4/sendok_perak_ep4_reels_1080p.mp4"
ASS_PATH = os.path.join(WORK_DIR, "subtitles.ass")

W, H, FPS = 1080, 1920, 30
SCENE_GAP = 0.12  # subtle breathing pause between scenes (seconds)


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


def make_ken_burns_clip(img_path, dur, out_path, mode="zoom_in"):
    """Render a smooth 1080x1920@30fps Ken Burns clip from a still image."""
    frames = max(1, int(round(dur * FPS)))
    # Pre-scale to 2x resolution for subpixel-smooth zoompan
    sw, sh = W * 2, H * 2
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
    else:  # pan_left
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
    """Join 2 or 3 video clips with smooth crossfades."""
    if len(clip_paths) == 1:
        run(["cp", clip_paths[0], out_path])
        return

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


def make_host_clip(src_mp4, target_dur, out_path):
    """Scale host clip to 1080x1920@30fps and match target duration cleanly."""
    src_dur = get_duration(src_mp4)
    # If target_dur > src_dur, gently time-stretch; if shorter, trim cleanly.
    if target_dur > src_dur + 0.05:
        pts_factor = target_dur / src_dur
        vf = (
            f"setpts={pts_factor:.6f}*PTS,"
            f"scale={W}:{H}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H},unsharp=5:5:0.45:5:5:0.0,fps={FPS},format=yuv420p"
        )
    else:
        vf = (
            f"scale={W}:{H}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H},unsharp=5:5:0.45:5:5:0.0,fps={FPS},format=yuv420p"
        )

    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", src_mp4,
        "-vf", vf,
        "-t", f"{target_dur:.4f}",
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-an", out_path,
    ])


def normalize_audio(src_mp3, out_wav, pad_end=0.0):
    """Normalize voiceover to -16 LUFS, 48kHz mono, with optional trailing silence."""
    af = "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"
    if pad_end > 0:
        af += f",apad=pad_dur={pad_end:.4f}"
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", src_mp3,
        "-af", af,
        "-ac", "1", "-ar", "48000",
        out_wav,
    ])


def main():
    os.makedirs(WORK_DIR, exist_ok=True)

    # Probe exact durations of all 6 voiceovers
    vo_files = ["v01.mp3", "v02.mp3", "v03.mp3", "v04.mp3", "v05_06.mp3", "v07.mp3"]
    vo_durs = {f: get_duration(os.path.join(ASSETS_DIR, f)) for f in vo_files}
    print("Voiceover durations:", vo_durs)

    # 1. Normalize all 6 voiceovers (add SCENE_GAP after scenes 1..5)
    norm_wavs = []
    scene_durs = []
    for idx, vf in enumerate(vo_files):
        pad = SCENE_GAP if idx < len(vo_files) - 1 else 0.25
        out_wav = os.path.join(WORK_DIR, f"a_{idx+1:02d}.wav")
        normalize_audio(os.path.join(ASSETS_DIR, vf), out_wav, pad_end=pad)
        d = get_duration(out_wav)
        norm_wavs.append(out_wav)
        scene_durs.append(d)
        print(f"Scene {idx+1} audio duration: {d:.3f}s")

    # Concatenate normalized audio
    audio_list = os.path.join(WORK_DIR, "audio_list.txt")
    with open(audio_list, "w") as f:
        for w in norm_wavs:
            f.write(f"file '{w}'\n")
    full_audio = os.path.join(WORK_DIR, "full_audio.wav")
    run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", audio_list,
        "-c:a", "pcm_s16le", full_audio,
    ])

    # 2. Build each scene video matching exact audio duration
    scene_videos = []
    xf = 0.25

    # Scene 1: Host Hook (01.mp4)
    s1 = os.path.join(WORK_DIR, "s01.mp4")
    make_host_clip(os.path.join(ASSETS_DIR, "01.mp4"), scene_durs[0], s1)
    scene_videos.append(s1)

    # Scene 2: Narration (02a -> 02b -> 02c)
    # 3 stills with 2 crossfades of 0.25s => sum(sub) - 2*0.25 = scene_durs[1]
    d2_total = scene_durs[1] + 2 * xf
    d2a, d2b = 4.10, 3.80
    d2c = d2_total - d2a - d2b
    c2a = os.path.join(WORK_DIR, "c2a.mp4")
    c2b = os.path.join(WORK_DIR, "c2b.mp4")
    c2c = os.path.join(WORK_DIR, "c2c.mp4")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "02a_hp_malam.jpg"), d2a, c2a, "zoom_in")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "02b_kota_malam.jpg"), d2b, c2b, "zoom_out")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "02c_jendela_bintang.jpg"), d2c, c2c, "zoom_in")
    s2 = os.path.join(WORK_DIR, "s02.mp4")
    concat_with_xfade([c2a, c2b, c2c], [d2a, d2b, d2c], s2, xf)
    scene_videos.append(s2)

    # Scene 3: Host Studio (03.mp4)
    s3 = os.path.join(WORK_DIR, "s03.mp4")
    make_host_clip(os.path.join(ASSETS_DIR, "03.mp4"), scene_durs[2], s3)
    scene_videos.append(s3)

    # Scene 4: Narration (04a -> 04b)
    # Sentence break in v04.mp3 is at ~5.2s
    d4_total = scene_durs[3] + xf
    d4a = 5.35
    d4b = d4_total - d4a
    c4a = os.path.join(WORK_DIR, "c4a.mp4")
    c4b = os.path.join(WORK_DIR, "c4b.mp4")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "04a_fajar_peternakan.jpg"), d4a, c4a, "zoom_in")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "04b_boots_ember_susu.jpg"), d4b, c4b, "pan_right")
    s4 = os.path.join(WORK_DIR, "s04.mp4")
    concat_with_xfade([c4a, c4b], [d4a, d4b], s4, xf)
    scene_videos.append(s4)

    # Scene 5_6: Narration (05a -> 05b -> 06)
    # Sentence break in v05_06.mp3 is at ~5.2s
    d5_total = scene_durs[4] + 2 * xf
    d5a, d5b = 2.85, 2.85
    d5c = d5_total - d5a - d5b
    c5a = os.path.join(WORK_DIR, "c5a.mp4")
    c5b = os.path.join(WORK_DIR, "c5b.mp4")
    c5c = os.path.join(WORK_DIR, "c5c.mp4")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "05a_tomat_embun_pagi.jpg"), d5a, c5a, "zoom_in")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "05b_sapi_padang_rumput.jpg"), d5b, c5b, "pan_left")
    make_ken_burns_clip(os.path.join(ASSETS_DIR, "06_raka_yakin.jpg"), d5c, c5c, "zoom_in")
    s5 = os.path.join(WORK_DIR, "s05_06.mp4")
    concat_with_xfade([c5a, c5b, c5c], [d5a, d5b, d5c], s5, xf)
    scene_videos.append(s5)

    # Scene 7: Host Closing (07.mp4)
    s7 = os.path.join(WORK_DIR, "s07.mp4")
    make_host_clip(os.path.join(ASSETS_DIR, "07.mp4"), scene_durs[5], s7)
    scene_videos.append(s7)

    # Concatenate all 6 scenes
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

    # 3. Build clean, well-timed, short-line subtitles aligned to silence pauses
    # Compute cumulative scene start offsets
    offsets = []
    acc = 0.0
    for d in scene_durs:
        offsets.append(acc)
        acc += d

    # Manually chunked cleanly (max ~26 chars per line, max 2 lines) with exact silence-informed timings
    def add_scene_cues(base_t, chunks):
        out = []
        for s, e, txt in chunks:
            out.append((base_t + s, base_t + e, txt))
        return out

    cues = []
    # Scene 1 (v01.mp3 = 7.97s; silence at 3.19-3.73, end 7.70)
    cues += add_scene_cues(offsets[0], [
        (0.05, 3.25, "Baru aja Raka mulai nyaman\\Ndi SMK Pertanian,"),
        (3.65, 5.70, "eh tiba-tiba datang\\Nkejutan besar"),
        (5.70, 7.75, "dari keluarganya\\Ndi kota!"),
    ])

    # Scene 2 (v02.mp3 = 11.11s; silences: 0-0.19, 1.55-2.04, 3.62-4.58, 6.34-6.73)
    cues += add_scene_cues(offsets[1], [
        (0.15, 1.70, "Di Sendok Perak\\Nepisode empat,"),
        (1.95, 3.85, "handphone Raka berdering\\Ntengah malam."),
        (4.45, 6.45, "Ayahnya yang tegas\\Nmenanyakan satu hal:"),
        (6.65, 8.95, "kapan dia mau serius\\Nbelajar lagi"),
        (8.95, 11.00, "dan kembali ke jalur\\Nsekolah favorit di kota?"),
    ])

    # Scene 3 (v03.mp3 = 5.75s; silence at 1.52-2.06, end 5.44)
    cues += add_scene_cues(offsets[2], [
        (0.05, 1.70, "Di situlah Raka sadar..."),
        (2.00, 3.75, "tekanan dari kota"),
        (3.75, 5.50, "ternyata belum\\Nbenar-benar pergi!"),
    ])

    # Scene 4 (v04.mp3 = 11.52s; silences: 0-0.22, 1.60-1.99, 4.63-5.62, 8.15-8.55)
    cues += add_scene_cues(offsets[3], [
        (0.18, 1.75, "Semalaman dia\\Nnggak bisa tidur,"),
        (1.95, 4.85, "terus kepikiran apakah pilihannya\\Nkabur ke sekolah ini salah."),
        (5.50, 8.30, "Tapi begitu matahari terbit\\Ndan lonceng kandang berbunyi,"),
        (8.45, 11.35, "teman-temannya sudah memanggil\\Ndengan penuh semangat."),
    ])

    # Scene 5_6 (v05_06.mp3 = 11.52s; silences: 0-0.19, 3.03-3.44, 4.67-5.64, 6.63-7.00)
    cues += add_scene_cues(offsets[4], [
        (0.15, 3.15, "Melihat kerja keras mereka\\Nmerawat tanaman dan ternak"),
        (3.35, 4.95, "tanpa mengeluh,\\Nhati Raka perlahan tenang."),
        (5.55, 6.75, "Untuk pertama kalinya,"),
        (6.90, 9.00, "dia berani berkata\\Ndalam hati:"),
        (9.00, 11.35, "jalan hidup orang\\Nnggak harus selalu sama."),
    ])

    # Scene 7 (v07.mp3 = 9.04s; silences: 0.89-1.42, 5.44-6.10, end 8.70)
    cues += add_scene_cues(offsets[5], [
        (0.05, 1.15, "Tapi siap-siap..."),
        (1.35, 3.55, "episode lima nanti\\Nada lomba besar"),
        (3.55, 5.65, "antar sekolah pertanian!"),
        (6.00, 8.85, "Komen lanjut kalau mau\\Ncerita episode limanya!"),
    ])

    build_ass_subtitles(cues, ASS_PATH)
    print(f"Wrote {len(cues)} subtitle cues to {ASS_PATH}")

    # 4. Burn top badge + ASS subtitles + mux normalized audio -> Final 1080p MP4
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
    print("DONE! Rendered:", OUT_VIDEO)


if __name__ == "__main__":
    main()
