; NETZ128: a folder on the Mac as a drive for BASIC 7.0 and everything else that goes
; through the kernal. Entry points at $0B00, the rest at $F000 in bank 0 under the ROM.
; SYS2816 switches on, SYS2819 off. See README.md for the protocol.
.setcpu "6502"
.include "config.inc"
.import _link_take, _link_give, _link_call, _link_restart, _link_hang
.import _link_data, _link_size, _link_n, _link_patience
MMU    = $ff00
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
MSGFLG = $9d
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
ptr    = $fc            ; saved around every call, link.s uses nothing here
cnt    = $fa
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
    .byte "N128",1      ; how the installer and the Mac recognize it
regs:
r_a: .byte 0
r_x: .byte 0
r_y: .byte 0
r_p: .byte 0
fn:  .byte 0
cfg: .byte 0
busy: .byte 0           ; the connection is open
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
    cmp #DEV
s_any:                  ; equal: ours. X = function, A on the stack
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
    cmp #DEV
    beq :+
    pla
    jmp (old+F_BASIN)
:   lda #F_BASIN
    bne named
s_getin:
    pha
    lda DFLTN
    cmp #DEV
    beq :+
    pla
    jmp (old+F_GETIN)
:   lda #F_GETIN
    bne named
s_bsout:
    pha
    lda DFLTO
    cmp #DEV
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
    beq :+              ; done here
    ldx fn
    jsr aim
    jsr back
    jmp (jv)
:
back:
    lda r_p
    pha
    lda r_a
    ldx r_x
    ldy r_y
    plp
    rts
say:                    ; prints A from above
    ldx #0
    stx MMU
    jsr $ffd2
    ldx #HIGH
    stx MMU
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
host:   .byte HOST
    .word NPORT
token:  .byte TOKEN
.assert host = $f000 && token = host+6, lderror, "install.s schreibt hier hinein"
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
    bcc remove
install:
    php
    sei
    ldx #LAST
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
    lda #0              ; also after STOP/RESTORE in the middle of something
    sta busy
    sta rlen
    sta rpos
    sta wlen
    lda #$ff
    sta rchan
    plp
    jsr _link_give
    ldx #<t_on
    ldy #>t_on
print:
    stx ptr
    sty ptr+1
    ldy #0
@next:
    lda (ptr),y
    beq @done
    jsr say
    iny
    bne @next
@done:
    rts
remove:
    jsr hangup
    php
    sei
    ldx #LAST
@next:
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
    bpl @next
    plp
    ldx #<t_off
    ldy #>t_off
    jmp print
t_on:   .byte 13,"NETZLAUFWERK ",.sprintf("%d",DEV)," AN - SYS2819 BEENDET",13,0
t_off:  .byte 13,"NETZLAUFWERK AUS",13,0
t_load: .byte 13,"LOADING",0
t_verify: .byte 13,"VERIFYING",0

; Returns A = 0 if the call is done, 1 if the kernal has to go on.
enter:
    cld
    ldx #3
:   lda cnt,x
    sta zp,x
    dex
    bpl :-
    tsx
    stx frame
    ldx fn
    jsr dispatch
leave:
    ldx #3
:   ldy zp,x
    sty cnt,x
    dex
    bpl :-
    tax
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
; Something went wrong with the line. Never returns to where it was called.
broken:
    lda #1              ; REMOTE128 must not find this connection open
    sta _link_patience
    jsr goodbye
    lda #4
    sta _link_patience
    lda ST
    ora #$80
    sta ST
    ldx frame
    txs
    lda fn
    cmp #F_CLOSE
    beq @closed
    cmp #F_CLRCH
    beq @pass
    cmp #F_CLALL
    beq @pass
    lda #5              ; device not present
    jsr fail
    jmp leave
@pass:
    jsr again
    jmp leave
@closed:
    jsr unlist
    jsr fine
    jmp leave

; ---------------------------------------------------------------- connection
connect:
    lda busy
    beq :+
    rts
:   jsr _link_take
    lda #3
    sta tries
@try:
    lda #1
    sta _link_patience
    lda #0
    sta _link_n
    sta _link_n+1
    lda #2              ; INFO
    jsr _link_call
    ldx #4
    stx _link_patience
    cmp #0
    beq @there
    ldx #8              ; about two seconds
    ldy #0
    lda #0
:   sec
:   sbc #1
    bne :-
    dey
    bne :--
    dex
    bne :--
    jsr _link_hang
    jsr _link_restart
    dec tries
    bne @try
    beq @no
@there:
    lda _link_data+3    ; WiFi
    beq @no
    ldx #5
:   lda host,x
    sta _link_data,x
    dex
    bpl :-
    lda #6
    sta _link_n
    lda #0
    sta _link_n+1
    lda #5              ; OPEN
    jsr _link_call
    bne @no
    inc busy
    sta avail
    sta avail+1
    sta used
    ldx #7
:   lda token,x
    sta _link_data,x
    dex
    bpl :-
    lda #8
    jsr transmit
    jsr byte            ; the Mac says 1 if it knows us
    cmp #1
    bne @no
    rts
@no:
    jmp broken
hangup:
    lda busy
    beq gone
goodbye:
    lda #0
    sta _link_n
    sta _link_n+1
    lda #8              ; CLOSE
    jsr _link_call
    lda #0
    sta busy
    sta rlen
    sta rpos
    sta wlen
    lda #$ff
    sta rchan
    jsr _link_give
gone:
    rts
; Gives the line back unless files are open on this drive.
finish:
    ldx LDTND
:   dex
    bmi hangup
    lda FAT,x
    cmp #DEV
    bne :-
    rts
; A = bytes in _link_data
transmit:
    sta _link_n
    lda #0
    sta _link_n+1
    lda #6              ; WRITE
    jsr _link_call
    beq gone
    jmp broken
; Next byte of the answer in A, keeps X
byte:
    lda avail
    ora avail+1
    beq @more
@have:
    ldy used
    inc used
    lda avail
    bne :+
    dec avail+1
:   dec avail
    lda _link_data,y
    rts
@more:
    stx keepx
    lda #0
    sta wait
    sta wait+1
@poll:
    lda #0
    sta _link_n
    sta _link_n+1
    lda #7              ; READ
    jsr _link_call
    bne @lost
    lda _link_size
    sta avail
    lda _link_size+1
    sta avail+1
    ora avail
    bne @got
    inc wait
    bne @poll
    inc wait+1
    lda wait+1
    cmp #16             ; more than ten seconds
    bcc @poll
@lost:
    jmp broken
@got:
    lda #0
    sta used
    ldx keepx
    jmp @have

; A = command, X = channel, then the file name
named_:
    sta _link_data
    stx _link_data+1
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
    cpy #250
    bcs @end
    ldx tmp
    jsr FETCH
    sta _link_data+3,y
    iny
    bne @next
@end:
    sty _link_data+2
    tya
    clc
    adc #3
    jsr transmit
    jmp byte            ; the answer starts with a status

; Sends what BSOUT has collected.
flush:
    lda wlen
    beq @none
    lda busy
    beq @lost
    jsr settle
    ldx #0
:   lda wbuf,x
    sta _link_data+3,x
    inx
    cpx wlen
    bne :-
    lda #'W'
    sta _link_data
    lda wchan
    sta _link_data+1
    stx _link_data+2
    lda #0
    sta wlen
    txa
    clc
    adc #3
    jsr transmit
    jsr byte
@none:
    rts
@lost:
    jmp broken
; The Mac takes back what was read ahead, for another channel or a command.
settle:
    lda rlen
    sec
    sbc rpos
    beq @clear
    sta _link_data+2
    lda #'U'
    sta _link_data
    lda rchan
    sta _link_data+1
    lda #3
    jsr transmit
    jsr byte
@clear:
    lda #0
    sta rlen
    sta rpos
    sta reof
    lda #$ff
    sta rchan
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
    cmp #DEV
    bne @none
    clc
    rts
@none:
    sec
    rts
n_open:
    lda LA
    beq :+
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
    jsr connect
    jsr flush
    jsr settle
    lda SA
    and #15
    tax
    lda #'O'
    jsr named_          ; problems show up in the error channel, as with a drive
    ldx LDTND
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
    bcc :+
    jmp again
:   stx index
    lda busy
    beq @only
    jsr flush
    jsr settle
    ldx index
    lda SAT,x
    and #15
    sta _link_data+1
    lda #'C'
    sta _link_data
    lda #0
    sta _link_data+2
    lda #3
    jsr transmit
    jsr byte
@only:
    jsr unlist
    jsr finish
    jmp fine
unlist:                 ; the last entry moves into the gap
    dec LDTND
    ldy LDTND
    ldx index
    lda LAT,y
    sta LAT,x
    lda FAT,y
    sta FAT,x
    lda SAT,y
    sta SAT,x
    rts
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
    tax
    lda #0
    sta ST
    clc
@no:
    rts
n_chkin:
    jsr select
    bcc :+
    jmp again
:   stx inch
    jsr flush
    lda #DEV
    sta DFLTN
    jmp fine
n_chkout:
    jsr select
    bcc :+
    jmp again
:   txa
    pha
    jsr flush
    pla
    sta wchan
    lda #DEV
    sta DFLTO
    jmp fine
n_clrch:
    lda DFLTN
    cmp #DEV
    bne :+
    lda #0
    sta DFLTN
:   lda DFLTO
    cmp #DEV
    bne :+
    lda #3
    sta DFLTO
    jsr flush
:   jmp again
n_clall:                ; RUN, NEW and CLR come here, too
    ldx DFLTO
    lda #0
    sta DFLTN
    lda #3
    sta DFLTO
    cpx #DEV
    bne :+
    jsr flush
:   jsr hangup
    jmp again
n_basin:
    lda inch
    cmp rchan
    beq :+
    jsr settle
    lda inch
    sta rchan
