# Apartment 302 (`302호`) — Pure 1-Bit Design Reference Map

Zero AI-generated raster images. Single self-contained HTML file grounded in Classic Mac System 6, the original `Apartment-302.html` craft, and *Stacklands* icon-card spatial interaction.

## Lead References Inspected

| Source | Local Capture | Observed Pattern Used | Applied Where |
| --- | --- | --- | --- |
| Original `Apartment-302.html` | `references/original-apartment-302-desktop.png`, `references/original-apartment-302-mobile.png` | Pure `#000`/`#fff` palette, 4px checkerboard desktop, embedded `ApartmentMenu` WOFF font, striped `.titlebar`, 2px borders, `4px 4px 0 #000` hard shadow, `.classic` bevel buttons, 32×32 two-color dithered `icon()` SVG set | Entire shell, typography, and icon system in `Apartment-302.html` |
| *Stacklands* (Sokpop Collective) | `references/ref-stacklands-1.jpg`, `references/ref-stacklands-2.jpg` | Bordered icon-tile playfield with visible stacked objects (`Bed` + `Shirt`, `Stove` + `Pan`, `Sofa` + `Remote`) and direct drag-one-tile-onto-another combination verbs | `.room-plan`, `.tile`, `.surface-items`, `.item-card`, and pointer drag-to-combine engine |
| Classic Mac Spatial Finder / MacVenture | `references/ref-woh-1bit-1.jpg` + `references/original-apartment-302-desktop.png` | Floating 1-bit child windows with striped titlebars and close boxes for inspecting containers without erasing the room (`옷장`, `냉장고`, `거울`, `텔레비전`) | `.subwin`, `.finder-grid`, `.crt-screen` |

## Archived Exploration

The earlier illustrated Direction A & Direction B mockups and prototypes are preserved untouched in `backup/v1-illustrated-exploration/`, and your original file is preserved at `backup/Apartment-302-original.html`.
