function zk_preview( localClientNum )
{
    level flag::wait_till( "weapon_table_loaded" );
    if ( !IsDefined( level.zk_ripper_preview ) )
    {
        level.zk_ripper_preview = true;
        zm_weapons::include_weapon( "zk_ripper_w_hatchet", true, 0, 0 );
    }
}
