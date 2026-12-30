#precache( "client_fx", "weapon/fd_launch" );

function fd_connect( client )
{
    level thread fd_watch_clip( client );
}

function fd_watch_clip( client )
{
    level endon( "end_game" );
    restart = "fd_watch_" + client;
    level notify( restart );
    level endon( restart );
    previous = undefined;
    last_ammo = 0;
    for ( ;; )
    {
        wait 0.01;
        player = GetLocalPlayer( client );
        if ( !IsDefined( player ) )
        {
            previous = undefined;
            continue;
        }
        weapon = GetCurrentWeapon( client );
        if ( !IsDefined( weapon ) || !IsDefined( level.fd_dart_weapons[weapon.rootWeapon.name] ) )
        {
            previous = undefined;
            continue;
        }
        ammo = GetWeaponAmmoClip( client, weapon );
        if ( IsDefined( previous ) && weapon == previous && ammo < last_ammo )
        {
            name = weapon.rootWeapon.name;
            switch ( name )
            {
                case "shotgun_pump":
                case "shotgun_semiauto":
                case "smg_longrange":
                    PlaySound( client, "fd_" + name + "_shot_plr", (0,0,0) );
                    break;
            }
            player thread fd_volley( name, GetLocalClientEyePos( client ), GetLocalClientAngles( client ), IsADS( client ), client );
        }
        previous = weapon;
        last_ammo = ammo;
    }
}

function fd_spawn_dart( client, muzzle )
{
    return Spawn( client, muzzle, "script_model" );
}

function fd_hold_dart( seconds )
{
    waitrealtime( seconds );
}

function fd_muzzle( client, name, eye, forward, right, up, ads, depth )
{
    if ( depth > 85 && ViewmodelHasTag( client, "tag_flash" ) )
    {
        PlayViewmodelFX( client, "weapon/fd_launch", "tag_flash" );
        waitrealtime( 0.018 );
    }
    if ( ads )
    {
        return eye + forward * 40 - up * 1.65;
    }
    side = 3.6;
    drop = 2.7;
    if ( IsSubStr( name, "pistol_" ) )
    {
        side = 4.8;
        drop = 3.6;
    }
    else if ( IsSubStr( name, "shotgun_" ) )
    {
        side = 3.15;
        drop = 2.5;
    }
    else if ( IsSubStr( name, "smg_" ) )
    {
        side = 4.25;
        drop = 3.1;
    }
    return eye + forward * 40 + right * side - up * drop;
}
