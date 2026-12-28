; KFF2 as a disk drive in the C128 mode, for programs started from the KFF2 menu. BASIC and
; everything else that goes through the kernal vectors can load, read and write on the card
; or in the disk image the program came from. The number is that of the KFF2 menu, usually 8.
; Entry points at $0B00, the rest at the top of bank 0 under the ROM. SYS2816 switches on
; again (needed after STOP/RESTORE), SYS2819 off. Same layout as NETZ128, see there.
; The registers are described in t80drive.h (KFF2 2.T8).
.setcpu "6502"
IO     = $de00
MMU    = $ff00
SPEED  = $d030
HIGH   = $3e            ; RAM of bank 0 everywhere, I/O visible
FETCH  = $02a2          ; kernal helpers in common RAM, both restore the MMU
FETCHP = $02aa
STASH  = $02af
STASHP = $02b9
ST     = $90
VERCK  = $93
LDTND  = $98
DFLTN  = $99
DFLTO  = $9a
STAL   = $c1
EAL    = $ae
FNLEN  = $b7
LA     = $b8
SA     = $b9
FA     = $ba
FNADR  = $bb
BA     = $c6
FNBANK = $c7
MEMUSS = $c3
LAT    = $0362
FAT    = $036c
SAT    = $0376
ptr    = $fc            ; saved around every call
F_OPEN=0
F_CLOSE=2
F_CHKIN=4
F_CHKOUT=6
F_CLRCH=8
F_BASIN=10
F_BSOUT=12
F_GETIN=14
F_CLALL=16
F_LOAD=18
F_SAVE=20
LAST=20

.segment "LOW"
    jmp on
    jmp off
    .byte $4b,$31,$32,$38,1     ; K128
dev: .byte 8
r_a: .byte 0
r_x: .byte 0
r_y: .byte 0
r_p: .byte 0
fn:  .byte 0
cfg: .byte 0
mhz: .byte 0
jv:  .word 0
old: .res LAST+2
s_open:
    ldx #F_OPEN
    .byte $2c
s_load:
    ldx #F_LOAD         ; A holds the verify flag, X and Y are in $C3 already
    .byte $2c
s_save:
    ldx #F_SAVE
    pha
    lda FA
    cmp dev
    beq :+
    jsr aim
    pla
    jmp (jv)
:   stx fn
    pla
    jmp go
s_basin:                ; these three keep X and Y
    pha
    lda DFLTN
    cmp dev
    beq :+
    pla
    jmp (old+F_BASIN)
:   lda #F_BASIN
    bne named
s_getin:
    pha
    lda DFLTN
    cmp dev
    beq :+
    pla
    jmp (old+F_GETIN)
:   lda #F_GETIN
    bne named
s_bsout:
    pha
    lda DFLTO
    cmp dev
    beq :+
    pla
    jmp (old+F_BSOUT)
:   lda #F_BSOUT
    bne named
s_close:
    pha
    lda #F_CLOSE
    bne named           ; carry matters to the kernal, nothing here changes it
s_chkin:
    pha
    lda #F_CHKIN
    bne named
s_chkout:
    pha
    lda #F_CHKOUT
    bne named
s_clrch:
    pha
    lda #F_CLRCH
    bne named
s_clall:
    pha
    lda #F_CLALL
named:
    sta fn
    pla
go:
    sta r_a
    stx r_x
    sty r_y
    php
    pla
    sta r_p
    lda MMU
    sta cfg
    lda #HIGH
    sta MMU
    jsr enter
    ldy cfg
    sty MMU
    tax
    beq back            ; done here
    ldx fn
    jsr aim
    jsr back
    jmp (jv)
back:
    lda r_p
    pha
    lda r_a
    ldx r_x
    ldy r_y
    plp
    rts
on: sec
    .byte $24           ; skips CLC
off:
    clc
    lda #HIGH
    sta MMU
    jsr onoff
    lda #0
    sta MMU
    rts
aim:
    lda old,x
    sta jv
    lda old+1,x
    sta jv+1
    rts
.assert * <= $0c00, error, "LOW too long"

.segment "CODE"
start:
vecs:   .word $031a,$031c,$031e,$0320,$0322,$0324,$0326,$032a,$032c,$0330,$0332
mine:   .word s_open,s_close,s_chkin,s_chkout,s_clrch,s_basin,s_bsout,s_getin,s_clall,s_load,s_save
jobs:   .word n_open-1,n_close-1,n_chkin-1,n_chkout-1,n_clrch-1,n_basin-1,n_bsout-1,n_basin-1,n_clall-1,n_load-1,n_save-1
banks:  .byte $3f,$7f,$bf,$ff,$16,$56,$96,$d6,$2a,$6a,$aa,$ea,$06,$0a,$01,$00

