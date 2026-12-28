; byte __fastcall__ net_config(byte *six): address and port of the game server, see Game128/src/net.h.
.setcpu "6502"
.export _net_config
.importzp ptr1
.segment "BSS"
KF:     .res 70
.segment "CODE"
_net_config:
    sta ptr1
    stx ptr1+1
    ldy #5
:   lda (ptr1),y
    sta kf_host,y
    dey
    bpl :-
    lda #0
    sta kf_code
    sec                 ; games use the second port after REMOTE128
    lda kf_port
    sbc #2
    sta kf_port
    bcs :+
    dec kf_port+1
:   jsr kf_remote
    bcc :+
    jsr kf_load
:   clc
    lda kf_port
    adc #2
    sta kf_port
    bcc :+
    inc kf_port+1
:   ldy #5
:   lda kf_host,y
    sta (ptr1),y
    dey
    bpl :-
    ldx #0
    lda kf_host         ; 0 if there is no address
    rts
.include "konfig.s"
