#!/usr/bin/env python3
"""
Auto-generate Fish Audio voice clones from scenes.json and upload to Google Drive.

Usage:
  python3 sendok_perak_auto_voice.py --folder-id <DRIVE_FOLDER_ID> [--voice-id <FISH_REF_ID>] [--model s3-pro-free] [--speed 1.0]
  python3 sendok_perak_auto_voice.py --scenes /path/to/scenes.json --out-dir /path/to/out [--folder-id <DRIVE_FOLDER_ID>]
"""

import argparse
import json
import os
import subprocess
import tempfile
import urllib.request

DEFAULT_VOICE_ID = "a6608bde39ae462394702d55a5e8b961"  # Suara Saya (terbaru)
DEFAULT_MODEL = "s3-pro-free"


def tts_fish_audio(text: str, out_mp3: str, voice_id: str, model: str, speed: float):
    api_key = os.environ.get("FISH_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("FISH_API_KEY tidak ditemukan di environment.")

    payload = {
        "text": text,
        "format": "mp3",
        "mp3_bitrate": 128,
        "language": "id",
        "prosody": {"speed": max(0.5, min(2.0, float(speed))), "volume": 0},
    }
    if voice_id:
        payload["reference_id"] = voice_id

    req = urllib.request.Request(
        "https://api.fish.audio/v1/tts",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "model": model,
            "User-Agent": "sendok-perak-auto/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        audio_bytes = resp.read()
    with open(out_mp3, "wb") as f:
        f.write(audio_bytes)
    return len(audio_bytes)


def list_drive_files(folder_id: str):
    out = subprocess.check_output(["gdrive", "readonly", "ls", folder_id, "--json"]).decode()
    data = json.loads(out)
    return data if isinstance(data, list) else data.get("files", data.get("items", []))


def upload_or_update_drive(local_path: str, folder_id: str, existing_by_name: dict):
    name = os.path.basename(local_path)
    if name in existing_by_name:
        fid = existing_by_name[name]
        subprocess.check_call(["gdrive", "mutate", "update", fid, local_path, "--json"], stdout=subprocess.DEVNULL)
        return f"updated ({fid})"
    out = subprocess.check_output(
        ["gdrive", "mutate", "upload", local_path, "--parent", folder_id, "--json"]
    ).decode()
    fid = json.loads(out).get("id", "?")
    return f"uploaded ({fid})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder-id", help="Google Drive folder ID for Episode X")
    ap.add_argument("--scenes", help="Local path to scenes.json (optional if --folder-id is provided)")
    ap.add_argument("--out-dir", help="Local directory to save generated mp3 files")
    ap.add_argument("--voice-id", default=DEFAULT_VOICE_ID, help="Fish Audio reference_id")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="Fish Audio model header")
    ap.add_argument("--speed", type=float, default=1.0, help="Speech speed (0.5 - 2.0)")
    args = ap.parse_args()

    work_dir = args.out_dir or tempfile.mkdtemp(prefix="sp_voice_")
    os.makedirs(work_dir, exist_ok=True)

    existing_by_name = {}
    scenes_path = args.scenes

    if args.folder_id:
        drive_files = list_drive_files(args.folder_id)
        for f in drive_files:
            existing_by_name[f["name"]] = f["id"]
        if not scenes_path:
            if "scenes.json" not in existing_by_name:
                raise RuntimeError("scenes.json tidak ditemukan di folder Drive tersebut.")
            scenes_path = os.path.join(work_dir, "scenes.json")
            subprocess.check_call([
                "gdrive", "readonly", "download", existing_by_name["scenes.json"], "--out", scenes_path
            ])

    if not scenes_path or not os.path.exists(scenes_path):
        raise RuntimeError("Berikan --scenes atau --folder-id yang berisi scenes.json.")

    with open(scenes_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    scenes = data.get("scenes", [])
    print(f"Episode: {data.get('episode', '?')} | Total adegan: {len(scenes)} | Voice: {args.voice_id}")

    for sc in scenes:
        fname = sc["filename"]
        if not fname.endswith(".mp3"):
            fname += ".mp3"
        out_mp3 = os.path.join(work_dir, fname)
        size = tts_fish_audio(sc["text"], out_mp3, args.voice_id, args.model, args.speed)
        status = f"saved {size/1024:.1f} KB"
        if args.folder_id:
            status += " -> Drive " + upload_or_update_drive(out_mp3, args.folder_id, existing_by_name)
        print(f"  [{sc['id']}] {fname}: {status}")

    print("Selesai! Semua voice clone berhasil dibuat.")


if __name__ == "__main__":
    main()
