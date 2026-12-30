# Gild Rail Knife

![Pearl marble, flowing gold and black grips](preview.png)

[Watch the 60 fps studio preview](flow.mp4). The gold moves through 64 frames over 3.2 seconds. This optional skin leaves the base build and melee sounds unchanged.

## Stage the skin

From the repository root with Python, Pillow, NumPy, tifffile and lz4 installed, run

    python -I -B gild/stage_melee.py rail .build/gild-rail

The staging folder contains the two XModels, the GDTs and TIFFs for Mod Tools. Add `--repaint` to regenerate both meshes from the original exports using the same material layout. When combining weapons, include the shared materials once. If the Revolter already supplies fd_gild_shell, keep its matching textures and omit fd_gild_shared.gdt.

For a Gild-only quick-melee build, change the filename fields of the existing `wpn_t7_knife_combat_view` and `wpn_t7_knife_combat_world` entries in the staged knife GDT to the matching paths in [the Gild model definitions](zk_rail_gild.gdt). All weapons using those slots inherit this replacement. Keep the original slots intact for a base loadout.

After linking, check both model names and materials in the asset list. Inspect the hand pose, an idle loop where available, and both blade faces in motion. The preview is an offline render.
