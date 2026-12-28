; Ordinary BASIC program: moves the resident part to $1300 and installs it.
.setcpu "6502"
SOURCE = $5a            ; BASIC work pointers, saved below
TARGET = $5c
.segment "LOADADDR"
    .word $1c01
.segment "CODE"
    .word next
    .word 10
    .byte $9e,"7181",0
next:
    .word 0
start:
.assert * - next + $1c0b = 7181, lderror, "SYS-Adresse"
    ldx #3
:   lda SOURCE,x
    pha
    dex
    bpl :-
    php
    sei                 ; an older copy may be running from the system IRQ
    lda $1306
    cmp #'R'
    bne @fresh
    lda $1307
    cmp #'1'
    bne @fresh
    jsr $1303
@fresh:
    lda #<image
    sta SOURCE
    lda #>image
    sta SOURCE+1
    lda #<$1300
    sta TARGET
    lda #>$1300
    sta TARGET+1
    ldx #>(imageend-image+255)
    ldy #0
@copy:
    lda (SOURCE),y
    sta (TARGET),y
    iny
    bne @copy
    inc SOURCE+1
    inc TARGET+1
    dex
    bne @copy
    plp
    ldx #0
:   pla
    sta SOURCE,x
    inx
    cpx #4
    bne :-
    jsr kf_start        ; C128.TXT on the KFF2 card replaces address, port and code
    bcs :+
    jmp $1300
:   rts
KF = $0c00              ; RS-232 buffers, REMOTE128 takes them over afterwards
KF_SAY = 1
.include "../../Konfig128/src/konfig.s"
image:
    .incbin "resident.bin",2
imageend:
