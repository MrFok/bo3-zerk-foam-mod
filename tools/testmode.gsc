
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

    if ( "FD_TEST_MODE" == "demo" )
    {
        player fd_test_demo( origin, angles );
        return;
    }
    if ( "FD_TEST_MODE" == "moves" )
    {
        player fd_test_moves( origin, angles );
        return;
    }
    if ( "FD_TEST_MODE" == "extras" || "FD_TEST_MODE" == "pose" )
    {
        player SetPlayerAngles( angles );
        player FreezeControls( true );
        if ( "FD_TEST_MODE" == "extras" )
        {
            player fd_test_sounds();
        }
        level.zombie_ai_limit = 0;
        player fd_test_specials( origin, angles );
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

// A mod sound under a stock name is in use when both names report the same length.
function fd_test_sounds()
{
    level.zombie_ai_limit = 0;
    foreach ( ai in GetAITeamArray( level.zombie_team ) )
    {
        ai DoDamage( ai.health + 100, ai.origin );
    }
    foreach ( name in Array( "zmb_zombie_head_gib", "fd_fluff_head", "zmb_death_gibs", "fd_fluff_limb", "zmb_health_lowhealth_enter" ) )
    {
        IPrintLnBold( "TEST sound " + name + " ms " + SoundGetPlaybackTime( name ) );
    }
    SetDvar( "fd_sounds", "play" );
    wait 6;
    IPrintLnBold( "TEST played " + GetDvarString( "fd_sounds" ) );
}

// Measures the special enemies: model names, attached parts, and every bone relative to the enemy.
function fd_test_specials( origin, angles )
{
    names = Array( "margwa", "raps", "wasp" );
    spawners = [];
    spawners[0] = level.margwa_spawners;
    spawners[1] = level.raps_spawners;
    spawners[2] = level.wasp_spawners;
    away = Array( 260, 130, 130 );
    for ( i = 0; i < names.size; i++ )
    {
        if ( !IsDefined( spawners[i] ) || !IsDefined( spawners[i][0] ) )
        {
            IPrintLnBold( "TEST special " + names[i] + " has no spawner" );
            continue;
        }
        spawners[i][0].script_forcespawn = true;
        enemy = zombie_utility::spawn_zombie( spawners[i][0] );
        if ( !IsDefined( enemy ) )
        {
            IPrintLnBold( "TEST special " + names[i] + " did not spawn" );
            continue;
        }
        enemy.ignoreall = true;
        spot = origin + VectorScale( AnglesToForward( angles ), away[i] );
        anchor = Spawn( "script_model", spot );
        anchor SetModel( "tag_origin" );
        anchor.angles = ( 0, angles[1] + 180, 0 );
        if ( IsActor( enemy ) )
        {
            enemy ForceTeleport( spot, anchor.angles );
        }
        else
        {
            anchor.origin += ( 0, 0, 40 );
            enemy.origin = anchor.origin;
            enemy.angles = anchor.angles;
        }
        enemy LinkTo( anchor );
        wait 0.5;
        if ( "FD_TEST_MODE" == "pose" )
        {
            for ( sample = 0; sample < 4; sample++ )
            {
                fd_test_pose_sample( names[i], enemy, sample );
            }
            // Does the enemy accept another model at all? The bear stands in for the plushie to come.
            enemy SetModel( "fd_teddy_body" );
            IPrintLnBold( "TEST swapped " + names[i] + " to " + enemy.model );
        }
        else
        {
            fd_test_bones( names[i], enemy );
        }
        for ( turn = 0; turn < 4 && IsDefined( enemy ); turn++ )
        {
            IPrintLnBold( "TEST special " + names[i] + " side " + turn );
            wait 1.5;
            anchor.angles += ( 0, 90, 0 );
        }
        // Out of sight, not deleted: the stock scripts still hold on to it.
        anchor.origin -= ( 0, 0, 3000 );
        wait 1;
    }
    IPrintLnBold( "TEST extras done" );
}

// Every bone's place and turn at one instant: read in a single frame, then printed slowly.
function fd_test_pose_sample( name, enemy, sample )
{
    lines = [];
    line = "";
    count = GetNumParts( enemy.model );
    for ( i = 0; i < count; i++ )
    {
        bone = GetPartName( enemy.model, i );
        line += " " + bone + "=" + enemy GetTagOrigin( bone ) + enemy GetTagAngles( bone );
        if ( i % 4 == 3 || i == count - 1 )
        {
            lines[ lines.size ] = line;
            line = "";
        }
    }
    foreach ( text in lines )
    {
        IPrintLnBold( "TEST pose " + name + " " + sample + text );
        wait 0.05;
    }
}

function fd_test_bones( name, enemy )
{
    count = GetNumParts( enemy.model );
    IPrintLnBold( "TEST special " + name + " archetype " + enemy.archetype + " model " + enemy.model + " parts " + count );
    for ( i = 0; i < enemy GetAttachSize(); i++ )
    {
        IPrintLnBold( "TEST attached " + name + " " + enemy GetAttachModelName( i ) );
    }
    line = "";
    for ( i = 0; i < count && IsDefined( enemy ); i++ )
    {
        bone = GetPartName( enemy.model, i );
        point = enemy GetTagOrigin( bone );
        if ( IsDefined( point ) )
        {
            // Tenths of an inch: forward, left, up.
            offset = point - enemy.origin;
            x = Int( VectorDot( offset, AnglesToForward( enemy.angles ) ) * 10 );
            y = Int( VectorDot( offset, AnglesToRight( enemy.angles ) ) * -10 );
            z = Int( VectorDot( offset, AnglesToUp( enemy.angles ) ) * 10 );
            line += " " + bone + "=" + x + "," + y + "," + z;
        }
        if ( i % 5 == 4 || i == count - 1 )
        {
            IPrintLnBold( "TEST bones " + name + line );
            line = "";
            wait 0.05;
        }
    }
}

// The film for people to watch: real Relay fire at walking bears, then one scene per limb.
// tools/game.py holds the trigger between "TEST fire" and "TEST hold".
function fd_test_demo( origin, angles )
{
    self FreezeControls( false );
    self EnableWeapons();
    self.fd_aim = undefined;
    self thread fd_demo_aim( angles );
    self thread fd_demo_supply();
    level.zombie_ai_limit = 4;

    level.zombie_vars["zombie_spawn_delay"] = 0.3;

    // Start each bear down the street, in plain view. From there it runs at the player by itself.
    while ( GetAITeamArray( level.zombie_team ).size < 3 )
    {
        wait 0.1;
    }
    IPrintLn( "TEST film" );
    wait 2;
    IPrintLnBold( "Bears walking, running and sprinting in" );
    end = GetTime() + 14000;
    IPrintLn( "TEST fire" );
    speeds = Array( "walk", "run", "sprint" );
    side = -1;
    while ( GetTime() < end )
    {
        self.fd_aim = undefined;
        ready = [];
        foreach ( ai in GetAITeamArray( level.zombie_team ) )
        {
            if ( !IsAlive( ai ) || !IS_TRUE( ai.zombie_init_done ) )
            {
                continue;
            }
            if ( !IS_TRUE( ai.fd_placed ) )
            {
                ai.fd_placed = true;
                ai zombie_utility::set_zombie_run_cycle( speeds[side + 1] );
                ai fd_demo_inside();
                ai ForceTeleport( origin + VectorScale( AnglesToForward( angles ), 420 ) + VectorScale( AnglesToRight( angles ), side * 45 ), ( 0, angles[1] + 180, 0 ) );
                side = ( side == 1 ? -1 : side + 1 );
            }
            ready[ready.size] = ai;
        }
        nearest = ArrayGetClosest( origin, ready, 330 );
        if ( IsDefined( nearest ) )
        {
            self.fd_target = nearest;
            self.fd_aim = "j_spine4";
        }
        wait 0.1;
    }
    IPrintLn( "TEST hold" );
    level.zombie_ai_limit = 1;
    foreach ( ai in GetAITeamArray( level.zombie_team ) )
    {
        ai DoDamage( ai.health + 100, ai.origin );
    }
    wait 1.5;

    self fd_demo_shot( origin, angles, "Left arm", "j_elbow_le", 900 );
    self fd_demo_shot( origin, angles, "Right arm", "j_elbow_ri", 900 );
    self fd_demo_shot( origin, angles, "Leg", "j_knee_ri", 200 );
    // A body shot can kill first, so go on until a head pops.
    level.fd_popped = undefined;
    for ( i = 0; i < 3 && !IS_TRUE( level.fd_popped ); i++ )
    {
        self fd_demo_shot( origin, angles, "Headshot", "j_head", 300 );
    }

    IPrintLnBold( "Grenade at the feet: a crawling bear" );
    // A blast takes a limb only when it costs at least a tenth of the health, and the bear must live to crawl.
    bear = self fd_demo_bear( origin, angles, 210, 1500 );
    wait 1;
    self MagicGrenadeType( GetWeapon( "frag_grenade" ), bear.origin + ( 0, 0, 6 ), ( 0, 0, 0 ), 0.05 );
    wait 0.7;
    fd_demo_report( "crawler", bear );
    bear Unlink();
    bear fd_demo_inside();
    self.fd_target = bear;
    self.fd_aim = "j_head";
    wait 4;
    if ( IsAlive( bear ) )
    {
        bear.health = 120;
    }
    self fd_demo_fire( bear, 4 );

    IPrintLnBold( "Grenade in a group" );
    level.zombie_ai_limit = 5;
    self.fd_aim = undefined;
    end = GetTime() + 9000;
    while ( GetAITeamArray( level.zombie_team ).size < 5 && GetTime() < end )
    {
        wait 0.2;
    }
    side = -2;
    foreach ( ai in GetAITeamArray( level.zombie_team ) )
    {
        spot = origin + VectorScale( AnglesToForward( angles ), 210 ) + VectorScale( AnglesToRight( angles ), side * 34 );
        ai ForceTeleport( spot, ( 0, angles[1] + 180, 0 ) );
        side++;
    }
    wait 0.6;
    self MagicGrenadeType( GetWeapon( "frag_grenade" ), origin + VectorScale( AnglesToForward( angles ), 200 ) + ( 0, 0, 30 ), ( 0, 0, 0 ), 0.05 );
    wait 4;

    IPrintLnBold( "Bears attacking" );
    level.zombie_ai_limit = 2;
    self.fd_aim = undefined;
    end = GetTime() + 12000;
    while ( GetTime() < end )
    {
        foreach ( ai in GetAITeamArray( level.zombie_team ) )
        {
            if ( IsAlive( ai ) && IS_TRUE( ai.zombie_init_done ) && !IS_TRUE( ai.fd_placed ) )
            {
                ai.fd_placed = true;
                ai fd_demo_inside();
                ai ForceTeleport( origin + VectorScale( AnglesToForward( angles ), 150 ), ( 0, angles[1] + 180, 0 ) );
            }
        }
        wait 0.1;
    }
    IPrintLn( "TEST demo done" );
}

// The film of how the bears move: the waddle and the hug from the side, then bears that come for the player by themselves.
function fd_test_moves( origin, angles )
{
    self FreezeControls( false );
    self.fd_aim = undefined;
    self thread fd_demo_aim( angles );
    self thread fd_demo_supply();
    level.zombie_ai_limit = 1;
    ahead = AnglesToForward( angles );
    aside = AnglesToRight( angles );
    bear = fd_test_next_zombie();
    IPrintLn( "TEST film" );

    names = Array( "Waddle: walking", "Waddle: running", "Waddle: sprinting" );
    anims = Array( "ai_zombie_base_walk_ad_v1", "ai_zombie_base_run_ad_v1", "ai_zombie_base_sprint_au_v1" );
    for ( i = 0; i < anims.size; i++ )
    {
        IPrintLnBold( names[i] );
        for ( pass = 0; pass < 2; pass++ )
        {
            bear = fd_test_next_zombie();
            // It starts half its way from the middle of the picture, once from each side.
            way = Length( GetMoveDelta( anims[i], 0, 1, bear ) );
            side = ( pass ? 1 : -1 );
            spot = origin + VectorScale( ahead, 170 ) + VectorScale( aside, side * way / 2 );
            self.fd_target = bear;
            self.fd_aim = "j_spinelower";
            bear fd_test_play( anims[i], spot, ( 0, angles[1] + side * 90, 0 ) );
        }
    }

    hugs = Array( "ai_zombie_base_ad_attack_v1", "ai_zombie_base_ad_attack_v2" );
    foreach ( hug in hugs )
    {
        IPrintLnBold( "Hug from the side" );
        bear = fd_test_next_zombie();
        self.fd_target = bear;
        self.fd_aim = "j_spine4";
        bear fd_test_play( hug, origin + VectorScale( ahead, 95 ), ( 0, angles[1] + 235, 0 ) );
    }

    // Plenty of health instead of none lost, to see that every hug still hurts.
    self DisableInvulnerability();
    self.maxhealth = 20000;
    names = Array( "A walking bear comes for a hug", "A running bear comes for a hug", "A sprinting bear comes for a hug" );
    speeds = Array( "walk", "run", "sprint" );
    for ( i = 0; i < speeds.size; i++ )
    {
        fd_test_clear();
        bear = fd_test_next_zombie();
        IPrintLnBold( names[i] );
        bear fd_test_come( speeds[i], origin + VectorScale( ahead, 400 ), angles[1] + 180 );
        self.fd_target = bear;
        self.fd_aim = "j_spine4";
        self.health = self.maxhealth;
        start = GetTime();
        while ( IsAlive( bear ) && Distance( bear.origin, self.origin ) > 75 && GetTime() - start < 20000 )
        {
            wait 0.05;
        }
        IPrintLn( "TEST moves " + speeds[i] + " took " + ( GetTime() - start ) + " ms" );
        lost = 0;
        for ( tick = 0; tick < 100; tick++ )
        {
            if ( self.health < self.maxhealth )
            {
                lost += self.maxhealth - self.health;
                IPrintLn( "TEST moves hug hurt " + ( self.maxhealth - self.health ) );
                self.health = self.maxhealth;
            }
            wait 0.05;
        }
        IPrintLn( "TEST moves " + speeds[i] + " hugs cost " + lost );
    }
    self EnableInvulnerability();

    fd_test_clear();
    IPrintLnBold( "A crowd" );
    level.zombie_ai_limit = 8;
    self.fd_aim = undefined;
    end = GetTime() + 16000;
    count = 0;
    while ( GetTime() < end )
    {
        foreach ( ai in GetAITeamArray( level.zombie_team ) )
        {
            if ( IsAlive( ai ) && IS_TRUE( ai.zombie_init_done ) && !IS_TRUE( ai.fd_placed ) )
            {
                ai fd_test_come( speeds[count % 3], origin + VectorScale( ahead, 420 ) + VectorScale( aside, ( count % 3 - 1 ) * 45 ), angles[1] + 180 );
                count++;
            }
        }
        wait 0.1;
    }
    IPrintLn( "TEST moves done" );
}

function fd_test_clear()
{
    foreach ( ai in GetAITeamArray( level.zombie_team ) )
    {
        ai DoDamage( ai.health + 100, ai.origin );
    }
    wait 2.5;
}

function fd_test_play( name, spot, turned )
{
    self AnimScripted( "fd_test_play", spot, turned, name );
    wait GetAnimLength( name );
    self StopAnimScripted();
}

function fd_test_come( speed, spot, yaw )
{
    self.fd_placed = true;
    self zombie_utility::set_zombie_run_cycle( speed );
    self fd_demo_inside();
    self ForceTeleport( spot, ( 0, yaw, 0 ) );
}

// Keeps the sight on the chosen bone, or straight ahead when there is none.
function fd_demo_aim( angles )
{
    self endon( "disconnect" );
    weapon = GetWeapon( "fd_relay18" );
    while ( true )
    {
        if ( IsDefined( self.fd_aim ) && IsDefined( self.fd_target ) )
        {
            point = self.fd_target GetTagOrigin( self.fd_aim );
            if ( IsDefined( point ) )
            {
                // j_head sits in the neck, where a raised arm gets in the way.
                lift = ( self.fd_aim == "j_head" ? 7 : 0 );
                self SetPlayerAngles( VectorToAngles( point + ( 0, 0, lift ) - self GetEye() ) );
            }
        }
        else
        {
            self SetPlayerAngles( angles );
        }
        if ( self GetWeaponAmmoClip( weapon ) < 6 )
        {
            self SetWeaponAmmoClip( weapon, 18 );
        }
        wait 0.05;
    }
}

// Bears keep coming. An empty round would end and leave a long pause.
function fd_demo_supply()
{
    self endon( "disconnect" );
    while ( true )
    {
        level.zombie_total = 20;
        wait 0.25;
    }
}

// A zombie walks to its window first. This tells the game it is already in, so it goes for the player.
function fd_demo_inside()
{
    self.find_flesh_struct_string = "find_flesh";
    self.first_node = undefined;
    self.got_to_entrance = true;
    self zm_spawner::zombie_complete_emerging_into_playable_area();
}

function fd_demo_bear( origin, angles, away, health )
{
    bear = fd_test_next_zombie();
    fd_test_pose( bear, origin + VectorScale( AnglesToForward( angles ), away ), angles[1] + 180 );
    bear.maxhealth = health;
    bear.health = health;
    return bear;
}

function fd_demo_shot( origin, angles, caption, bone, health )
{
    bear = self fd_demo_bear( origin, angles, 120, health );
    if ( bone == "j_head" )
    {
        level thread fd_demo_hits( bear );
    }
    self.fd_target = bear;
    self.fd_aim = bone;
    IPrintLnBold( caption );
    wait 1.2;
    self fd_demo_fire( bear, 3 );
    fd_demo_report( caption, bear );
    // Look at the whole bear for a moment, not at the bone that just left.
    self.fd_aim = "j_spinelower";
    wait 1.6;
    fd_demo_report( caption + " later", bear );
    if ( IsDefined( bear ) && IsAlive( bear ) )
    {
        self.fd_aim = "j_spine4";
        bear.health = 60;
        self fd_demo_fire( bear, 2 );
    }
    wait 1.8;
    self.fd_aim = undefined;
    if ( IsDefined( bear ) )
    {
        if ( IsAlive( bear ) )
        {
            bear DoDamage( bear.health + 100, bear.origin );
        }
        else
        {
            bear Delete();
        }
    }
}

function fd_demo_hits( bear )
{
    while ( IsDefined( bear ) )
    {
        bear waittill( "damage", amount, attacker, direction, point, type );
        if ( IsDefined( bear ) )
        {
            weapon = attacker GetCurrentWeapon();
            if ( IS_TRUE( bear.head_gibbed ) )
            {
                level.fd_popped = true;
            }
            IPrintLn( "TEST hit " + type + " " + bear.damageLocation + " " + amount + " left " + bear.health + "/" + bear.maxhealth
                + " popped " + IS_TRUE( bear.head_gibbed ) + " class " + weapon.weapClass + " starter " + ( weapon == level.start_weapon )
                + " state " + ( IsDefined( bear.gib_state ) ? bear.gib_state : 0 ) );
        }
    }
}

// Fires until the bear loses a limb or falls. If the real trigger is not reaching the game, bullets are placed by script.
function fd_demo_fire( bear, seconds )
{
    weapon = GetWeapon( "fd_relay18" );
    before = ( IsDefined( bear.gib_state ) ? bear.gib_state : 0 );
    clip = self GetWeaponAmmoClip( weapon );
    fired = false;
    IPrintLn( "TEST fire" );
    start = GetTime();
    while ( GetTime() - start < seconds * 1000 && IsDefined( bear ) && IsAlive( bear ) )
    {
        if ( self.fd_aim != "j_head" && ( IsDefined( bear.gib_state ) ? bear.gib_state : 0 ) != before )
        {
            break;
        }
        fired = fired || self GetWeaponAmmoClip( weapon ) != clip;
        if ( !fired && GetTime() - start > 900 && IsDefined( bear GetTagOrigin( self.fd_aim ) ) )
        {
            MagicBullet( weapon, self GetEye(), bear GetTagOrigin( self.fd_aim ), self );
        }
        wait 0.1;
    }
    IPrintLn( "TEST hold" );
}

function fd_demo_report( name, bear )
{
    if ( !IsDefined( bear ) )
    {
        IPrintLn( "TEST result " + name + ": removed" );
        return;
    }
    parts = "";
    for ( i = 0; i < bear GetAttachSize(); i++ )
    {
        parts += " + " + bear GetAttachModelName( i );
    }
    IPrintLn( "TEST result " + name + ": " + fd_test_state( bear ) + parts );
}