.macro vector
    lda vecs,x
    sta ptr
    lda vecs+1,x
    sta ptr+1
.endmacro
onoff:
    php
    sei
    ldx #LAST
    bcc remove
@next:
    vector
    ldy #1
    lda (ptr),y
    cmp mine+1,x
    beq @skip           ; $0Bxx is ours
    sta old+1,x
    lda mine+1,x
    sta (ptr),y
    dey
    lda (ptr),y
    sta old,x
    lda mine,x
    sta (ptr),y
@skip:
    dex
    dex
    bpl @next
    plp
    rts
remove:
    vector
    ldy #1
    lda (ptr),y
    cmp mine+1,x
    bne @skip
    lda old+1,x
    sta (ptr),y
    dey
    lda old,x
    sta (ptr),y
@skip:
    dex
    dex
    bpl remove
    plp
    rts

; Returns A = 0 if the call is done, 1 if the kernal has to go on.
enter:
    cld
    lda ptr
    sta zp
    lda ptr+1
    sta zp+1
    lda SPEED           ; the cartridge port runs at 1 MHz
    sta mhz
    and #$fe
    sta SPEED
    ldx fn
    jsr dispatch
    ldy zp
    sty ptr
    ldy zp+1
    sty ptr+1
    ldy mhz
    sty SPEED
    rts
dispatch:
    lda jobs+1,x
    pha
    lda jobs,x
    pha
    rts
again:                  ; not ours
    lda #1
    rts
fine:                   ; carry clear for the caller, flags for A
    lda r_p
    and #$7c
    ldx r_a
    bne :+
    ora #2
:   cpx #$80
    bcc :+
    ora #$80
:   sta r_p
    lda #0
    rts
fail:                   ; kernal error A
    sta r_a
    lda r_p
    ora #1
    sta r_p
    lda #0
    rts

; A = command, X = channel, Y = second argument. Returns the first byte of the answer,
; 5 (device not present) if the KFF2 refuses.
command:
    stx IO+14
    sty IO+15
    sta IO+11
:   lda IO+12
    bmi :-
    cmp #1
    bne @no
    lda IO+13
    rts
@no:
    lda #5
    rts
; Sends the file name.
name:
    sta IO+12
    ldx FNBANK
    lda banks,x
    sta tmp
    lda FNADR
    sta ptr
    lda FNADR+1
    sta ptr+1
    lda #ptr
    sta FETCHP
    ldy #0
@next:
    cpy FNLEN
    beq @end
    ldx tmp
    jsr FETCH
    sta IO+13
    iny
    bne @next
@end:
    rts
; Ends a transfer to the drive, commands for channel 15 run now.
flush:
    lda #21
    ldx wchan
    bne command         ; 0 is for loading only
    rts

; ---------------------------------------------------------------- kernal calls
; X = logical file. Returns its index in X, carry set if there is none of ours.
find:
    txa
    ldx LDTND
:   dex
    bmi @none
    cmp LAT,x
    bne :-
    lda FAT,x
    cmp dev
    bne @none
    clc
    rts
@none:
    sec
    rts
n_open:
    lda LA
    ldx LDTND
@dup:
    dex
    bmi :+
    cmp LAT,x
    bne @dup
    lda #2
    jmp fail
:   ldx LDTND
    cpx #10
    bcc :+
    lda #1
    jmp fail
:   lda #0
    sta ST
    jsr flush
    jsr name
    lda SA
    and #15
    tax
    lda #17
    jsr command         ; problems show up in the error channel, as with a drive
    cmp #0
    beq :+
    jmp fail
:   ldx LDTND
    inc LDTND
    lda LA
    sta LAT,x
    lda SA
    ora #$60
    sta SA
    sta SAT,x
    lda FA
    sta FAT,x
    jmp fine
n_close:
    ldx r_a
    jsr find
    bcs @no
    stx index
    jsr flush
    ldx index
    lda SAT,x
    and #15
    tax
    lda #18
    jsr command
    dec LDTND           ; the last entry moves into the gap
    ldy LDTND
    ldx index
    lda LAT,y
    sta LAT,x
    lda FAT,y
    sta FAT,x
    lda SAT,y
    sta SAT,x
    jmp fine
@no:
    jmp again
