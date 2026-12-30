# Gild Ripper Hatchet

![Pearl marble, flowing gold and black grips](preview.png)

[Watch the 60 fps studio preview](flow.mp4). The gold moves through 64 frames over 3.2 seconds. This optional skin leaves the base build and melee sounds unchanged.

## Stage the skin

From the repository root with Python, Pillow, NumPy, tifffile and lz4 installed, run

    python -I -B gild/stage_melee.py ripper .build/gild-ripper

The staging folder contains the two XModels, the GDTs and TIFFs for Mod Tools. Add `--repaint` to regenerate both meshes from the original exports using the same material layout. When combining weapons, include the shared materials once. If the Revolter already supplies fd_gild_shell, keep its matching textures and omit fd_gild_shared.gdt.

For a separate upgraded variant, set `gunModel` to `zk_ripper_gild_view` and `worldModel` to `zk_ripper_gild_world`. Leave `viewmodelTag` unset. The Gild view mesh already includes the Wrench forward grip. Skip the builder's raw grip transform for this mesh.

After linking, check both model names and materials in the asset list. Inspect the hand pose, an idle loop where available, and both blade faces in motion. The preview is an offline render.
