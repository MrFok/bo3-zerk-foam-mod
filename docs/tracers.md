# BO3 foam dart tracers

For a standard hitscan weapon, use [tools/tracers.py](../tools/tracers.py) to add local cosmetic darts. Pass the root weapon IDs for your mod. The default roster belongs to the full Relay integration and assumes its sound bank and stock firing overrides are present.

## Add a weapon

Run this inside the mod's Python build after creating its zone entry and before staging. `data` maps relative paths to bytes. `tools` is the Mod Tools root. The project root must be on Python's import path.

```python
from pathlib import Path
from tools import tracers

mod = Path('mods/example')
script = tracers.CLIENT_SCRIPT
source = (tools/'share/raw'/script).read_text(encoding='utf-8-sig')
data[mod/script] = tracers.add_client_darts(source, weapons=['example_rifle']).encode()
tracers.dart_assets(data, mod)
```

If your build already overrides `_weaponobjects.csc`, pass the existing client source instead. Preserve its callbacks and register the dart watcher once. A custom mod that already watches ammo can adapt the launch logic in [darts.csc](../tools/darts.csc) directly. Keep one owner for each shot.

- The model uses the `fd_relay18` material. Supply the matching atlas and material or export your own mesh and material under unique IDs. [rifle/dart.py](../rifle/dart.py) generates the 4.005 by 0.729 unit hollow dart.
- Stage one `source_data/fd_range.gdt` across all builds. It defines the model and transparent tracer assets. Only link stock overrides in a mod that replaces those shots. Relay passes `tracer_overrides=tracers.RANGE_TRACERS`. The Pharo can still show an intermittent yellow streak.
- Check the linked zone for `xmodel,fd_dart`, `fx,weapon/fd_launch` and the client script. The launch FX also needs the `client_fx` precache in the script. Without it the first shot can fail even after a successful link.

## Flight and timing

The local clip decrease starts flight. Reset the baseline after a weapon swap. A server-only launch lagged the Pharo muzzle flash by about six frames at 60 FPS. For co-op, the full integration uses `tools/register.gsc` to hide the remote copy from its shooter. The standalone helper only handles local visuals.

The [launch effect](../bo3/mods/fd_relay/fx/weapon/fd_launch.efx) follows `tag_flash` for the initial 20 ms on longer shots. The world-space start is estimated from the camera and stance. Check alignment in hip fire and ADS on the actual rig. Shotguns start at one point and diverge along separate traces.

[flight.gsh](../tools/flight.gsh) assumes a 1,600-unit trace stopping at the first hit, followed by a two-second embed on solid hits. It leaves damage and reloads to the weapon. For penetrating or scripted projectiles, reuse the launch timing and follow the weapon's own trajectory. Skip the first-hit stop, suppress duplicate trails and leave damage on the authoritative path.

Run `python -I -B tools/test_tracers.py` for the standalone checks. In the integrated build, also run `python -I -B tools/test_mod.py` and `python -I -B rifle/test_rifle.py`.
