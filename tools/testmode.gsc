
// Test builds only (build.py --test): holds one zombie at a time in front of the camera.
function fd_test_spawned()
{
    if ( !IsDefined( level.fd_test_started ) )
    {
        level.fd_test_started = true;
        self thread fd_test_run();
    }
}

function fd_test_run()
{
    self endon( "disconnect" );
    level endon( "end_game" );
    player = self;
    while ( !IS_TRUE( level.passed_introscreen ) )
    {
        wait 0.05;
    }
    player EnableInvulnerability();
    player DisableWeapons();
    level.zombie_ai_limit = 1;
    origin = player.origin;
    angles = ( 0, player GetPlayerAngles()[1], 0 );
    IPrintLnBold( "TEST ready" );
    spot = origin + VectorScale( AnglesToForward( angles ), 90 );

    if ( "FD_TEST_MODE" == "limbs" || "FD_TEST_MODE" == "gore" )
    {
        player SetPlayerAngles( angles );
        player FreezeControls( true );
        player fd_test_limbs( spot, angles[1] + 180 );
        return;
    }

    for ( shown = 0; shown < 2; shown++ )
    {
        zombie = fd_test_next_zombie();
        player SetOrigin( origin );
        player SetPlayerAngles( angles );
        player FreezeControls( true );
        // Once close by, once far down the street where the game uses a simpler mesh.
        fd_test_turntable( zombie, origin + VectorScale( AnglesToForward( angles ), ( shown ? 500 : 90 ) ), angles[1] + 180 );
    }
    if ( "FD_TEST_MODE" == "show" )
    {
        player fd_test_limbs( spot, angles[1] + 180 );
        return;
    }

    // Then a crowd, with a count of the models in use.
    level.zombie_ai_limit = 24;
    while ( true )
    {
        alive = 0;
        models = "";
        foreach ( ai in GetAITeamArray( level.zombie_team ) )
        {
            if ( IsAlive( ai ) && ai.archetype === "zombie" )
            {
                alive++;
                if ( !IsSubStr( models, ai.model ) )
                {
                    models += " " + ai.model;
                }
            }
        }
        IPrintLnBold( "TEST crowd " + alive + models );
        wait 2;
    }
}

function fd_test_next_zombie()
{
    while ( true )
    {
        foreach ( ai in GetAITeamArray( level.zombie_team ) )
        {
            if ( IsAlive( ai ) && ai.archetype === "zombie" && IS_TRUE( ai.zombie_init_done ) )
            {
                return ai;
            }
        }
        wait 0.1;
    }
}

// Tries to tear pieces off one posed zombie per case, then keeps showing the results.
// Case 0 removes our protection first, to prove that the test can see a lost limb.
function fd_test_limbs( spot, yaw )
{
    names = Array( "CONTROL unprotected arm", "right arm", "left arm", "both legs", "head", "leg shot", "grenade", "blast furnace", "annihilate", "stock gun", "relay" );
    IPrintLnBold( "TEST client " + GetDvarString( "fd_client" ) + " player" + IsMature( self ) );
    wait 2;
    results = [];
    // "limbs" tears every piece off; the others keep the cases that drew blood.
    for ( i = ( "FD_TEST_MODE" == "limbs" ? 0 : 4 ); i < names.size; i++ )
    {
        level.zombie_total = 20;
        zombie = fd_test_next_zombie();
        fd_test_pose( zombie, spot, yaw );
        IPrintLnBold( "TEST " + i + " " + names[i] );
        wait 1.5;
        if ( IsAlive( zombie ) )
        {
            before = fd_test_state( zombie );
            self thread fd_test_tear( zombie, i );
            wait 1.5;
            results[i] = i + " " + names[i] + ": " + before + " > " + fd_test_state( zombie );
        }
        else
        {
            results[i] = i + " " + names[i] + ": died too early";
        }
        IPrintLnBold( results[i] );
        wait 1.5;
        if ( IsAlive( zombie ) )
        {
            zombie DoDamage( zombie.health + 100, zombie.origin );
        }
        wait 1;
    }
    level.zombie_ai_limit = 0;
    while ( true )
    {
        foreach ( result in results )
        {
            IPrintLnBold( result );
            wait 1.5;
        }
    }
}

function fd_test_tear( zombie, test )
{
    weapon = GetWeapon( "fd_relay18" );
    switch ( test )
    {
        case 0:
            zombie.gib_data = undefined;
            zombie.no_gib = undefined;
            GibServerUtils::GibRightArm( zombie );
            break;
        case 1:
            GibServerUtils::GibRightArm( zombie );
            break;
        case 2:
            GibServerUtils::GibLeftArm( zombie );
            break;
        case 3:
            GibServerUtils::GibLegs( zombie );
            break;
        case 4:
            GibServerUtils::GibHead( zombie );
            break;
        case 5:
            zombie DoDamage( zombie.health - 1, zombie.origin, self, self, "right_leg_lower", "MOD_RIFLE_BULLET", 0, weapon );
            break;
        case 6:
            self MagicGrenadeType( GetWeapon( "frag_grenade" ), zombie.origin + ( 0, 0, 10 ), ( 0, 0, 0 ), 0.05 );
            break;
        case 7:
            zombie thread [[ level.aat[ "zm_aat_blast_furnace" ].result_func ]]( false, self, "MOD_RIFLE_BULLET", weapon );
            break;
        case 8:
            GibServerUtils::Annihilate( zombie );
            break;
        case 9:
            fd_test_shoot( zombie, GetWeapon( "ar_standard" ) );
            break;
        case 10:
            fd_test_shoot( zombie, weapon );
            break;
    }
}

// Real bullets: DoDamage alone draws no impact effect.
function fd_test_shoot( zombie, weapon )
{
    zombie.health = 5000;
    for ( i = 0; i < 8 && IsAlive( zombie ); i++ )
    {
        MagicBullet( weapon, self GetEye(), zombie GetTagOrigin( "j_spine4" ), self );
        wait 0.15;
    }
}

function fd_test_state( zombie )
{
    if ( !IsDefined( zombie ) )
    {
        return "removed";
    }
    state = zombie.model + " +" + zombie GetAttachSize();
    if ( !IsAlive( zombie ) )
    {
        state += " dead";
    }
    if ( IS_TRUE( zombie.missingLegs ) )
    {
        state += " crawling";
    }
    return state;
}

function fd_test_pose( zombie, spot, yaw )
{
    anchor = Spawn( "script_model", spot );
    anchor SetModel( "tag_origin" );
    anchor.angles = ( 0, yaw, 0 );
    zombie thread fd_test_cleanup( anchor );
    zombie ForceTeleport( spot, anchor.angles );
    zombie LinkTo( anchor );
    return anchor;
}

// Holds one zombie in front of the camera and shows front, side, back, side.
function fd_test_turntable( zombie, spot, yaw )
{
    zombie endon( "death" );
    anchor = fd_test_pose( zombie, spot, yaw );
    for ( i = 0; i < 4; i++ )
    {
        anchor.angles = ( 0, yaw + i * 90, 0 );
        IPrintLnBold( "TEST view " + ( i + 1 ) + " of 4 " + zombie.model );
        wait 4;
    }
    IPrintLnBold( "TEST kill" );
    zombie Unlink();
    zombie DoDamage( zombie.health + 100, zombie.origin );
    wait 3;
}

function fd_test_cleanup( anchor )
{
    self waittill( "death" );
    wait 1;
    anchor Delete();
}
