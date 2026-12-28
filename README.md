# Zerk Relay-18 · BO3 Zombies

[Editable Blender scene](Zerk-Relay-18.blend) · [Receiver close-up](Zerk-Receiver.png) · [Firing and reload preview](Relay-18.mp4) · [Compare darts](Dart-comparison.mp3) · [Model and rig](rifle/README.md)

![Zerk Relay-18 studio render](Zerk-Product.png)

**PC Zombies build** — The Relay-18 appeared in hand after the Shadows of Evil intro. Both zones linked with Treyarch's Mod Tools and BO3 loaded the 28-entry sound bank. The studio renders and video are offline previews. Dart visibility, audible effects and both reloads still need live verification.

## Project layout

- `rifle/` contains the original model generator, game meshes, four texture maps, brand artwork and rig metadata.
- `bo3/` contains the mod definition, generated GDT, sound aliases, original WAVs and dart textures.
- `plush/` contains the teddy bear generator, its mesh, textures, previews and tests.
- `tools/` contains the sound and effect generators, Zombies registration, plush zombie scripts, renderer, in-game test runner and tests.
- `build.py` stages files into Treyarch's tools and deploys to `Call of Duty Black Ops III/mods/fd_relay`. The game, Steam tools and reference media are excluded from the source package.

## First playable test

Start solo on Shadows of Evil with only this mod loaded. A callback on the first spawn waits for the game's initial loadout before granting the rifle. It checks the equipped weapon before removing the starting pistol. The mod does not change the last-stand pistol, wall purchases or Mystery Box.

| Check | Expected |
| --- | --- |
| Spawn | Relay-18 in hand with an 18-round magazine. Confirm the stock HUD displays the name. |
| Tap, then hold | Immediate hits, one plastic report per shot, 600 RPM. No sustained firearm loop, ejecting brass, or sticky tips. |
| Shoot across a street | Short blue foam body with an orange nose travels toward the hit point. Verify texture orientation and visibility up close and at range. |
| Reload with ammo left | Magazine releases, reseats at about 1.3 s, firing resumes after 1.8 s. |
| Reload from empty | Same insert plus a second mechanical click, ready at 2.3 s. Interrupt both reloads with a swap before and after the ammo change. |
| Co-op | Check hand contact, world magazine, aim alignment, distant shots, surface thuds and a down/revive cycle. |

The model uses the AP9 reloads via game animation references. Both installed tracks move the magazine 17.84 units and return to its bind position and rotation. The empty reload also cycles the slider. The visible row of darts is static. The preview exaggerates tracer visibility and uses synthetic motion. It does not reproduce engine flight speed or hand animations.

## Build