:   lda rpos
    cmp rlen
    bne @have
    lda reof
    bne @over
    lda busy
    beq @lost
    lda #'R'
    sta _link_data
    lda rchan
    sta _link_data+1
    lda #0
    sta _link_data+2
    sta rpos
    lda #3
    jsr transmit
    jsr byte            ; count, end mark, data
    sta rlen
    jsr byte
    sta reof
    ldx #0
@copy:
    cpx rlen
    beq @copied
    jsr byte
    sta rbuf,x
    inx
    bne @copy
@copied:
    lda rlen
    bne @have
    inc reof
@over:
    lda #$42
    sta ST
    lda #13
    sta r_a
    jmp fine
@lost:
    jmp broken
@have:
    ldx rpos
    lda rbuf,x
    sta r_a
    inx
    stx rpos
    cpx rlen
    bne :+
    lda reof
    beq :+
    lda #$40
    sta ST
:   jmp fine
n_bsout:
    ldx wlen
    lda r_a
    sta wbuf,x
    inx
    stx wlen
    cpx #250
    bcc :+
    jsr flush
:   jmp fine

needname:
    lda #0
    sta ST
    lda FNLEN
    bne :+
    pla
    pla
    lda #8
    jmp fail
:   jsr connect
    jsr flush
    jmp settle
n_load:
    lda r_a
    sta VERCK
    jsr needname
    lda #'L'
    ldx #0
    jsr named_
    tax
    beq :+
    jsr finish
    lda #4              ; file not found
    jmp fail
:   jsr byte            ; size without the load address
    sta size
    jsr byte
    sta size+1
    jsr byte
    sta size+2
    jsr byte
    sta ptr
    jsr byte
    sta ptr+1
    lda SA
    bne :+
    lda MEMUSS
    sta ptr
    lda MEMUSS+1
    sta ptr+1
:   lda BA
    and #15
    tax
    lda banks,x
    sta tmp
    lda ptr
    clc
    adc size
    sta EAL
    lda ptr+1
    adc size+1
    sta EAL+1
    lda size+2
    adc #0
    bne @long           ; beyond $FFFF
    lda VERCK
    bne @fits
    bit tmp             ; banks 1 and 3 do not reach this program
    bvs @fits
    lda EAL+1
    cmp #$f0
    bcc @fits
    bne @long
    lda EAL
    beq @fits
@long:
    jsr hangup
    lda #$10            ; out of memory
    jmp fail
@fits:
    bit MSGFLG
    bpl :+
    lda ptr
    pha
    lda ptr+1
    pha
    ldx #<t_load
    ldy #>t_load
    lda VERCK
    beq @text
    ldx #<t_verify
    ldy #>t_verify
@text:
    jsr print
    pla
    sta ptr+1
    pla
    sta ptr
:   lda #ptr
    sta STASHP
    sta FETCHP
@next:
    lda size
    ora size+1
    beq @done
    jsr byte
    ldy #0
    ldx VERCK
    bne @verify
    ldx tmp
    cpx #$3f
    bne @slow
    ldx ptr+1
    cpx #$d0
    bcc @quick
    cpx #$e0
    bcc @slow
@quick:
    sta (ptr),y
@stored:
    inc ptr
    bne :+
    inc ptr+1
:   lda size
    bne :+
    dec size+1
:   dec size
    jmp @next
@slow:
    ldx tmp
    jsr STASH
    jmp @stored
@verify:
    sta count
    ldx tmp
    jsr FETCH
    cmp count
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
    jsr finish
    jmp fine
n_save:
    jsr needname
    ldx #1
    lda #'O'
    jsr named_
    pha
    lda STAL
    sta ptr
    lda STAL+1
    sta ptr+1
    lda BA
    and #15
    tax
    lda banks,x
    sta tmp
    lda #1
    sta wchan
    pla
    bne @done           ; the error channel tells why
    lda ptr
    ldx ptr+1
    sta wbuf
    stx wbuf+1
    lda #2
    sta wlen
@next:
    lda ptr
    cmp EAL
    lda ptr+1
    sbc EAL+1
    bcs @last
    lda #ptr
    sta FETCHP
    ldy #0
    ldx tmp
    jsr FETCH
    ldx wlen
    sta wbuf,x
    inx
    stx wlen
    cpx #250
    bcc :+
    jsr flush
:   inc ptr
    bne @next
    inc ptr+1
    bne @next
@last:
    jsr flush
@done:
    lda #'C'
    sta _link_data
    lda #1
    sta _link_data+1
    lda #0
    sta _link_data+2
    lda #3
    jsr transmit
    jsr byte
    jsr finish
    jmp fine

.segment "BSS"
zp:     .res 4
frame:  .res 1
tries:  .res 1
avail:  .res 2
used:   .res 1
wait:   .res 2
keepx:  .res 1
tmp:    .res 1
index:  .res 1
count:  .res 1
size:   .res 3
inch:   .res 1
rchan:  .res 1
rpos:   .res 1
rlen:   .res 1
reof:   .res 1
wchan:  .res 1
wlen:   .res 1
rbuf:   .res 256
wbuf:   .res 256
.assert * <= $ff00, lderror, "zu lang"
