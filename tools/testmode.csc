
// Test builds only: passes the client's gore state to the on-screen report in testmode.gsc.
function autoexec fd_test_client()
{
    while ( true )
    {
        SetDvar( "fd_client", "mature" + IsMatureContentEnabled() + " blood" + IsShowBloodEnabled() + " gibs" + IsShowGibsEnabled() + " stuffed" + ( IsDefined( level.fd_stuffed ) ? level.fd_stuffed : "none" ) );
        wait 0.25;
    }
}
