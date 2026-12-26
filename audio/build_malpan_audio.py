#!/usr/bin/env python3
"""
Build zero-latency pre-baked neural Korean voice sprite for 말판 (MALPAN).
Uses Microsoft Edge neural TTS (ko-KR-SunHiNeural) via uvx + macOS afconvert.
Outputs:
  - audio/malpan-voices.m4a (single mono AAC sprite, ~350-550 KB)
  - audio/malpan-manifest.json ({text: [startSec, durSec]})
"""
import asyncio
import json
import os
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_M4A = ROOT / "audio" / "malpan-voices.m4a"
OUT_JSON = ROOT / "audio" / "malpan-manifest.json"
CACHE_DIR = ROOT / "audio" / ".malpan_tts_cache"
UVX = "/Users/lux/.local/bin/uvx"
VOICE = "ko-KR-SunHiNeural"

# All single-word tiles (dictionary & surface forms) + every spoken sentence across Stages 1-6
PHRASES = sorted(set([
    # --- Nouns & Particles & Modifiers ---
    "고양이", "쥐", "열쇠", "나", "민지", "옷", "비", "불", "창문", "냉장고", "빵",
    "경비", "라디오", "문", "커피", "보석", "강아지",
    "안", "이", "가", "을", "를",

    # --- Verb dictionary forms (spoken when scrubbing Word Tray) ---
    "쫓다", "잡다",
    "보다", "빨다", "널다", "개다", "입다", "벗다",
    "올라가다", "내려오다", "들어가다", "나오다",
    "켜다", "끄다", "열다", "닫다", "먹다",
    "지키다", "자다", "마시다", "오다",

    # --- Stage 1: 고양이와 쥐 (All combinations of {고양이,쥐,나,열쇠} x {쫓아요,잡아요}) ---
    "고양이가 쥐를 쫓아요.",
    "쥐가 고양이를 쫓아요!",
    "내가 열쇠를 잡아요!",
    "고양이가 열쇠를 잡아요.",
    "쥐가 열쇠를 잡아요.",
    "고양이가 나를 쫓아요!",
    "내가 고양이를 쫓아요.",
    "내가 쥐를 잡아요.",
    "내가 쥐를 쫓아요.",
    "고양이가 쥐를 잡아요.",
    "고양이가 열쇠를 쫓아요.",
    "쥐가 나를 쫓아요!",
    "내가 고양이를 잡아요.",
    "쥐가 나를 잡아요.",
    "고양이가 나를 잡아요.",
    "내가 열쇠를 쫓아요.",
    "열쇠가 고양이를 쫓아요.",
    "열쇠가 쥐를 쫓아요.",
    "열쇠가 나를 쫓아요.",
    "열쇠가 고양이를 잡아요.",
    "열쇠가 쥐를 잡아요.",
    "열쇠가 나를 잡아요.",

    # --- Stage 2: 비 오는 빨래 (Weather + Clothes verb cluster) ---
    "비가 와요.",
    "비가 안 와요!",
    "내가 옷을 봐요.",
    "내가 옷을 빨아요.",
    "내가 옷을 널어요.",
    "내가 옷을 개요!",
    "내가 옷을 입어요.",
    "내가 옷을 벗어요.",
    "깨끗해졌어요!",
    "옷이 말랐어요!",
    "아직 젖었어요!",
    "아직 더러워요!",
    "옷을 입고 있어요!",

    # --- Stage 3: 2층과 1층 (Spatial motion cluster: 나 / 민지 x 올라가다/내려오다/들어가다/나오다) ---
    "민지가 올라가요.",
    "민지가 내려와요.",
    "민지가 들어가요.",
    "민지가 나와요.",
    "내가 올라가요.",
    "내가 내려와요.",
    "내가 들어가요.",
    "내가 나와요.",
    "문이 열렸어요!",
    "문이 닫혔어요!",
    "문이 잠겼어요!",
    "보석을 찾았어요!",

    # --- Stage 4: 밤의 간식 (Opposites & Collocations: 불/창문/냉장고/빵 x 켜다/끄다/열다/닫다/먹다) ---
    "내가 불을 켜요.",
    "내가 불을 꺼요.",
    "내가 불을 열어요.",
    "내가 불을 닫아요.",
    "내가 불을 먹어요.",
    "내가 창문을 켜요.",
    "내가 창문을 꺼요.",
    "내가 창문을 열어요.",
    "내가 창문을 닫아요.",
    "내가 창문을 먹어요.",
    "내가 냉장고를 켜요.",
    "내가 냉장고를 꺼요.",
    "내가 냉장고를 열어요.",
    "내가 냉장고를 닫아요.",
    "내가 냉장고를 먹어요.",
    "내가 빵을 켜요.",
    "내가 빵을 꺼요.",
    "내가 빵을 열어요.",
    "내가 빵을 닫아요.",
    "내가 빵을 먹어요!",
    "강아지가 잤어요!",
    "멍멍!",

    # --- Stage 5: 경비의 마음 (~고 싶어요 + Action verbs) ---
    "경비가 지키고 싶어요.",
    "경비가 자고 싶어요.",
    "경비가 마시고 싶어요.",
    "경비가 열고 싶어요.",
    "경비가 끄고 싶어요.",
    "경비가 켜고 싶어요.",
    "내가 라디오를 켜요.",
    "내가 라디오를 꺼요.",
    "내가 라디오를 열어요.",
    "내가 라디오를 자요.",
    "내가 라디오를 마셔요.",
    "내가 라디오를 지켜요.",
    "내가 문을 켜요.",
    "내가 문을 꺼요.",
    "내가 문을 열어요!",
    "내가 문을 자요.",
    "내가 문을 마셔요.",
    "내가 문을 지켜요.",
    "라디오가 시끄러워요!",
    "커피가 없어요!",
    "경비가 잤어요!",

    # --- Stage 6: 302호 마법판 (Sandbox playful sentences) ---
    "고양이가 옷을 입어요!",
    "고양이가 옷을 벗어요.",
    "고양이가 옷을 개요!",
    "고양이가 올라가요!",
    "고양이가 내려와요.",
    "고양이가 자요.",
    "고양이가 자고 싶어요.",
    "민지가 옷을 입어요.",
    "민지가 옷을 벗어요.",
    "민지가 옷을 개요.",
    "민지가 고양이를 쫓아요!",
    "민지가 자요.",
    "민지가 자고 싶어요.",
    "내가 자요.",
    "내가 자고 싶어요.",
    "비가 안 와요.",
    "성공했어요!",
    "천천히 말할게요.",
    "보통 속도로 말할게요.",
]))


