# KR Game

A walkable 1-bit top-down Korean-learning apartment RPG housed in a Blender 5.2 Cycles ray-traced classic handheld shell, with instant zero-latency neural Korean voice audio.

- **Walkable 5-room apartment**: Walk continuously between `침실` (Bedroom), `거실` (Living Room), `주방` (Kitchen), `세탁실` (Laundry), and `현관` (Entryway) with zero room tabs.
- **Blender 5.2 Concept A Physical Controls**: Orthographic ray-traced warm putty DMG deck (`hw/dmg-deck.png`) with 3D-rocked D-pad tilt states (`up`/`down`/`left`/`right`), physically depressed berry-plum `A` & `B` caps, and recessed silicone `SELECT` & `START` pills — full thumb-slide on iPhone plus Arrow/WASD + `Z`/`X` on desktop.
- **Zero-latency neural Korean voice cache**: All 292 `ko-KR-SunHiNeural` (Minji) & `ko-KR-InJoonNeural` (narrator/objects/dictionary) clips are silence-trimmed and packed into 2 lightweight AAC sprites (`audio/voices-f.m4a`, `audio/voices-m.m4a`), permanently cached via Cache API and decoded into Web Audio RAM (`< 3 ms` playback latency; pitch-preserved `0.78×` Slow mode sliced from RAM).
- **Wagotabi-style contextual Korean**: Tap any Korean word inside dialogue to hear it immediately and inspect its meaning; toggle `EN: On / Peek / Off` or `SELECT` (`A/가` word-by-word glosses) anytime with zero forced phases or adaptive tracking.

## Deploy

Connected to Vercel from GitHub — every push to `main` automatically deploys to production (`https://apartment-302.vercel.app`).
