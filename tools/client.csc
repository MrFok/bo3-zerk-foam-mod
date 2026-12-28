// Replaces scripts/zm/_zm_ffotd.csc, an empty stock hook that every Zombies map loads.
// Limb loss is drawn on the client: stuffing replaces its blood, and plush limbs replace its body parts.
#using scripts\codescripts\struct;
#using scripts\shared\callbacks_shared;

#insert scripts\shared\shared.gsh;
#insert scripts\shared\ai\systems\gib.gsh;

#precache( "client_fx", "fd/fx_stuffing_burst" );
#precache( "client_fx", "fd/fx_stuffing_puff" );

#namespace zm_ffotd;

function main_start() {}

function main_end()
{
    fd_stuff_everything();
    // Again once the map script has finished adding its own effects.
    callback::on_localclient_connect( &fd_client_ready );
}

function fd_client_ready( localClientNum )
{
    fd_stuff_everything();
}

function fd_stuff_everything()
{
    level.fd_stuffed = 0;
    foreach ( bundle in level.scriptbundles[ "gibcharacterdef" ] )
    {
        foreach ( flag, piece in bundle.gibs )
        {
            piece.gibmodel = undefined;
            piece.gibdynentfx = undefined;
            piece.gibsound = undefined;
            if ( IsDefined( piece.gibfx ) )
            {
                piece.gibfx = "fd/fx_stuffing_burst";
                level.fd_stuffed++;
            }
            if ( "FD_ZOMBIE_MODEL" == "fd_teddy" )
            {
                fd_loose_limb( piece, flag );
            }
        }
    }
    level._effect = fd_stuff_effects( level._effect );
}

// The model that flies off, the bone it starts from, and where the stuffing bursts out.
function fd_loose_limb( piece, flag )
{
    switch ( flag )
    {
        case GIB_TORSO_HEAD_FLAG:
            limb = Array( "head", "j_head", "j_neck" );
            break;
        case GIB_TORSO_RIGHT_ARM_FLAG:
            limb = Array( "rarm", "j_elbow_ri", "j_shoulder_ri" );
            break;
        case GIB_TORSO_LEFT_ARM_FLAG:
            limb = Array( "larm", "j_elbow_le", "j_shoulder_le" );
            break;
        case GIB_LEGS_RIGHT_LEG_FLAG:
            limb = Array( "rleg", "j_knee_ri", "j_knee_ri" );
            break;
        case GIB_LEGS_LEFT_LEG_FLAG:
            limb = Array( "lleg", "j_knee_le", "j_knee_le" );
            break;
        default:
            return;
    }
    piece.gibmodel = "fd_teddy_loose_" + limb[0];
    piece.gibtag = limb[1];
    piece.gibfxtag = limb[2];
    piece.gibfx = "fd/fx_stuffing_burst";
    piece.gibdynentfx = "fd/fx_stuffing_puff";
}
