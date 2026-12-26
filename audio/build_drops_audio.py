#!/usr/bin/env python3
"""
Build zero-latency neural Korean audio sprite for 방울 (Drops-style 4-Shade DMG Unit App).
Synthesizes all words, verb forms, and connected phrases across 6 Cluster Units
using ko-KR-SunHiNeural via uvx + macOS afconvert.
"""
import asyncio
import hashlib
import json
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_M4A = ROOT / "audio" / "drops-voices.m4a"
OUT_JSON = ROOT / "audio" / "drops-manifest.json"
CACHE_DIR = ROOT / "audio" / ".drops_tts_cache"
UVX = "/Users/lux/.local/bin/uvx"
VOICE = "ko-KR-SunHiNeural"

PHRASES = sorted(set([
    # Unit 1: 옷 (Clothes & Wearing/Folding)
    "옷", "셔츠", "신발", "모자",
    "입다", "벗다", "개다", "빨다", "신다", "쓰다",
    "입어요", "벗어요", "개요", "빨아요", "신어요", "써요",
    "옷을 입어요", "옷을 벗어요", "옷을 개요", "옷을 빨아요",
    "셔츠를 입어요", "신발을 신어요", "모자를 써요", "옷을 안 입어요",

    # Unit 2: 방향 (Go, Come, Up, Down, In, Out)
    "위", "아래", "안", "밖", "집", "여기",
    "가다", "오다", "올라가다", "내려가다", "들어가다", "나오다",
    "가요", "와요", "올라가요", "내려가요", "들어가요", "나와요",
    "위로 올라가요", "아래로 내려가요", "안으로 들어가요", "밖으로 나와요",
    "집에 가요", "여기에 와요",

    # Unit 3: 집 (Home Objects & Open/Close/On/Off Opposites)
    "문", "창문", "불", "냉장고",
    "열다", "닫다", "켜다", "끄다",
    "열어요", "닫아요", "켜요", "꺼요",
    "문을 열어요", "문을 닫아요", "창문을 열어요", "창문을 닫아요",
    "불을 켜요", "불을 꺼요", "냉장고를 열어요", "냉장고를 닫아요",

    # Unit 4: 음식 (Food & Eating/Drinking)
    "밥", "물", "빵", "커피",
    "먹다", "마시다", "만들다", "맛있다",
    "먹어요", "마셔요", "만들어요", "맛있어요",
    "밥을 먹어요", "물을 마셔요", "빵을 먹어요", "커피를 마셔요",
    "빵을 만들어요", "밥이 맛있어요", "커피가 맛있어요",

    # Unit 5: 하루 (Daily Routine Opposite Verbs)
    "자다", "일어나다", "앉다", "서다", "걷다", "뛰다", "보다", "듣다",
    "자요", "일어나요", "앉아요", "서요", "걸어요", "뛰어요", "봐요", "들어요",
    "지금", "일찍", "빨리", "천천히", "의자", "책", "음악",
    "지금 자요", "일찍 일어나요", "의자에 앉아요", "여기에 서요",
    "천천히 걸어요", "빨리 뛰어요", "책을 봐요", "음악을 들어요",

    # Unit 6: 문법 (Grammar Flippers: 안, ~고 싶어요, ~고)
    "안 먹어요", "안 가요", "안 자요", "안 열어요",
    "자고 싶어요", "먹고 싶어요", "가고 싶어요", "마시고 싶어요", "쉬고 싶어요",
    "입고 가요", "열고 들어가요", "씻고 자요", "빨고 널어요", "만들고 먹어요",
    "쉬다", "씻다", "널다",
]))


def safe_key(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:12]


async def synth_one(sem: asyncio.Semaphore, text: str, mp3_path: Path):
    if mp3_path.exists() and mp3_path.stat().st_size > 400:
        return
    async with sem:
        cmd = [
            UVX, "--from", "edge-tts", "edge-tts",
            "--voice", VOICE,
            "--rate=+2%",
            "--text", text,
            "--write-media", str(mp3_path),
        ]
        for attempt in range(3):
            proc = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE
            )
            _, err = await proc.communicate()
            if proc.returncode == 0 and mp3_path.exists() and mp3_path.stat().st_size > 400:
                return
            await asyncio.sleep(0.8 * (attempt + 1))
        raise RuntimeError(f"Failed TTS for {text!r}: {err.decode(errors='ignore')}")


def mp3_to_pcm_samples(mp3_path: Path, tmp_wav: Path, sr: int = 22050) -> list[int]:
    subprocess.run(
        ["afconvert", "-f", "WAVE", "-d", f"LEI16@{sr}", "-c", "1", str(mp3_path), str(tmp_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    with wave.open(str(tmp_wav), "rb") as w:
        raw = w.readframes(w.getnframes())
    samples = list(struct.unpack(f"<{len(raw)//2}h", raw))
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
    peak = max((abs(x) for x in trimmed), default=1)
    if peak > 0:
        gain = min(2.2, 24500.0 / peak)
        trimmed = [max(-32767, min(32767, int(x * gain))) for x in trimmed]
    return trimmed


async def main():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Synthesizing {len(PHRASES)} Korean unit clips with {VOICE}...")
    sem = asyncio.Semaphore(8)
    paths = {p: CACHE_DIR / f"{safe_key(p)}.mp3" for p in PHRASES}
    await asyncio.gather(*(synth_one(sem, p, paths[p]) for p in PHRASES))
    print("Trimming & stitching audio sprite...")

    sr = 22050
    gap = [0] * int(sr * 0.08)
    master = [0] * int(sr * 0.06)
    manifest = {}

    with tempfile.TemporaryDirectory() as td:
        tmp_wav = Path(td) / "clip.wav"
        for p in PHRASES:
            samples = mp3_to_pcm_samples(paths[p], tmp_wav, sr)
            manifest[p] = [round(len(master) / sr, 4), round(len(samples) / sr, 4)]
            master.extend(samples)
            master.extend(gap)
        master_wav = Path(td) / "master.wav"
        with wave.open(str(master_wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes(struct.pack(f"<{len(master)}h", *master))
        subprocess.run(
            ["afconvert", "-f", "m4af", "-d", "aac", "-b", "48000", str(master_wav), str(OUT_M4A)],
            check=True,
        )

    OUT_JSON.write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Done! {len(manifest)} cues -> {OUT_M4A.name} ({OUT_M4A.stat().st_size/1024:.1f} KB, {len(master)/sr:.1f}s)")


if __name__ == "__main__":
    asyncio.run(main())
