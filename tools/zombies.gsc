
// Swaps the model of every normal zombie as it spawns. build.py --zombie-model fills in the name.
function fd_zombies_init()
{
    spawner::add_archetype_spawn_function( "zombie", &fd_zombie_swap );
}

function fd_zombie_swap()
{
    if ( !IsDefined( level.fd_stuffed ) )
    {
        level.fd_stuffed = true;
        level._effect = fd_stuff_effects( level._effect );
        anim._effect = fd_stuff_effects( anim._effect );
    }
    self DetachAll();
    self SetModel( "FD_ZOMBIE_MODEL" );
    self.no_eye_glow = true;
    self.no_gib = true;
    // An empty record hides the stock damaged bodies from every limb-loss path.
    self.gib_data = SpawnStruct();
}
