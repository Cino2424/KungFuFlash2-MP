.export __STARTUP__ : absolute = 1
.export _exit
.import _main, zerobss
.include "zeropage.inc"
.segment "LOADADDR"
.export __LOADADDR__ : absolute = 1
.word $6000
.segment "STARTUP"
    ldx #25
save: lda $02,x
    sta saved,x
    dex
    bpl save
    lda #0
    sta sp
    lda #$bf
    sta sp+1
    jsr zerobss
    jsr _main
_exit:
    ldx #25
restore:
    lda saved,x
    sta $02,x
    dex
    bpl restore
    lda $bf00
    rts
.segment "DATA"
saved: .res 26,0
