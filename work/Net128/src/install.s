; BASIC start line, copies NETZ128 to its places and switches it on.
.setcpu "6502"
MMU = $ff00
from = $fa
to = $fc
.segment "LOADADDR"
    .word $1c01
.segment "CODE"
    .word next
    .word 10
    .byte $9e,"7181",0
next: .word 0
start:
.assert start = 7181, lderror, "SYS-Adresse"
    lda #$3e
    sta MMU
    lda $0b06           ; replace a running copy, or the drive of the KFF2 menu (K128)
    cmp #'N'
    beq :+
    cmp #'K'
:   bne :+
    lda $0b07
    cmp #'1'
    bne :+
    jsr $0b03
    lda #$3e
    sta MMU
:   ldx #0
:   lda low,x
    sta $0b00,x
.ifdef VICE
    lda nmi,x
    sta $0e00,x
    lda nmi+256,x
    sta $0f00,x
.endif
    inx
    bne :-
    lda #<high
    sta from
    lda #>high
    sta from+1
    lda #0
    sta to
    lda #$f0
    sta to+1
    ldy #0
:   lda (from),y
    sta (to),y
    iny
    bne :-
    inc from+1
    inc to+1
    lda to+1
    cmp #$ff
    bne :-
    lda #0              ; BASIC programs end below
    sta $1212
    lda #$f0
    sta $1213
; Server, port and code: what REMOTE128 uses, otherwise C128.TXT, otherwise as built
    ldx #13
:   lda $f000,x
    sta KF,x
    dex
    bpl :-
    lda kf_port         ; the drive uses the port after REMOTE128
    bne :+
    dec kf_port+1
:   dec kf_port
    lda #0
    sta kf_flags
    jsr kf_remote
    bcc :+
    jsr kf_load
:   inc kf_port
    bne :+
    inc kf_port+1
:   ldx #13
:   lda KF,x
    sta $f000,x
    dex
    bpl :-
    lda #0
    sta MMU
    jsr kf_say
    bcs :+
    jmp $0b00
:   rts
KF:   .res 70
KF_SAY = 1
.include "../../Konfig128/src/konfig.s"
low:  .incbin "low.bin"
.ifdef VICE
nmi:  .incbin "nmi.bin"
    .res 256
.endif
high: .incbin "high.bin"
