# Relay-18

[View mesh](relay18-preview.png) · [Hip](relay18-hip.png) · [Sights](relay18-ads.png) · [World mesh with magazine pulled](relay18-magazine.png)

These are offline renders of the two compressed v6 XModels. The cameras and magazine extraction are synthetic. No stock mesh or animation is included.

## Integration

Use the AP9 animation set from `smg_standard_mp`, including `vm_ap9_reload` and `vm_ap9_reload_empty`. Assign the two model files as the main view and world models. **Clear stock magazine slot 5 on both.** The magazine, feed window, 18 blue darts and orange floorplate are weighted entirely to `tag_clip` within each main model. The sights and stock are integral too. The displayed darts are static throughout firing.

| File | Vertices | Triangles | Clip pivot | Clip pitch | Flash center |
| --- | ---: | ---: | --- | ---: | --- |
| `fd_relay18_view.XMODEL_BIN` | 43,728 | 85,328 | (4.952, 0, -0.476) | -12.581° | (20.55547, 0, 3.88243) |
| `fd_relay18_world.XMODEL_BIN` | 14,980 | 28,112 | (4.303, 0, -0.476) | -12.581° | (17.86151, 0, 3.3835) |

The single `fd_relay18` weapon material uses four 2048² maps. The suffixes `c`, `g`, `n` and `s` denote color, gloss, tangent-space normal and specular reflectance. [finish.py](finish.py) gives the molded shell, textured grip, dart foam and metal hardware different finishes. [zerk.py](zerk.py) draws the curved [wordmark](zerk.svg) from Bézier contours. The [RapidStrike grip](https://i.ebayimg.com/images/g/UQQAAOSwYadj0xZv/s-l1200.jpg) and [side profile](https://3.bp.blogspot.com/-Ing1KqGSSgk/XC4gfRx4e4I/AAAAAAAAY_M/jqjh5WbP0CoZfyxfxEcio9s4JFYEis6nACEwYBhgL/s1600/IMG_1846.JPG) informed the molded contours and material contrast. No reference photograph is used as a texture.

+X points forward and +Z up. [rig.json](rig.json) records the geometry and bindings. The upper and lower shells bind to `tag_weapon`, the slider to `tag_bolt_animate`, and the entire magazine to `tag_clip`. Its animation pivot sits below the well. The AP9 idle and aim tracks place the sight line at Z = 6.302 in the view rig. Run `python -I -B tools/check_reload.py` against installed Mod Tools to check the 69-frame partial and 84-frame empty reloads, including magazine return and bolt motion. Hand contact, interruptions and world view need live confirmation.

The [Blender file](../Zerk-Relay-18.blend) contains the exported view geometry and packed textures. Select the Action armature in Pose Mode to move the clip and bolt. The two cameras show the complete toy and the controls. To regenerate the file and studio renders, use Python 3.11 with bpy 4.3.0, NumPy 1.26 and lz4 and run `python -I -B tools/studio.py`.

## Regenerate

From the workspace root with Python, NumPy, Pillow, lz4 and the shared SE2Dev PyCoD in `.build/PyCoD`, run the following. Numba is needed only for rendering. Building regenerates both variants, textures and rig metadata.

```powershell
python -I -B rifle/build.py
python -I -B rifle/test_rifle.py -v
python -I -B rifle/render.py
```

To refit, supply weapon-only bind skeletons as XMODEL_BIN, XMODEL_EXPORT or JSON. An omitted variant uses the default rig. Keep donors separate from generated files.

```powershell
python -I -B rifle/build.py --view path/to/view.json --world path/to/world.XMODEL_BIN
```

The fitter retains the supplied parent-first hierarchy and bind transforms. It reads no donor geometry into the result. It aligns the magazine seat and muzzle by fitting the horizontal distance, heading, and height difference. Width tracks height by default. A missing slider bone binds the slider to the body. Hand, slider and sight alignment still need inspection.

Example JSON with a custom magazine name follows. Offsets and optional 3×3 matrices are absolute XModel bind values. The optional `seat` overrides the geometric seat if the clip pivot lies elsewhere. Set `mag_pitch` in degrees to override the AP9 geometry angle, keeping the supplied bone matrix unchanged. Other optional settings are `up` and `width_scale`.

```json
{
  "bones": [
    {"name": "tag_weapon", "parent": -1, "offset": [0, 0, 0]},
    {"name": "feed", "parent": 0, "offset": [4.952, 0, -0.476]},
    {"name": "tag_flash", "parent": 0, "offset": [20.55547, 0, 1.804]}
  ],
  "roles": {"mag": "feed"},
  "seat": [4.952, 0, -0.476],
  "mag_pitch": 0
}
```

The tests read back both binaries, check closed components and winding, UVs, normals, materials, clip transforms and rigid weights, simulate pulling and reseating the magazine, and exercise all three input formats. They cannot test APE conversion, linking or stock animation playback.
