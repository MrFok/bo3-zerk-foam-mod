function fd_volley( name, eye, angles, ads, client )
{
    forward = AnglesToForward( angles );
    right = AnglesToRight( angles );
    up = AnglesToUp( angles );
    muzzle = undefined;
    count = 1;
    spread = 0;
    switch ( name )
    {
        case "shotgun_pump": count = 7; spread = 0.082; break;
        case "shotgun_semiauto": count = 5; spread = 0.064; break;
        case "shotgun_precision": count = 3; spread = 0.045; break;
        case "shotgun_fullauto": count = 4; spread = 0.075; break;
    }
    if ( ads )
    {
        spread *= 0.55;
    }
    for ( i = 0; i < count; i++ )
    {
        direction = forward;
        if ( i > 0 )
        {
            angle = 360.0 * ( i - 1 ) / ( count - 1 ) + 15;
            radial = right * Cos( angle ) + up * Sin( angle );
            direction += radial * spread;
        }
        hit = BulletTrace( eye, eye + direction * 1600, true, self );
        target = hit["position"];
        depth = Distance( eye, target );
        if ( depth <= 16 )
        {
            continue;
        }
        if ( !IsDefined( muzzle ) )
        {
            muzzle = self fd_muzzle( client, name, eye, forward, right, up, ads, depth );
        }
        start = muzzle;
        if ( depth < 55 )
        {
            start = eye + ( muzzle - eye ) * ( depth / 55 );
        }
        dart = self fd_spawn_dart( client, start );
        dart thread fd_flight( start, hit );
    }
}

function fd_flight( muzzle, hit )
{
    dart = self;
    target = hit["position"];
    impact = hit["fraction"] < 1 && hit["surfacetype"] != "water" && hit["surfacetype"] != "sky";
    travel = target - muzzle;
    direction = VectorNormalize( travel );
    if ( impact )
    {
        target += direction * 0.14;
    }
    distance_to_hit = Distance( muzzle, target );
    dart SetModel( "fd_dart" );
    dart.angles = VectorToAngles( travel );
    if ( distance_to_hit > 112 )
    {
        dart MoveTo( muzzle + direction * 88, 0.04 );
        wait 0.04;
    }
    duration = math::clamp( distance_to_hit / 26000, 0.03, 0.06 );
    dart MoveTo( target, duration );
    wait duration;
    if ( impact )
    {
        dart.origin = target;
        if ( IsDefined( hit["entity"] ) )
        {
            dart LinkTo( hit["entity"] );
        }
        else if ( Abs( hit["normal"][2] ) < 0.5 )
        {
            dart.angles = VectorToAngles( direction + (0,0,0.19) );
        }
        fd_hold_dart( 2.0 );
    }
    dart Delete();
}
