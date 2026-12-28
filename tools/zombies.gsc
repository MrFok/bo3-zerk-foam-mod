
// Swaps the model of every normal zombie as it spawns. build.py --zombie-model fills in the name.
function fd_zombies_init()
{
    spawner::add_archetype_spawn_function( "zombie", &fd_zombie_swap );
    // The Relay is a rifle that fires pistol bullets. The stock rule never pops a head for that mix.
    zombie_utility::add_zombie_gib_weapon_callback( "fd_relay18", &fd_relay_takes_limb, &fd_relay_pops_head );
}

function fd_relay_takes_limb( damage_percent )
{
    return damage_percent >= 10;
}

// Same as the stock rule for other rifles: a head hit that leaves a tenth of the health or less.
function fd_relay_pops_head( location )
{
    return ( location === "head" || location === "helmet" || location === "neck" ) && self.health <= self.maxhealth * 0.1;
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
    self.no_eye_glow = true;
    // The game reads this record before its own, so no path can put a stock damaged body on a plushie.
    parts = SpawnStruct();
    if ( "FD_ZOMBIE_MODEL" == "fd_teddy" )
    {
        self SetModel( "fd_teddy_body" );
        self Attach( "fd_teddy_head", "", true );
        parts.head = "fd_teddy_head";
        parts.torsoDmg1 = "fd_teddy_torso";
        parts.torsoDmg2 = "fd_teddy_torso_rarmoff";
        parts.torsoDmg3 = "fd_teddy_torso_larmoff";
        parts.legDmg1 = "fd_teddy_legs";
        parts.legDmg2 = "fd_teddy_legs_rlegoff";
        parts.legDmg3 = "fd_teddy_legs_llegoff";
        parts.legDmg4 = "tag_origin";
    }
    else
    {
        self SetModel( "FD_ZOMBIE_MODEL" );
        self.no_gib = true;
    }
    self.gib_data = parts;
}
