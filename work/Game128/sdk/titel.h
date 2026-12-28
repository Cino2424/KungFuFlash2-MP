/* Title pages for GAME128 programs on the C128 in 80 columns: single player, or multiplayer as host or
   client with server, port, name and password. See sdk/ANLEITUNG.md. Texts are German like the games. */
#ifndef GAME128_TITEL_H
#define GAME128_TITEL_H
#include "net.h"
enum{
    TITEL_ENDE,                     /* the player wants to stop: titel_aus() and return */
    TITEL_ALLEIN,                   /* single player: no network, no net_ function works */
    TITEL_HOST,                     /* connected, in the own room. The first net_poll() returns NET_PLAYER */
    TITEL_CLIENT,                   /* connected, in the room of somebody else, the same */
    TITEL_TEST                      /* connected, alone with the computer of the server. Only with titel_test */
};
extern char titel_name[NET_NAME+1]; /* name of the player */
extern char titel_raum[NET_NAME+1]; /* name of the room */
extern char titel_passwort[13];     /* "" if the room is open for everybody */
extern const char *titel_meldung;   /* set it before titel() to show a line, at most 75 characters. A \n begins a second one */
extern byte titel_test;             /* 1 offers T on the page of host and client */
extern byte titel_ab;              /* 1 leaves out the first page, for games with a picture of their own there. STOP then is TITEL_ENDE */
void titel_an(void);                /* first in main(): address, 80 columns, 1 MHz */
/* Shows the pages until something is to be done. Closes the connection of the last match and
   restores screen, colours and character set, so the game may have changed all of that. */
byte titel(const char *spiel,const char *kennung,byte plaetze);
/* Only for single player: 1 before the game writes to the VDC ($D600) by itself, REMOTE128 waits until titel(). */
void titel_bild(byte an);
void titel_aus(void);               /* last in main(), also closes the connection */
#endif
