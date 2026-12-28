function zk_spawn()
{
    hatchet = GetWeapon( "zk_ripper_w_hatchet" );
    if ( !IsDefined( hatchet ) || hatchet == level.weaponNone )
    {
        self IPrintLnBold( "Ripper Hatchet unavailable" );
        return;
    }
    if ( !IsDefined( level.zombie_weapons[hatchet] ) )
    {
        zm_weapons::include_zombie_weapon( hatchet.name, true );
        zm_weapons::add_zombie_weapon( hatchet.name, undefined, "", 0, "", "", 0, undefined, false, "" );
    }
    if ( GetDvarString( "mapname" ) == "zm_fd_range" && !IsDefined( self.zk_started ) )
    {
        self.zk_started = true;
        self thread zk_equip_ripper();
    }
}

function zk_equip_ripper()
{
    self endon( "disconnect" );
    self endon( "death" );
    level endon( "end_game" );

    deadline = GetTime() + 15000;
    do
    {
        wait 0.05;
        primaries = self GetWeaponsListPrimaries();
    }
    while ( ( primaries.size == 0 || self GetCurrentWeapon() != primaries[0] ) && GetTime() < deadline );

    hatchet = GetWeapon( "zk_ripper_w_hatchet" );
    if ( primaries.size == 0 || self GetCurrentWeapon() != primaries[0] || !IsDefined( hatchet ) || hatchet == level.weaponNone )
    {
        self IPrintLnBold( "Ripper Hatchet unavailable" );
        return;
    }
    if ( !( self HasWeapon( hatchet ) ) )
    {
        if ( primaries.size >= 2 )
        {
            self IPrintLnBold( "Ripper Hatchet needs a free weapon slot" );
            return;
        }
        self GiveWeapon( hatchet );
    }
    if ( !( self HasWeapon( hatchet ) ) )
    {
        self IPrintLnBold( "Ripper Hatchet grant failed" );
        return;
    }
    if ( !( self HasWeapon( primaries[0] ) ) )
    {
        self IPrintLnBold( "Ripper Hatchet missing starter" );
        return;
    }
    self SwitchToWeaponImmediate( hatchet );
    self IPrintLnBold( "Ripper Hatchet added  |  Fire to swing" );
}
