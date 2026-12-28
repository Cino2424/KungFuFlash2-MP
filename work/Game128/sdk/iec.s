; The network commands of FujiNet over the serial bus of the drives, for a real FujiNet on a C64 or C128.
; Same contract as fuji_call in link.s: command in A, parameters and data in link_data, device in _fuji_dev.
; Only KERNAL calls. The network is device 16, the FujiNet itself 30, everything goes over channel 15:
; one transmission with 1 (nothing follows) or 2 and the command, one with parameters and data, then
; the answer, 0 (good) or 1 followed by the data. WRITE has no length in front here.
.setcpu "6502"
.export _iec_call
.import _link_data, _link_n, _link_size, _fuji_dev
.ifdef IECSIM
.import SIM_SECOND, SIM_TKSA, SIM_ACPTR, SIM_CIOUT, SIM_UNTLK, SIM_UNLSN, SIM_LISTEN, SIM_TALK      ; tests/iecsim.s
SECOND = SIM_SECOND
TKSA   = SIM_TKSA
ACPTR  = SIM_ACPTR
CIOUT  = SIM_CIOUT
UNTLK  = SIM_UNTLK
UNLSN  = SIM_UNLSN
LISTEN = SIM_LISTEN
TALK   = SIM_TALK
.else
SECOND = $ff93
TKSA   = $ff96
ACPTR  = $ffa5
CIOUT  = $ffa8
UNTLK  = $ffab
UNLSN  = $ffae
LISTEN = $ffb1
TALK   = $ffb4
.endif
ST     = $90
.segment "BSS"
op:     .res 1
dev:    .res 1
i:      .res 1
code:   .res 1
.segment "CODE"
; Returns 0, 1 refused, 6 answer too long, 7 no such device or no answer.
.proc _iec_call
    sta op
    lda #0
    sta _link_size
    sta _link_size+1
    ldx #16
    lda _fuji_dev
    cmp #$70
    bne :+
    ldx #30
:   stx dev
    jsr listen
    bmi far
    ldx #1
    lda _link_n
    ora _link_n+1
    beq :+
    inx
:   txa
    jsr CIOUT
    lda op
    jsr CIOUT
    jsr UNLSN
    lda ST
    bne far
    lda _link_n
    ora _link_n+1
    beq answer
    bne data
far:
    jmp fail
data:
    jsr listen
    bmi far
    lda #0
    sta i
:   ldy i
    lda _link_data,y
    jsr CIOUT
    inc i
    lda i
    cmp _link_n         ; 256 is 0 here
    bne :-
    jsr UNLSN
    lda ST
    bne far
answer:                 ; the FujiNet lets the bus wait while it works
    lda dev
    jsr TALK
    lda #$6f
    jsr TKSA
    bit ST
    bmi fail
    jsr ACPTR
    sta code
    lda ST
    and #$82
    bne fail
more:
    bit ST              ; $40: that was the last one
    bvs done
    jsr ACPTR
    tax
    lda ST
    and #$82
    bne fail
    lda _link_size+1
    bne :+
    txa
    ldy _link_size
    sta _link_data,y
:   inc _link_size
    bne more
    inc _link_size+1
    bne more
fail:
    jsr UNTLK
    jsr UNLSN
    lda #7
    bne out
done:
    jsr UNTLK
    lda code
    beq :+
    lda #1
    bne out
:   lda _link_size+1
    beq out
    lda _link_size
    ora _link_size+1
    cmp #1              ; exactly 256 is allowed
    beq :+
    lda #6
    bne out
:   lda #0
out:
    ldx #0
    rts
listen:                 ; N set: nobody there
    lda #0
    sta ST
    lda dev
    jsr LISTEN
    lda #$6f
    jsr SECOND
    bit ST
    rts
.endproc
