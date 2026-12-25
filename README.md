# KR Game

A walkable 1-bit top-down Korean-learning apartment RPG with a **live 60 fps Blender 5.2 -> Three.js 3D control deck**, real iPhone Taptic Engine haptics, and zero-latency neural Korean voice audio.

- **Walkable 5-room apartment**: Walk continuously between `침실` (Bedroom), `거실` (Living Room), `주방` (Kitchen), `세탁실` (Laundry), and `현관` (Entryway) with zero room tabs.
- **Live 3D Blender DMG Control Deck**: Real `.glb` mesh (`hw/dmg-deck.glb`) exported from Blender 5.2 with Cycles-baked Ambient Occlusion and rendered live in Three.js (`hw/three-deck.min.js`) with continuous 360° spring-rocker D-pad tilt, smooth 3D Z-plunge & off-center thumb micro-tilt on `A` & `B`, and recessed silicone `SELECT` / `START` pills (0% idle GPU usage).
- **Button Haptics**: Native iPhone Safari Taptic Engine (`<input type="checkbox" switch>`), Android `navigator.vibrate()`, plus subtle physical silicone-dome micro-switch acoustics (toggleable in `START` menu).
- **Zero-latency neural Korean voice cache**: All 292 `ko-KR-SunHiNeural` (Minji) & `ko-KR-InJoonNeural` (narrator/objects/dictionary) clips silence-trimmed into 2 AAC sprites (`audio/voices-f.m4a`, `audio/voices-m.m4a`), cached via Cache API and decoded into Web Audio RAM (`~1.5 ms` instant playback; pitch-preserved `0.78×` Slow mode sliced from RAM).

## Deploy

Connected to Vercel from GitHub — every push to `main` automatically deploys to production (`https://apartment-302.vercel.app`).