Use Windows, Python 3.10+ with Pillow and [Treyarch's Mod Tools](https://steamcommunity.com/sharedfiles/filedetails/?id=770558798) in the BO3 Steam library. Finish first-run setup before linking. From the extracted directory run these commands in order.

```powershell
python -I -B build.py
python -I -B build.py --action link
```

The first command checks the tools and assembles inputs in memory. The second stages sources under the tools root, updates the asset database, links core_mod and zm_mod and checks the fastfiles and linked asset list. A cached fastfile is accepted when the linker explicitly reports that zone unchanged. See `build-logs/` for logs. Select **Zerk | Relay-18** in BO3's Mods menu. A second tools folder ending in 455130 is detected. Supply `--game` and `--tools` for other layouts. Use `--action stage` to prepare the sources for APE without running the linker.

The build reads `source_data/smg_standard.gdt` and `share/raw/scripts/zm/gametypes/_clientids.gsc` locally. It creates a new weapon and writes the script override inside `mods/fd_relay`. Separate manifests protect edited sources and game-side outputs on rebuild. Unload the mod to return to stock play.

For a solo developer test the game launch arguments are `+set fs_game fd_relay +set developer 2 +set logfile 2 +set fd_trace 1 +devmap zm_zod`. Let the intro finish or skip it before checking the starting weapon. The optional developer trace watches magazine, reserve, firing and reload state while the rifle is equipped. Some builds omit the `[Relay]` developer prints from the console log. Test a reload with ammunition remaining and another after an uninterrupted 18-shot burst.

## Plush zombies

![Teddy bear](plush/teddy-front.png)

```powershell
python -B plush/moves.py
python -I -B build.py --action link --zombie-model fd_teddy
```

This adds a teddy bear in place of every normal zombie and white stuffing in place of blood. Without `--zombie-model` the build is the rifle only.

- `tools/zombies.gsc` swaps the model at spawn and gives the stock limb-loss system the bear's own parts. Arms come off by darts, legs on death or by a grenade (the bear then crawls), the head on a killing headshot. A bear loses one arm at most, as in the stock game. The file also gives the Relay a head rule: the stock one skips rifles that fire pistol bullets.
- `plush/moves.py` makes the bear's own moves: a waddle for every stock walk, run and sprint, a hug for every standing attack. Run it once before the first plush build: its output in `plush/moves/` is not in the repository. Each move keeps the stock name, length, travel and hit frames, so speed and damage stay the same. It needs NumPy and lz4. Still stock: climbing out of the ground, windows and boards, crawling, flinching, deaths and the stock moves of single maps.
- The asset database refuses a second animation with a stock name. `open_view` in `build.py` therefore links from `fd_relay_view`, a short-lived mirror of the Mod Tools with the bear's files in place of the stock ones, and removes it afterwards. No stock file changes.
- `plush/limbs.py` cuts the finished bear into 13 parts with fluff at each cut. Run it after `plush/teddy.py`.
- `tools/client.csc` replaces the empty stock hook `_zm_ffotd.csc`. It puts the loose plush limbs and the stuffing in the limb-loss table.
- `tools/blood.txt` lists the stock blood effects that the mod ships again under the same name. This also covers bullet hits from stock weapons. `tools/stuffing.py` generates the effects.
- `PLUSH_SOUNDS` in `build.py` replaces the stock gore sounds, the wet headshot splash and the death groan with ripping stitches and pillow puffs, and the other zombie groans with humming. `tools/sound.py` generates them. For another voice, change the `bear_*` files there.
- `plush/teddy.py` builds the bear without Blender. It reads the 78 stock bones from the installed Mod Tools and needs NumPy, SciPy, Numba and Pillow. Pass `--donor` if it cannot find them.

`plush/yarn/` holds a parked yarn ball for the Insanity Elemental. The build does not use it.

Tested solo on Shadows of Evil and on the Workshop map "advanced test map++" (`zm_test`). Still stock: Margwa, Insanity Elemental, Parasite, ritual scenes and the red hurt screen, which stays on purpose. Other maps and co-op are untested.

To start a Workshop map from the command line, link its download into the game once: `mklink /J "<BO3 folder>\usermaps\zm_test\zone" "<Steam library>\steamapps\workshop\content\311210\786657189"`. Then pass `--map zm_test --developer 1` to `tools/game.py`. At its default level, 2, the map's own script errors end the match before it starts.

`--test view`, `limbs`, `gore` or `show` adds staged attacks for filming. `--test demo` plays one scene per limb, a crawler and a grenade. `--test moves` shows the waddle and the hug, and prints what each hug costs the player. `--test extras` times the fluff sounds and measures the special enemies. Never release a test build. `--tones "name name"` replaces stock sounds with beeps of different pitch, so one film shows which of them play. `tools/game.py run` starts BO3 through Steam in a small muted window, takes screenshots, stops at the first script error that involves this mod and restores the player's settings. It needs Pillow and pycaw. `--record FILE.mp4` films the game window with only the game's own sound. The game is capped at 30 frames a second and is too quiet to hear while it films.

```powershell
python -B tools/game.py run --game "<BO3 folder>" --work "<empty folder>" --mod fd_relay --click --every 0.5 --seconds 240 --until "TEST demo done"
```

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

The mix layers a short low transient, noisy plastic snap and mechanical return. Motor sound plays on equip and reload so it doesn't mask successive shots. The four shots, three hits and one flyby per bank use synthesized layers and processed sections of the original Sound take in `sources/zip-6.wav`. The reference recordings are listening material only. The demo fires one shot, then three, then fourteen, reloads and fires five more.

The data layout follows the [stock template](https://github.com/shidouri/T7-GDT-Backup/blob/b3fd244390ec12b0de69e6c83af2abe7627e01a9/stock_no_dlc/source_data/smg_standard.gdt), [tracer editor fields](https://github.com/McReaper/t7_workspace/blob/e5f9385928648e0742c51cff8a94999317a42e9b/deffiles/tracer.awi), [Zombies weapon handling](https://github.com/zeroy99/bo3_modtools/blob/master/scripts/zm/_zm_weapons.gsc) and [Black Ops Trilogy weapon pack](https://github.com/marinesciencedude/Black-Ops-Trilogy-Weapon-Packs). The shipped models are original. [PyCoD](https://github.com/SE2Dev/PyCoD) is included under its [MIT license](.build/PyCoD/LICENSE).

## Development

The supplied assets are pre-generated. The build uses Pillow to stage RGB and RGBA source textures as TIFFs for the image converter. Model tests use NumPy, Pillow and lz4. Sound generation also uses SciPy. The preview renderer uses Numba, Windows fonts and FFmpeg. The limb cutter uses SciPy. The gameplay recorder uses comtypes, pycaw and FFmpeg.

```powershell
python -I -B tools/test_mod.py -v
python -I -B rifle/test_rifle.py -v
python -B plush/test_teddy.py -v
python -B plush/test_limbs.py -v
python -B plush/test_moves.py -v
python -B tools/test_record.py -v
python -I -B tools/check_reload.py
```

To regenerate the sounds, data and preview, run `tools/sound.py`, `tools/foam.py`, then `tools/motion.py`. Model generation is documented under `rifle/`. The older ZIP-6 suction-cup study is outside the active build.
