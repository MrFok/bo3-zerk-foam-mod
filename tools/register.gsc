function fd_first_spawn()
{
    if ( IsDefined( self.fd_spawn_checked ) )
    {
        return;
    }
    self.fd_spawn_checked = true;
    self thread fd_equip_starter();
}

function fd_equip_starter()
{
    self endon( "disconnect" );
    self endon( "death" );
    level endon( "end_game" );

    // The gametype clears inventory during the spawned_player notification.
    deadline = GetTime() + 15000;
    do
    {
        wait 0.05;
        primaries = self GetWeaponsListPrimaries();
    }
    while ( primaries.size == 0 && GetTime() < deadline );

    if ( primaries.size == 0 )
    {
        self fd_report( "no starting weapon" );
        return;
    }

    starter = primaries[0];
    weapon = GetWeapon( "fd_relay18" );
    if ( !IsDefined( weapon ) || weapon == level.weaponNone || weapon.name != "fd_relay18" )
    {
        self fd_report( "missing Relay weapon definition" );
        return;
    }
    upgrade = GetWeapon( "fd_relay18_upgraded" );
    if ( !IsDefined( upgrade ) || upgrade == level.weaponNone || upgrade.name != "fd_relay18_upgraded" )
    {
        self fd_report( "missing Revolter weapon definition" );
        return;
    }
    if ( !IsDefined( level.zombie_weapons[weapon] ) )
    {
        level.zombie_include_weapons[weapon] = false;
        zm_weapons::add_zombie_weapon( "fd_relay18", "fd_relay18_upgraded", "", 0, "", "", 0, undefined, false, "" );
    }
    if ( !zm_weapons::can_upgrade_weapon( weapon ) || zm_weapons::get_upgrade_weapon( weapon, false ) != upgrade )
    {
        self fd_report( "Relay upgrade registration failed" );
        return;
    }
    if ( !( self HasWeapon( weapon ) ) )
    {
        self GiveWeapon( weapon );
        if ( !( self HasWeapon( weapon ) ) )
        {
            self fd_report( "Relay grant failed" );
            return;
        }
        self GiveStartAmmo( weapon );
    }
    self SwitchToWeaponImmediate( weapon );
    deadline = GetTime() + 3000;
    while ( self GetCurrentWeapon() != weapon && GetTime() < deadline )
    {
        wait 0.05;
    }
    if ( self GetCurrentWeapon() != weapon )
    {
        self fd_report( "Relay equip failed" );
        return;
    }
    if ( starter != weapon && ( starter == level.start_weapon || IsSubStr( starter.name, "pistol_" ) ) )
    {
        self TakeWeapon( starter );
    }
    self fd_report( "Relay equipped" );
    if ( GetDvarInt( "fd_trace", 0 ) == 1 )
    {
        self thread fd_trace_rifle( weapon );
    }
}

function fd_report( message )
{
    /#
    PrintLn( "[Relay] " + message );
    #/
    if ( GetDvarInt( "fd_trace", 0 ) == 1 )
    {
        self IPrintLnBold( message );
    }
}

function fd_trace_rifle( weapon )
{
    self endon( "disconnect" );
    self endon( "death" );
    level endon( "end_game" );
    previous = "";
    while ( self HasWeapon( weapon ) )
    {
        if ( self GetCurrentWeapon() == weapon )
        {
            clip = self GetWeaponAmmoClip( weapon );
            stock = self GetWeaponAmmoStock( weapon );
            reloading = self IsReloading();
            firing = self IsFiring();
            state = "clip=" + clip + " stock=" + stock + " reloading=" + reloading + " firing=" + firing;
            if ( previous != state )
            {
                /#
                PrintLn( "[Relay] " + GetTime() + " " + state );
                #/
                previous = state;
            }
        }
        wait 0.05;
    }
}
