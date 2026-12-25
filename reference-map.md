# KR Game — 4-Shade Game Boy DMG Handheld RPG Reference Map

Zero AI-generated raster images. Single-page static app with zero-latency pre-baked neural Korean voice sprites (`audio/voices-f.m4a`, `audio/voices-m.m4a`), a live 60 fps Blender 5.2 -> Three.js 3D Concept A DMG control deck (`hw/dmg-deck.glb`), and a hand-crafted 4-shade Game Boy DMG pixel-art sprite atlas (`art/dmg-atlas.png`, `TS = 24px`).

## Lead References Inspected

| Source | Local Capture | Observed Pattern Used | Applied Where |
| --- | --- | --- | --- |
| *Pokémon Crystal* Player's House 1F & 2F (GB / GBC) | `references/pixelart/ref-pokecrystal-1f-dmg.png`, `references/pixelart/ref-pokecrystal-2f-dmg.png`, `references/pixelart/pokecrystal-players_house.png`, `references/pixelart/pokecrystal-players_room.png` | Authentic 4-shade Game Boy DMG warm olive-paper palette (`#e5ebd7`, `#a8b496`, `#566350`, `#182018`), 2-tile-tall paneled north walls with wood wainscoting & baseboard trim, seamless vertical room divider walls, and sculpted 3/4-perspective furniture (stove w/ star grates & oven, gooseneck sink, 2-door fridge w/ handles & magnets, CRT TV on console, round stools, dining table legs, slatted bed) | `art/build_dmg_atlas.py` -> `art/dmg-atlas.png`, 22×18 apartment tilemap (`MAP_ROWS`), and 4-shade DMG LCD theme (`.lcd-frame`, `.dlg-overlay`, `.rpg-menu`, `.lcd-hud`) |
| *Pokémon Red* Pallet Town House (GB) | `references/pixelart/ref-pokered-1f-dmg.png`, `references/pixelart/pokered-reds_house.png` | Calm upper wall framing, bright patterned tile floors, grounded table centerpiece & fringed doormat silhouettes | Kitchen/laundry tile floors, bedroom wall art, living room rug & entryway doormat |
| *GB Studio* Official Sample Sprites (MIT) | `references/pixelart/gbstudio-sprites-player.png`, `references/pixelart/gbstudio-outside.png` | 4-shade chibi character proportions with rounded hair highlights, soft sloped shoulders, readable eyes, and 4-direction stride cycles | Player sprites across equipped outfits (`p_*`) and Roommate Minji (`minji_*`) in `art/dmg-atlas.png` |
| *Wagotabi* (Steam) | `references/ref-wagotabi-1.jpg`, `references/ref-wagotabi-2.jpg`, `references/ref-wagotabi-3.jpg` | Top-down 2D walkable language-learning loop, bottom RPG dialogue box with tap-any-word pop-up gloss card, and `SELECT · A/가` interlinear word breakdown | `.dlg-overlay`, `.word-pop`, roommate `민지` requests, and `SELECT` toggle |
| Classic Game Boy DMG-01 Hardware (Blender 5.2 Cycles) | `references/hardware/*`, `blender/build_mockups.py` | Molded warm putty shell (`#d2cfcb`), recessed slate-gray lens bezel, tilted cross D-pad, concave berry-plum A/B buttons, slanted silicone SELECT/START pills, and 6 speaker slots | Live 60 fps 3D control deck (`hw/dmg-deck.glb?v=2`, `hw/three-deck.min.js?v=2`) |

## Archived Exploration & Backups

- `backup/Apartment-302-original.html` — original untouched prototype
- `backup/v1-illustrated-exploration/` — archived illustrated Direction A & B exploration
- `backup/Apartment-302-v2-blueprint-dnd.html` — 1-bit blueprint + drag-and-drop prototype
- `backup/Apartment-302-v3-day-loop.html` — game-native UI + Day 1–4 loop prototype
- `backup/Apartment-302-v4-sandbox-ui.html` — pure sandbox + mobile PWA prototype
