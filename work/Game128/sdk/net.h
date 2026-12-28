/* GAME128: multiplayer for C128 programs through the KFF2 and the ESP32. See README.md.
   Call net_poll() in the main loop. It returns one event at a time and keeps the
   connection alive. Lost connections are dialled again, nothing gets lost or doubled. */
#ifndef GAME128_NET_H
#define GAME128_NET_H
typedef unsigned char byte;
typedef unsigned int word;
#define NET_MAX 48                  /* bytes in one message */
#define NET_NAME 12                 /* characters in the name of a player or room */
enum{
    NET_NONE,
    NET_ROOM,                       /* one open room: net_data name, net_from players in it, +128 if it needs a password.
                                       After net_host() the name it really got */
    NET_ROOMS,                      /* end of the list */
    NET_PLAYER,                     /* net_from has this seat, net_data is the name */
    NET_START,                      /* everybody is here: net_seat, net_first, net_seed */
    NET_DATA,                       /* message of net_from: net_data, net_size */
    NET_CHAT,                       /* line of net_from: net_data */
    NET_AWAY,                       /* net_from lost the connection, wait for NET_BACK or NET_LEFT */
    NET_BACK,
    NET_LEFT,                       /* net_from is gone for good */
    NET_REFUSED,                    /* net_join, net_host or net_enter failed: net_from is one of NET_FULL ... */
    NET_OFFLINE,                    /* own connection lost, net_poll() dials again */
    NET_ONLINE,                     /* and has succeeded, the match goes on */
    NET_ENDED                       /* the server does not know us any more: net_close() */
};
/* net_from of NET_REFUSED */
enum{NET_FULL=1,NET_NOT_POSSIBLE,NET_BROKEN,NET_PASSWORD,NET_GONE,NET_TRIES};   /* full or playing, not possible, error in the rules on the server,
                                       password wrong or missing, no such room, too many wrong passwords: wait five minutes */
/* net_open() */
enum{NET_OK,NET_NO_ESP,NET_NO_WIFI,NET_NO_SERVER,NET_WRONG,NET_NO_NAME,NET_NO_CODE,NET_NO_KFF=8};
extern byte net_data[NET_MAX+1],net_size,net_from,net_seat,net_first,net_seed;
extern word net_delay;              /* jiffies until the server confirmed the last message */
/* Six bytes: address and port of the game server, first as built. Taken from the running REMOTE128
   or from C128.TXT on the KFF2 card (Konfig128/src/konfc.s). 0 if there is still no address. */
byte __fastcall__ net_config(byte *six);
/* "192.0.2.7:6434", "name.example.org:6434" or without port, then six keeps its own. Only a name needs the
   network. NET_NO_NAME: not valid or unknown, six is unchanged. Call it before net_open(), not in between. */
byte net_find(const char *address,byte *six);
extern char net_code[17];           /* 12 to 16 letters or digits, invitation for the server of somebody else, set it before net_open().
                                       Empty at home. NET_NO_CODE: missing or wrong */
extern byte net_secure;             /* after net_open() with an invitation: 1 encrypted, 2 not, because our own
                                       ESP firmware is older than 1.8. 0 without invitation */
byte net_open(const byte *ip,word port,const char *game,const char *name);
byte net_rooms(void);               /* answered by NET_ROOM ... NET_ROOMS */
byte net_join(const char *room,byte players);   /* "" any open room, "*" the computer */
/* Rooms with a password, up to 12 characters, capitals do not matter, "" for none. Only for this room and not
   encrypted, so nobody should use a real one. Needs a server from 27.12.2026 on, older ones do not answer. */
byte net_host(const char *room,const char *password,byte players);     /* opens a new room */
byte net_enter(const char *room,const char *password,byte players);    /* only a room that is there */
void net_hold(void);                /* the next net_poll() returns the last event again */
byte net_send(const void *p,byte n);            /* to all others in the room, 0 = try again later */
byte net_chat(const char *s);
byte net_again(void);               /* ready for the next match in the same room */
byte net_leave(void);               /* leaves the room, not the server */
byte net_poll(void);
void net_close(void);
#endif
