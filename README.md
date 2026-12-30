# Zerk Relay-24 · BO3 Zombies

Start with **Zerk Relay-24**, a 24-dart automatic rifle. Pack-a-Punch turns it into **Revolter 99** with a 99-dart drum, a magnified optic and 175 body damage at every range.

| Slider side | Hub side |
| --- | --- |
| ![Zerk Relay-24 left](rifle/relay24/relay24-left.png) | ![Zerk Relay-24 right](rifle/relay24/relay24.png) |
| ![Revolter 99 left](rifle/relay24/revolter99-left.png) | ![Revolter 99 right](rifle/relay24/revolter99.png) |

These are offline renders of the exported models. Revolter’s circular optic follows the [Nerf Modulus Distance Scope](https://www.blasterbarn.com/products/nerf-modulus-distance-scope). The world model has a full tube. The first-person model leaves the inside of the tube open behind the front bezel to preserve peripheral vision when aiming.

With the local BO2 packs, Relay rocks its magazine into place and reaches over the receiver to charge on empty. Revolter uses the HAMR drum exchange and palm strike. Both rifles keep the balanced Dock sounds and skip the charging pull on tactical reloads.

## Balance review

Open [the interactive damage comparison](docs/balance.html) locally to compare body and head damage against four base Zombies rifles. The chart uses [Marvel4’s Raw Weapons data](https://docs.google.com/spreadsheets/d/1k7jVpX782zoAIDGqj61l1Yw5qoPf1QVHpM01mwa-tTI/edit) for the stock rifles. It interpolates between the listed points. The game may round damage or apply other modifiers.

| Setting | Zerk Relay-24 | Revolter 99 |
| --- | ---: | ---: |
| Magazine | 24 | 99 |
| Starting / maximum reserve | 120 / 240 | 396 / 396 |
| Rate | 600 RPM | 600 RPM |
| Body damage through 15 m | 120 | 175 |
| Body damage at 30 m | 95 | 175 |
| Body damage from 45 m onward | 70 | 175 |
| Head multiplier | 3.5× | 4× |
| ADS in and out | 250 ms | 180 ms |
| Sprint out | 300 ms | 210 ms |
| Tactical / empty reload | 1.8 / 2.3 s | 1.8 / 2.3 s |

Relay damage falls linearly from 15 to 45 m. Headshots deal 420 damage up close and 245 at long range before other modifiers. Revolter 99 deals 700 headshot damage at every range, carries four spare drums and reduces camera recoil limits by 40%. The visible darts are static.

## First playable test

After the Shadows of Evil intro, verify the 24-dart starter before using the Pack-a-Punch machine. Check that it returns Revolter 99 with a full drum. Check the sight dot, hand contact during each reload, and magazine seating in both first and third person. Confirm the tactical swap skips the priming sound. The original starting pistol stays equipped if the grant fails.

The mod retains the internal weapon ID `fd_relay18` for existing scripts. The upgrade ID is `fd_relay18_upgraded`. The older [Relay-18 model and rig](rifle/README.md) provide the skeleton for the [current Blender export](rifle/relay24/export.py).

## Build

Use Windows, Python 3.10+ with Pillow and [Treyarch's Mod Tools](https://steamcommunity.com/sharedfiles/filedetails/?id=770558798) in the BO3 Steam library. Finish first-run setup before linking.

For BO2 reloads, install NumPy and place either or both original archives at the paths below. Credit for the motion goes to Treyarch and for the BO3 ports to Skye.

| First-person weapon | Local archive | Ammo transfer, tactical / empty |
| --- | --- | --- |
| Zerk Relay-24 | `.build/bo2galil/Skye_BO2_Galil.zip` | 1.32 / 1.35 s |
| Revolter 99 | `.build/hamr/Skye_BO2_HAMR.zip` | 1.30 / 1.30 s |

The build verifies each archive and reads the tactical and empty reloads. For Revolter it also reads the HAMR idle, hip fire and aimed fire motions to keep the support arm clear of the drum. The archives and converted animations stay out of Git. A missing pack selects the installed AP9 motions for that weapon and prints the selection. An unrecognized archive stops the build. Run `python -I -B tools/check_reload.py` to check both weapons against the local motions.

From the extracted directory run these commands in order.

```powershell
python -I -B build.py
python -I -B build.py --action link
```

The first command checks the tools and assembles inputs in memory. The second stages sources under the tools root, updates the asset database, links core_mod and zm_mod and checks the fastfiles and linked asset list. A cached fastfile is accepted when the linker explicitly reports that zone unchanged. See `build-logs/` for logs. Select **Zerk Relay-24** in BO3's Mods menu. A second tools folder ending in 455130 is detected. Supply `--game` and `--tools` for other layouts. Use `--action stage` to prepare the sources for APE without running the linker.

The build reads `source_data/smg_standard.gdt` and `share/raw/scripts/zm/gametypes/_clientids.gsc` locally. It creates both weapons and writes the script override inside `mods/fd_relay`. Separate manifests protect edited sources and game-side outputs on rebuild. Unload the mod to return to stock play.

For a solo developer test the game launch arguments are `+set fs_game fd_relay +set developer 2 +set logfile 2 +set fd_trace 1 +devmap zm_zod`. Let the intro finish or skip it before checking the starting weapon. The optional developer trace watches magazine, reserve, firing and reload state while the rifle is equipped. Some builds omit the `[Relay]` developer prints from the console log. Test a reload with ammunition remaining and another after an uninterrupted 24-shot burst.

## Shared dart system

These are visual tracers on normal bullet hits. No per-shot polling, second aim trace, scripted damage or sticky objects. The GDT sets a tracer on every shot, replaces first-person and distant fire, clears firearm loops, brass and muzzle flash, and routes whizzes and impacts to dedicated aliases. The two surface and entity sound tables cover 40 surface fields and 32 body fields per weight. A short thud replaces the suction-cup sound.

| Bank | Default class | Speed in engine units/s | Length × width |
| --- | --- | ---: | ---: |
| Light | SMGs and pistols | 6,800 | 9 × 1.42 |
| Elite | Rifles and machine guns | 8,000 | 12 × 2 |
| Mega | Spread weapons | 5,600 | 15 × 2.8 |

Only the Relay is wired into the starting loadout. The converter handles editable bullet weapon definitions. It cannot change a weapon whose only available form is a compiled fastfile. For a weapon pack you maintain, run this on its source GDT.

```powershell
python -I -B tools/foam.py --convert path/to/weapons.gdt --out converted/weapons.gdt
```

Optional `--profile light`, `elite` or `mega` selects one bank. Inspect the printed list. Use the output in place of its original GDT in a separate build tree and include the shared tracer, material, impact and alias assets. Keep only one definition of each asset in the database. The converter preserves weapon IDs, damage, rate, magazine and reload settings. It skips projectile weapons, melee, non-weapons and unresolvable external parents. It rejects mixed families where an excluded child would inherit changes. Attachments with their own effects and custom scripted shots need separate work.

## Audio references and verification

I listened to Riot's [BlastX Phantom level 2](https://valorant.dyn.riotcdn.net/x/videos/release-13.11/559dc2ec-425f-4b0f-fa23-c98619724994_default_universal.mp4) and [level 3](https://valorant.dyn.riotcdn.net/x/videos/release-13.11/f492e257-48bc-ef29-5765-7382871d3375_default_universal.mp4) previews, [Garuda1982's toy shot](https://freesound.org/people/Garuda1982/sounds/535754/), [chemicalcrux's Stryfe motor](https://freesound.org/people/chemicalcrux/sounds/531037/) and [ImAFoley's Tri-Strike](https://freesound.org/people/ImAFoley/sounds/516753/). The [RapidStrike CS-18](https://instructions.hasbro.com/en-us/instruction/nerf-n-strike-elite-rapidstrikecs-18-blaster) informed the automatic rifle and visible magazine.

The shot, hit and flyby sounds use synthesized layers and processed sections of the original Sound take in `sources/zip-6.wav`. The alias generator matches each first-person shot by K-weighted energy at 600 RPM. The current samples use levels 86–88. Both player reloads use the balanced Dock take in `sources/relay-dock-balanced.wav`, at 93 for tactical and 95 for empty. These levels were calibrated against the KN-44, ICR-1 and Man-O-War on the Zombies range. Third-person shots and reloads stay at 73 and 67. Donor sound events are excluded. The motor plays on equip. Reference recordings and outdoor preview ambience stay out of the game bank.

The data layout follows the [stock template](https://github.com/shidouri/T7-GDT-Backup/blob/b3fd244390ec12b0de69e6c83af2abe7627e01a9/stock_no_dlc/source_data/smg_standard.gdt), [tracer editor fields](https://github.com/McReaper/t7_workspace/blob/e5f9385928648e0742c51cff8a94999317a42e9b/deffiles/tracer.awi), [Zombies weapon handling](https://github.com/zeroy99/bo3_modtools/blob/master/scripts/zm/_zm_weapons.gsc) and [Black Ops Trilogy weapon pack](https://github.com/marinesciencedude/Black-Ops-Trilogy-Weapon-Packs). The shipped models are original. [PyCoD](https://github.com/SE2Dev/PyCoD) is included under its [MIT license](.build/PyCoD/LICENSE).

## Development

The supplied assets are pre-generated. The build uses Pillow to stage RGB and RGBA source textures as TIFFs for the image converter. Model tests use NumPy, Pillow and lz4. Sound generation also uses SciPy. The preview renderer uses Numba, Windows fonts and FFmpeg.

```powershell
python -I -B tools/test_mod.py -v
python -I -B rifle/test_rifle.py -v
python -I -B tools/check_reload.py
```

To regenerate the sound bank and data, run `tools/sound.py` and `tools/foam.py`. For model work, run `rifle/relay24/export.py` in a Python environment with bpy 4.3, Pillow and lz4. It opens [Relay.blend](rifle/relay24/Relay.blend), builds the upgrade and exports both sets of meshes. The older ZIP-6 suction-cup study is outside the active build.
