
// Shared by the server and client scripts: swaps every named blood effect for stuffing.
function fd_stuff_effects( effects )
{
    if ( !IsDefined( effects ) )
    {
        return effects;
    }
    foreach ( name in GetArrayKeys( effects ) )
    {
        fx = effects[name];
        if ( !IsString( fx ) || IsSubStr( fx, "fx_stuffing" ) )
        {
            continue;
        }
        if ( IsSubStr( fx, "torso_explo" ) || IsSubStr( fx, "blood_impact_exp" ) )
        {
            effects[name] = "fd/fx_stuffing_burst";
        }
        else if ( IsSubStr( fx, "blood" ) || IsSubStr( fx, "flesh" ) )
        {
            effects[name] = "fd/fx_stuffing_puff";
        }
    }
    return effects;
}
