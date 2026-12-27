# Foam darts for Black Ops III

Start with the **ZIP-6**, a six-shot motorized sidearm. A short plastic snap tells you the blaster fired. A hollow pop tells you the dart stuck. By the time you reload, the wall should show your grouping.

This is a design study and starter asset kit for PC. The blasters are concept art. The dart is a 3D model. The package still needs a weapon model and rig, game asset definitions, effects, scripts, and an in-game build.

![ZIP-6 first-person concept, showing three suction darts on wet steel](zip-6-impact.png)

[Listen to the firing and reload study](audio/zip6_demo.mp3) · [Open the three-blaster lineup](blaster-lineup.png) · [View the actual dart mesh](model/dart-preview.png)

## What to take from existing work

| Reference | How it changes the first build |
| --- | --- |
| [Black Ops Trilogy Weapon Packs](https://github.com/marinesciencedude/Black-Ops-Trilogy-Weapon-Packs/blob/d27578d8af1002b95ca221c481735fd127ea50f6/mods/bo_weapons/scripts/zm/zm_swap_weapons.gsc#L65-L137) | Its script handles starting weapons separately from wall purchases. Use a test starting loadout so every restart gives us the ZIP-6. Check downed and revived states separately. |
| [Vee’s Custom Wonder Weapons](https://steamcommunity.com/sharedfiles/filedetails/?id=2825617792) | The author describes Mystery Box additions and warns about custom maps. Add the first finished blasters to the box after testing each on its own. |
| [Weaponry Overhaul](https://steamcommunity.com/sharedfiles/filedetails/?id=3259923232) | Map-specific wall purchases, box selections and custom splash effects show how far the pack could go. Leave the map’s wall economy alone for the first pass. |
| [Riot’s BlastX reveal](https://www.youtube.com/watch?v=-M07PLBAHtA) and [weapon design notes](https://playvalorant.com/en-us/news/dev/the-craft-and-fantasy-of-valorant-weapon-skins/) | Make suction darts the payoff. Keep the sightline clear and synchronize reload audio with the moment ammo becomes available. [The trailer team’s case study](https://weareroyale.com/case-studies/riot-games-valorant-blastx-skin-reveal-teaser-trailer/) is useful for the toy commercial tone. |

I found no verified BO3 pack with this exact foam-dart behavior. These references establish pieces of the design. Persistent, correctly oriented darts are the key experiment.

## A six-blaster roster

| Proposed blaster | Real mechanism | What players see and hear |
| --- | --- | --- |
| **ZIP-6** · starter | [Stryfe](https://instructions.hasbro.com/en-gb/instruction/nerf-n-strike-elite-stryfe) | A rising flywheel whine, single taps and a short clear magazine. Pack-a-Punch idea — **Return to Sender** fires a second, smaller dart back out of a wall on the first hit. |
| **Triplet** · scattergun | [Sledgefire](https://instructions.hasbro.com/en-gb/instruction/nerf-zombie-strike-sledgefire-blaster) | Three darts land in a tight triangle. Break open the hinge and drop in one yellow three-dart shell. |
| **Duplex** · heavy | [Rhino-Fire](https://instructions.hasbro.com/en-sg/instruction/nerf-n-strike-elite-rhino-fire-blaster) | Alternating barrels pulse in time with two differently pitched pops. The clear drum turns as the player fires. |
| **Click Six** · revolver | [Strongarm](https://instructions.hasbro.com/en-us/instruction/NERF-N-STRIKE-ELITE-STRONGARM-Blaster) | A spring clacks and the cylinder indexes. Flip it out to reload. Hold fire to slam-fire at the expense of accuracy. |
| **Relay** · automatic | [RapidStrike CS-18](https://instructions.hasbro.com/en-us/instruction/nerf-n-strike-elite-rapidstrikecs-18-blaster) | An 18-dart clear magazine drains during bursts. A short motor run-down replaces the tail of a gunshot. |
| **Plus One** · special | [Demolisher 2-in-1](https://instructions.hasbro.com/en-gb/instruction/nerf-n-strike-elite-demolisher-2-in-1-blaster) | A motorized primary and a pump-launched oversized foam rocket. This is where visible travel time and drop would matter most. |

## The first playable test

The proposed target is a standalone Zombies mod on Shadows of Evil. Treat instant damage and cosmetic darts as a starting hypothesis. The single magazine and one muzzle let us isolate the impact effect before tackling the Triplet’s three hits or the Duplex’s sustained fire.

1. **Load one weapon.** Install the base Mod Tools in the same Steam library as BO3. Use Launcher to create a mod, APE to define a new weapon using an available pistol as a temporary stand-in, and Radiant for the custom effects. Give it six rounds. Leave other weapons unchanged. [Treyarch’s guide](https://steamcommunity.com/sharedfiles/filedetails/?id=770558798) covers the tool roles and installation.
2. **Make the shot readable.** Use a faint air puff, a short blue streak, no brass, and a sharp snap on trigger pull. Start the motor on equip or aim. Let the first shot fire immediately. On a zombie, play a soft thud and a tiny burst of foam that clears quickly.
3. **Prove the impact.** On a static wall, test whether a weapon-specific impact effect can place the dart on the actual impact point with its tail along the surface normal. Check straight and grazing shots, then try hip-fire spread. A second trace through the crosshair can disagree with the real shot. If exact placement fails, keep a short impact effect while investigating. Avoid showing false hit locations.
4. **Bound the effect.** Try a four-second lifetime and a maximum of 24 visible darts per client. Recycle the oldest. Skip moving targets and breakables initially. Check rapid fire, reload cancellation, weapon swaps, down/revive, and two players shooting the same wall. Damage should register once per hit and other players should hear one shot.
5. **Expand after the test.** Check a clean run on Town Reimagined, then Andy’s Room. Try other installed mods separately. Only then commit to a custom ZIP-6 rig, building the Triplet, and adding box and Pack-a-Punch entries. The more elaborate upgrade behavior is a separate gameplay experiment.

### Weapon data worth inspecting

These fields occur in a [community pack’s bullet weapon definition](https://github.com/marinesciencedude/Black-Ops-Trilogy-Weapon-Packs/blob/d27578d8af1002b95ca221c481735fd127ea50f6/source_data/night_t4_bar.gdt#L3446-L3449). Look them up in APE. We still need to test whether the impact effect can keep a 3D dart on the surface.

| Purpose | Fields |
| --- | --- |
| Fire and reload | `clipSize`, `fireType`, `fireSoundPlayer`, `fireSound`, `reloadAnim` |
| [Surface effects and sounds](https://github.com/marinesciencedude/Black-Ops-Trilogy-Weapon-Packs/blob/d27578d8af1002b95ca221c481735fd127ea50f6/source_data/night_t4_bar.gdt#L3831-L3832) | `normalImpactsFxTable`, `normalImpactsSoundsTable` |
| [Tracer, muzzle and brass](https://github.com/marinesciencedude/Black-Ops-Trilogy-Weapon-Packs/blob/d27578d8af1002b95ca221c481735fd127ea50f6/source_data/night_t4_bar.gdt#L4150-L4247) | `tracerType`, `viewFlashEffect`, `worldFlashEffect`, `viewShellEjectEffect`, `worldShellEjectEffect` |

## Using the starter assets

- **Dart** — Start with [foam_dart.XMODEL_BIN](model/foam_dart.XMODEL_BIN). The model has 306 vertices, 608 triangles and a single rigid `tag_origin` bone. The origin sits at the center of the suction cup’s contact plane. Local +X points out toward the tail. Length is 2.776 model units. Check scale and orientation in APE. The folder also contains XMODEL_EXPORT and a textured OBJ for editing.
- **Materials** — Assign the matching TGA color maps to `fd_cup_orange` and `fd_foam_blue`. Use a glossier finish on the rubber cup and a rough finish on the foam. [UGX’s model guide](https://wiki.ugx-mods.com/Modding/Black-Ops-3-Modtools/Asset-Conversion/Adding-custom-models) shows the XMODEL_BIN import and material setup.
- **Audio** — Use the individual mono 48 kHz, 16-bit WAVs in `audio/` for spin, shot, stick and reload. The demo combines those events for listening. Sound generated the source take. The mix uses trimmed, pitch-shifted and filtered layers of that recording for the pop, motor and plastic clicks.
- **Verification** — Both XModel files were written and read back using [PyCoD](https://github.com/SE2Dev/PyCoD). Topology, normals, UVs, materials and the contact plane passed offline checks. The mesh preview was rendered from the OBJ. The [illustrations](art-prompts.md) show the intended art direction. The kit has not been imported, linked or playtested in BO3.
