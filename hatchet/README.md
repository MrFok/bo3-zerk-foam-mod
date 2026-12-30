# ZERK Ripper Hatchet

[Optional Gild skin and animated preview](gild/README.md)

[Zerk Range gameplay](../Ripper-Hatchet-Wrench-BO3.mp4) · [Blender scene](../studio/out/axe/Zerk-Hatchet.blend)

The Ripper uses a primary weapon slot. Press fire to swing. Switch back to the starter to use the regular quick-melee knife. The standalone mod registers the hatchet for Mystery Box selection and preview. Only Zerk Range (`zm_fd_range`) equips it automatically.

## Build on Windows

Install BO3 and Treyarch's Mod Tools in the default Steam library. Use Python 3.10+ with NumPy, SciPy, lz4 and Pillow. Run these commands from the repository root, substituting the path to your local frontend file.

```powershell
python -B hatchet/import_wrench.py "C:\path\to\core_frontend_patch.ff"
python -B build_ripper_wrench.py link
python -B hatchet/check_wrench.py "C:\path\to\core_frontend_patch.ff"
python -B build_ripper_wrench.py pack
```

The importer checks the exact frontend build against the SHA-256 in [import_wrench.py](import_wrench.py). It converts 49 Wrench clips under the ignored `hatchet/motion/` directory. The weapon links 28 of them. The checker compares the linked arm and grip tracks against six source clips and verifies both box hooks, model assets and the five-entry sound bank.

The playable archive is `Ripper-Hatchet-Wrench.zip`. The assets and motion archives are separate build outputs. To install locally, close BO3 and run the following. The launcher requires Zerk Range to be installed.

```powershell
python -B build_ripper_wrench.py install
.\hatchet\Play-Hatchet.ps1
```

The mod uses its own `mods/zk_ripper_w` folder. To rebuild the included meshes and texture atlas after editing the scene, run Blender 4.3 with Pillow available in its Python environment and pass `--background --python hatchet/export.py`. Link again after exporting.

## Playtest coverage

Zerk Range covers the forward grip, swaps, swings and wall impacts. Test a Mystery Box roll, pickup and enemy damage separately on a populated Zombies map.
