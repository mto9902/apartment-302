# KR Game — Pure 1-Bit Handheld RPG Reference Map

Zero AI-generated raster images. Single-page static app with pre-baked neural Korean voice clips (`audio/*.mp3`), grounded in *Wagotabi*'s walkable language-learning RPG loop, classic Game Boy / Playdate 1-bit handheld ergonomics, and the original `Apartment-302.html` craft.

## Lead References Inspected

| Source | Local Capture | Observed Pattern Used | Applied Where |
| --- | --- | --- | --- |
| *Wagotabi* (Steam) | `references/ref-wagotabi-1.jpg`, `references/ref-wagotabi-2.jpg`, `references/ref-wagotabi-3.jpg` | Top-down 2D walkable tilemap where exploring rooms and talking to characters teaches everyday words in context, paired with bottom RPG dialogue boxes and tap-any-word dictionary pop-up gloss cards | Continuous 22×16 5-room tilemap (`#gameCanvas`), `.dlg-overlay`, `.word-pop`, roommate `민지` requests, and `SELECT · A/가` interlinear breakdown |
| Original `Apartment-302.html` | `references/original-apartment-302-desktop.png`, `references/original-apartment-302-mobile.png` | Pure `#000`/`#fff` 1-bit monochrome palette, 4px Classic Mac checkerboard backdrop, embedded `ApartmentMenu` WOFF font, crisp 2px borders, hard offset drop shadows, zero gradients | `.handheld`, `.top-strip`, `.rpg-menu`, `.dlg-overlay`, and modal windows |
| 1-Bit Handheld / Game Boy & Playdate Hardware | `references/ref-woh-1bit-1.jpg`, `references/ref-woh-1bit-2.jpg` | High-contrast 1-bit dithered textures, framed LCD bezel, angled tactile thumb Cross D-Pad (with press-and-slide), `A` / `B` action buttons, and `SELECT` / `START` console pills | `.bezel`, `.lcd-frame`, `.deck`, `.dpad`, `.ab-cluster`, `.sys-row` |

## Archived Exploration & Backups

- `backup/Apartment-302-original.html` — original untouched prototype
- `backup/v1-illustrated-exploration/` — archived illustrated Direction A & B exploration
- `backup/Apartment-302-v2-blueprint-dnd.html` — 1-bit blueprint + drag-and-drop prototype
- `backup/Apartment-302-v3-day-loop.html` — game-native UI + Day 1–4 loop prototype
- `backup/Apartment-302-v4-sandbox-ui.html` — pure sandbox + mobile PWA prototype