select:                 ; as the kernal does for CHKIN and CHKOUT
    ldx r_x
    jsr find
    bcs @no
    lda LAT,x
    sta LA
    lda FAT,x
    sta FA
    lda SAT,x
    sta SA
    and #15
    sta index
    jsr flush
    lda #0
    sta ST
    ldx index
    lda dev
    clc
@no:
    rts
n_chkin:
    jsr select
    bcs not_ours
    stx inch
    sta DFLTN
    jmp fine
n_chkout:
    jsr select
    bcs not_ours
    stx wchan
    sta DFLTO
    jmp fine
not_ours:
    jmp again
n_clrch:
    jsr quiet
    jmp again
quiet:
    lda DFLTN
    cmp dev
    bne :+
    lda #0
    sta DFLTN
:   lda DFLTO
    cmp dev
    bne :+
    lda #3
    sta DFLTO
    jmp flush
:   rts
n_clall:                ; RUN, NEW and CLR come here, too
    jsr quiet
    ldx LDTND
@next:
    dex
    bmi not_ours
    lda FAT,x
    cmp dev
    bne @next
    lda #18
    ldx #15             ; closes all of them
    jsr command
    jmp again
n_basin:
    lda #19
    ldx inch
    jsr command
    sta r_a
    lda IO+13
    beq :+
    sta ST
:   jmp fine
n_bsout:
    ldy r_a
    jsr put
    jmp fine
put:                    ; Y = byte
    lda #20
    ldx wchan
    jsr command
    cmp #0
    beq :+
    lda #$80
    sta ST
:   rts

needname:
    lda #0
    sta ST
    lda FNLEN
    bne :+
    pla
    pla
    lda #8
    jmp fail
:   jsr flush
    jsr name
    lda BA
    and #15
    tax
    lda banks,x
    sta tmp
    lda #ptr
    sta STASHP
    sta FETCHP
    ldx #1              ; for n_save
    lda #17
    rts
n_load:
    lda r_a
    sta VERCK
    jsr needname
    lda #22
    jsr command
    cmp #0
    beq :+
    jmp fail
:   lda IO+13           ; size, address
    sta EAL
    lda IO+13
    sta EAL+1
    lda IO+13
    sta ptr
    lda IO+13
    sta ptr+1
    lda SA
    bne :+
    lda MEMUSS
    sta ptr
    lda MEMUSS+1
    sta ptr+1
:   lda ptr
    clc
    adc EAL
    sta EAL
    lda ptr+1
    adc EAL+1
    sta EAL+1
    bcs @long           ; beyond $FFFF
    lda VERCK
    bne @part
    bit tmp             ; banks 1 and 3 do not reach this program
    bvs @part
    lda #<start
    cmp EAL
    lda #>start
    sbc EAL+1
    bcs @part
@long:
    lda #$10            ; out of memory
    jmp fail
@part:
    lda #23
    jsr command
    beq @done
    sta count
    ldy #0
@next:
    lda IO+13
    ldx VERCK
    bne @verify
    ldx tmp
    cpx #$3f
    bne @slow
    ldx ptr+1
    cpx #$d0            ; I/O is visible there
    bcc @quick
    cpx #$e0
    bcc @slow
@quick:
    sta (ptr),y
@stored:
    inc ptr
    bne :+
    inc ptr+1
:   dec count
    bne @next
    beq @part
@slow:
    ldx tmp
    jsr STASH
    jmp @stored
@verify:
    sta index
    ldx tmp
    jsr FETCH
    cmp index
    beq @stored
    lda ST
    ora #$10
    sta ST
    bne @stored
@done:
    lda ST
    ora #$40
    sta ST
    lda EAL
    sta r_x
    lda EAL+1
    sta r_y
    jmp fine
n_save:
    jsr needname
    jsr command
    cmp #0
    beq :+
    jmp fail
:   lda #1
    sta wchan
    ldy STAL
    sty ptr
    jsr put
    ldy STAL+1
    sty ptr+1
    jsr put
@next:
    lda ptr
    cmp EAL
    lda ptr+1
    sbc EAL+1
    bcs @last
    ldy #0
    ldx tmp
    jsr FETCH
    tay
    jsr put
    inc ptr
    bne @next
    inc ptr+1
    bne @next
@last:
    lda #18
    ldx #1
    jsr command
    jmp fine
wchan:  .byte 1
inch:   .byte 0
zp:     .res 2
tmp:    .byte 0
index:  .byte 0
count:  .byte 0
.assert * <= $ff00, error, "zu lang"
