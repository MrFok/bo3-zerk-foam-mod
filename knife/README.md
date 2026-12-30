# ZERK Rail Knife

[Optional Gild skin and animated preview](gild/README.md)

The `zk_rail` Zombies mod replaces the two combat knife models with [Concept C](../studio/knife/ZERK-Knife-C.blend) and supplies five original sounds. Use the melee bind with the starter pistol.

[Range test and slow-motion comparison](../ZERK-Rail-Knife-BO3.mp4) · [Side view](../studio/knife/ZERK-Knife-C-side.png) · [First-person study](../studio/knife/ZERK-Knife-C-hip.png)

BO3 retains its starter weapon, quick-melee animation selection, timing and damage. The mod targets `wpn_t7_knife_combat_view`, `wpn_t7_knife_combat_world` and the shared `knife` sound definition. Other weapons that use these same assets can inherit the replacements.

## Build

Run from the repository root on Windows with Treyarch's Mod Tools installed. The meshes and texture maps are included. To regenerate them after changing the scene or grip, run `python -B knife/export.py` with Blender 4.3's `bpy`, NumPy, Pillow and lz4. PyCoD is bundled in the repository.

```powershell
python -B build_knife.py --action link
# Close BO3 through Steam before installing.
python -B build_knife.py --action install
.\knife\Play-Knife.ps1
```

The launcher requires Zerk Range (`zm_fd_range`) and starts it through Steam. Check repeated air swipes, wall taps and the return to the pistol. Zerk Range has no zombies, so checking enemy contacts requires a populated map.

The [sound preview](../audio/ZERK-Rail-Knife.wav) plays one air swipe followed by three contacts.