def safe_key(text: str) -> str:
    import hashlib
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:12]


async def synth_one(sem: asyncio.Semaphore, text: str, mp3_path: Path):
    if mp3_path.exists() and mp3_path.stat().st_size > 400:
        return
    async with sem:
        cmd = [
            UVX, "--from", "edge-tts", "edge-tts",
            "--voice", VOICE,
            "--rate=+4%",
            "--text", text,
            "--write-media", str(mp3_path),
        ]
        for attempt in range(3):
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
            _, err = await proc.communicate()
            if proc.returncode == 0 and mp3_path.exists() and mp3_path.stat().st_size > 400:
                return
            await asyncio.sleep(0.8 * (attempt + 1))
        raise RuntimeError(f"Failed TTS for {text!r}: {err.decode(errors='ignore')}")


def mp3_to_pcm_samples(mp3_path: Path, tmp_wav: Path, sr: int = 22050) -> list[int]:
    subprocess.run(
        ["afconvert", "-f", "WAVE", "-d", f"LEI16@{sr}", "-c", "1", str(mp3_path), str(tmp_wav)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    with wave.open(str(tmp_wav), "rb") as w:
        raw = w.readframes(w.getnframes())
    samples = list(struct.unpack(f"<{len(raw)//2}h", raw))
    # Trim leading/trailing silence (< 260 amplitude) with small 18ms cushion
    thresh = 260
    pad = int(sr * 0.018)
    s0 = 0
    for i, v in enumerate(samples):
        if abs(v) > thresh:
            s0 = max(0, i - pad)
            break
    s1 = len(samples)
    for i in range(len(samples) - 1, -1, -1):
        if abs(samples[i]) > thresh:
            s1 = min(len(samples), i + pad)
            break
    trimmed = samples[s0:s1] if s1 > s0 else samples[: int(sr * 0.2)]
    # Gentle peak normalize to -2.5 dBFS (~24500)
    peak = max((abs(x) for x in trimmed), default=1)
    if peak > 0:
        gain = min(2.2, 24500.0 / peak)
        trimmed = [max(-32767, min(32767, int(x * gain))) for x in trimmed]
    return trimmed


async def main():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Synthesizing {len(PHRASES)} Korean phrases with {VOICE}...")
    sem = asyncio.Semaphore(8)
    tasks = []
    paths = {}
    for p in PHRASES:
        mp3 = CACHE_DIR / f"{safe_key(p)}.mp3"
        paths[p] = mp3
        tasks.append(synth_one(sem, p, mp3))
    await asyncio.gather(*tasks)
    print("All TTS clips ready. Trimming & stitching sprite...")

    sr = 22050
    gap = [0] * int(sr * 0.08)
    master = [0] * int(sr * 0.06)
    manifest = {}

    with tempfile.TemporaryDirectory() as td:
        tmp_wav = Path(td) / "clip.wav"
        for p in PHRASES:
            samples = mp3_to_pcm_samples(paths[p], tmp_wav, sr)
            start_sec = round(len(master) / sr, 4)
            dur_sec = round(len(samples) / sr, 4)
            manifest[p] = [start_sec, dur_sec]
            master.extend(samples)
            master.extend(gap)

        master_wav = Path(td) / "master.wav"
        with wave.open(str(master_wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(struct.pack(f"<{len(master)}h", *master))

        subprocess.run(
            ["afconvert", "-f", "m4af", "-d", "aac", "-b", "48000", str(master_wav), str(OUT_M4A)],
            check=True,
        )

    OUT_JSON.write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size_kb = OUT_M4A.stat().st_size / 1024
    total_sec = len(master) / sr
    print(f"Done! {len(manifest)} cues -> {OUT_M4A.name} ({size_kb:.1f} KB, {total_sec:.1f}s)")


if __name__ == "__main__":
    asyncio.run(main())
