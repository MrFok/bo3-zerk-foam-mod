# BO3 foam weapons

- During authorized local mod tests, handle launching and stopping BO3 through Steam. Check game state before deploying and keep unrelated Steam processes running.
- On Shadows of Evil, check the starter after the intro. Setting `level.start_weapon` alone left the pistol equipped. Wait for the first primary in the spawn callback and verify the Relay is equipped before removing the starter.
- Zerk is the original foam blaster collection. Relay-18 is the first rifle model. Use the rounded Zerk lettering sparingly. Avoid angular badges and blocky controls.
- Ripper Hatchet is a selectable ZERK weapon. Keep the quick-melee slot free for the separate knife. The compact, one-handed Klaw informs the hatchet shape. Keep the swing airy and the contact a smooth, firm plastic tap cushioned by foam. Minimize crunchy friction, bass thumps and ringing knocks.
- Use `build_ripper_wrench.py` for the standalone Ripper. The supplied `core_frontend_patch.ff` contained 49 first-person Wrench clips. Its companion `mp_common.ff` had no named Wrench clips despite the Mod Tools index. Check actual tracks and linked assets before promising motion.
- The Mystery Box selects from registered weapons on the server and shows previews from a separate client list. Register both. A model override alone cannot load the Wrench into a Zombies map.
- Leave `viewmodelTag` unset for the Ripper Hatchet. Explicit `tag_weapon` hid the model in BO3. Use the forward grip for Wrench clips. The reverse grip belongs to the old combat-knife test.
- Compare the actual exported mesh with real toy blaster photos in close-up and first person. Check curved grips, recessed levers, molded seams and the distinct finishes of shell plastic, rubber, foam and hardware.
- Prioritize the shared dart effects and one working automatic rifle with both tactical and empty reloads before expanding the roster.
- Standard rounds are fast blue foam darts with rounded orange Elite-style tips. Keep suction cups, sticking and their sound cues out of the active mod. The ZIP-6 study is historical.
- Listen to actual BlastX and real blaster recordings when tuning sounds. Keep reference audio out of the game files and use original effects.
- Set `NeverPlayTwice=no` on repeatable BO3 sounds. Treyarch's Sound Mod Docs describe a level or checkpoint lockout, so enabling it can silence subsequent shots and hits.
- Stage source TGAs as TIFFs for Treyarch's image converter. Use `effectMap` for tracer images and `cosinePowerMap` for the weapon material's gloss input. Check the linked asset list and sound bank before calling a build successful.
