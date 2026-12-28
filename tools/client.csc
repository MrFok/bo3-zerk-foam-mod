// Replaces scripts/zm/_zm_ffotd.csc, an empty stock hook that every Zombies map loads.
// Limb loss is drawn on the client: stuffing replaces its blood, and loose body parts are removed.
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
                piece.gibfx = ( flag == GIB_ANNIHILATE_FLAG ? "fd/fx_stuffing_burst" : "fd/fx_stuffing_puff" );
                level.fd_stuffed++;
            }
        }
    }
    level._effect = fd_stuff_effects( level._effect );
}
