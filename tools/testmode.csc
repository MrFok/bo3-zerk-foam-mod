
// Test builds only: passes the client's gore state to the on-screen report in testmode.gsc.
function autoexec fd_test_client()
{
    while ( true )
    {
        SetDvar( "fd_client", "mature" + IsMatureContentEnabled() + " blood" + IsShowBloodEnabled() + " gibs" + IsShowGibsEnabled() + " stuffed" + ( IsDefined( level.fd_stuffed ) ? level.fd_stuffed : "none" ) );
        if ( GetDvarString( "fd_sounds" ) == "play" )
        {
            SetDvar( "fd_sounds", fd_test_played() );
        }
        wait 0.25;
    }
}

// How long each sound really plays, in milliseconds.
function fd_test_played()
{
    report = "";
    foreach ( name in Array( "zmb_zombie_head_gib", "fd_fluff_head", "zmb_death_gibs", "fd_fluff_limb" ) )
    {
        id = PlaySound( 0, name, GetLocalPlayers()[0].origin );
        start = GetRealTime();
        wait 0.016;
        while ( SoundPlaying( id ) && GetRealTime() - start < 3000 )
        {
            wait 0.016;
        }
        report += name + "=" + ( GetRealTime() - start ) + " ";
    }
    return report;
}
