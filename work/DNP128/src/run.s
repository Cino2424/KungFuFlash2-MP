; Loads a BASIC 7 program from the KFF2 SD card over the browser and starts it.
; The browser copies this to $0E00 (sprite area) and leaves SYS3584 in the keyboard
; buffer. It runs from BASIC after the browser has ended, so $1C01 is free.
;   RUNARG   9 block of a file, 6 sector of the open DNP
;   RUNARG+1 first block or track/sector, little endian
;   RUNARG+3 bytes left, for 9 only. Both bytes of the load address included
.setcpu "6502"
.ifndef AUTO
.export _runcode,_runsize
.endif
MMU=$ff00
KEYS=$034a
NKEYS=$d0
TEXTTOP=$1210
to=$fb                  ; free for the user
IO=$de00
RUNARG=$0ff0
op=RUNARG
arg=RUNARG+1
left=RUNARG+3
count=RUNARG+5          ; bytes left in the block, two bytes
last=RUNARG+7
.segment "RODATA"
_runcode:
.org $0e00
    lda #<$1c01
    sta to
    lda #>$1c01
    sta to+1
    lda #0
    sta last
    jsr block
    jsr byte            ; load address, checked by the browser
    jsr byte
next:
    jsr byte
    bcs done
    ldy to+1
    cpy #$ff            ; MMU registers and vectors
    beq bad
    ldy #0
    sei
    ldx #$3f            ; RAM 0 everywhere, also behind the I/O
    stx MMU
    sta (to),y
    sty MMU
    cli
    inc to
    bne next
    inc to+1
    bne next
done:
    lda to
    sta TEXTTOP
    lda to+1
    sta TEXTTOP+1
    lda #$52            ; R, shift U: RUN
    sta KEYS
    lda #$d5
    sta KEYS+1
    lda #13
    sta KEYS+2
    lda #3
    sta NKEYS
    rts
bad:
    ldx #$fa            ; back to BASIC with an empty program
    txs
    lda #0
    sta $1c01
    sta $1c02
    lda #<$1c03
    sta TEXTTOP
    lda #>$1c03
    sta TEXTTOP+1
    jsr $ff7d
    .byte 13,"ladefehler",0
    jmp ($0302)         ; BASIC main loop
; next byte in A, C set after the last one
byte:
    lda count
    ora count+1
    bne @have
    lda last
    sec
    bne @end
    jsr block
    bcc byte            ; always
@have:
    lda count
    bne :+
    dec count+1
:   dec count
    lda IO+13
    clc
@end:
    rts
block:
    clc
    ldy #0
    lda arg
    sta IO+14,y         ; indexed, see hwtest/README.md
    lda arg+1
    sta IO+15,y
    lda op
    sta IO+11,y
:   lda IO+12
    bmi :-
    eor #1
    bne bad
    lda op
    eor #9              ; keeps carry clear
    beq file
    lda IO+13           ; link
    sta arg+1
    ldx IO+13
    stx arg
    ldy #254
    tax
    bne :+
    inc last
    ldy arg
    dey
:   sty count
    lda #0
    sta count+1
    rts
file:
    inc arg
    bne :+
    inc arg+1
:   lda left+1
    beq @last
    dec left+1
    lda #0
    sta count
    lda #1
    sta count+1
    lda left
    ora left+1
    bne :+
    inc last
:   rts
@last:
    sta count+1
    lda left
    sta count
    inc last
    rts
codeend:
.assert codeend<=RUNARG, error, "Lader zu lang"
.ifndef AUTO
.reloc
_runsize: .word codeend-$0e00
.endif
