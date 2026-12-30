"""Check the standalone Zombies build against the supplied frontend Wrench motion."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_ripper_wrench as mod
from hatchet.import_wrench import decode, unpack, OUT


def check(source):
    tools = mod.build.DEFAULT
    if not (tools / 'bin/linker_modtools.exe').exists():
        tools = tools.with_name(tools.name + ' 455130')
    folder = tools / mod.MOD
    mod.verify(folder)
    data = mod.plan(tools)
    for key, value in data.items():
        assert (tools / key).read_bytes() == value, key
    server = data[mod.MOD / mod.build.SCRIPT].decode()
    client = data[mod.MOD / mod.CLIENT].decode()
    assert 'include_zombie_weapon( hatchet.name, true )' in server
    assert server.index('add_zombie_weapon(') < server.index('== "zm_fd_range"') < server.index('self thread zk_equip_ripper')
    assert 'TakeWeapon(' not in server and 'set_player_melee_weapon(' not in server
    assert 'include_weapon( "zk_ripper_w_hatchet", true, 0, 0 )' in client
    original = unpack(source)
    linked = unpack(folder / 'zone/zm_mod.ff')
    info = json.loads((OUT / 'clips.json').read_text())
    for suffix in sorted(mod.CLIPS):
        start = linked.index(b'zk_wrench_' + suffix.encode() + b'\0') - 248
        assert [int.from_bytes(linked[start+32:start+34], 'little'), linked[start+36], linked[start+68]] == info[suffix]
    for suffix in ('idle', 'melee_miss', 'pullout', 'first_raise', 'putaway', 'sprint_loop'):
        before, pos, rot, *_ = decode(original, 'vm_wrench_' + suffix, {})
        after, new_pos, new_rot, *_ = decode(linked, 'zk_wrench_' + suffix, {})
        for bone in ('tag_weapon_right', 'j_wrist_ri', 'j_elbow_ri', 'j_shoulder_ri'):
            a, b = before.index(bone), after.index(bone)
            np.testing.assert_allclose(pos[a], new_pos[b], atol=.01)
            alignment = abs(np.sum(rot[a]*new_rot[b], axis=1))
            np.testing.assert_allclose(alignment, 1, atol=.00001)
    print('Box hooks, 28 clip timings and six frame-by-frame right-arm comparisons passed.')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
