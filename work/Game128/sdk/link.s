; Packets through the KFF2 registers for GAME128: the network commands of FujiNet (fuji_call) and
; our own Link128 frames (link_call, Link14 wire.h) for ESP firmware before 1.9 and for encryption.
; Both have the same framing. FujiNet has a shorter header without a sequence number:
; device, command, length (2), checksum, descriptor. The answer is command 6 or 21.
; Grown out of Net128/src/link.s. One request at a time, always answered.
; With -DVICE a Turbo232 at $DE00 and an NMI ring buffer stand in for the KFF2.
.setcpu "6502"
.export _link_hang, _link_take, _link_give, _link_call, _link_restart
.export _fuji_call, _fuji_dev, _fuji_form
.export _link_data, _link_size, _link_n, _link_patience
IIRQ  = $0314
KIRQ  = $fa65           ; the kernal's own handler
p     = $fa             ; $FA-$FE are free for programs, REMOTE128 saves what it uses
ACK       = 6
NAK       = 21
ERR_NAK   = 1
ERR_FRAME = 6
ERR_TIME  = 7
.ifdef VICE
DATA  = $de00
.else
ID    = $de08
STAT  = $de09
DATA  = $de0a
.endif

.segment "BSS"
_link_data:     .res 256        ; payload in both directions
_link_n:        .res 2          ; bytes to send, 0 to 256
_link_size:     .res 2          ; bytes received
hdr:            .res 8
total:          .res 2
got:            .res 2
sum:            .res 1
rsum:           .res 1
seq:            .res 1
op:             .res 1
sp:             .res 1
speed:          .res 1
rest:           .res 1
own:            .res 1          ; 1 = Link128 frame, 0 = FujiNet
dev:            .res 1
form:           .res 1          ; byte 5: descriptor of the parameters at the start of link_data
t:              .res 3
oldirq:         .res 2
taken:          .res 1
.ifdef VICE
oldnmi:         .res 2
head:           .res 1
tail:           .res 1
ring:           .res 256
.endif

.segment "DATA"
_fuji_dev:      .byte $71       ; network device, $70 is the FujiNet itself
_fuji_form:     .byte 0         ; 0 no parameters, 2 two bytes, 5 one word
_link_patience: .byte 4         ; in units of about 2 seconds, OPEN alone may take three

.segment "CODE"
; REMOTE128 uses the same registers from the interrupt. While its vector points into
; $1300-$1BFF it is taken out of the chain and put back later. It then finds its old
; connection closed and dials again within a few seconds.
.proc _link_take
    lda taken
    bne done
    inc taken
    php
    sei
    lda IIRQ
    sta oldirq
    lda IIRQ+1
    sta oldirq+1
    cmp #$13
    bcc :+
    cmp #$1c
    bcs :+
    lda #<KIRQ
    sta IIRQ
    lda #>KIRQ
    sta IIRQ+1
:
.ifdef VICE
    lda $0318
    sta oldnmi
    lda $0319
    sta oldnmi+1
    lda #<nmi
    sta $0318
    lda #>nmi
    sta $0319
.endif
    plp
done:
    jmp _link_restart
.endproc

; Empties the receive buffer and leaves the registers active.
.proc _link_restart
.ifdef VICE
    lda #$09
    sta $de02
    lda #$1f
    sta $de03
    lda DATA
    ldx #0
    jsr pause
    lda head
    sta tail
.else
    lda #0
    sta ID              ; the KFF2 goes back to 115200 baud with this
    ldx #0
    jsr pause
    lda #$54
    sta ID
.endif
    rts
pause:
    ldy #0
:   dey
    bne :-
    inx
    cpx #8
    bne :-
    rts
.endproc

.proc _link_give
    lda taken
    beq done
    lda #0
    sta taken
    php
    sei
    lda oldirq
    sta IIRQ
    lda oldirq+1
    sta IIRQ+1
.ifdef VICE
    lda oldnmi
    sta $0318
    lda oldnmi+1
    sta $0319
.endif
    plp
done:
    rts
.endproc

.ifdef VICE
nmi:
    cld
    lda #$0e            ; the ring lies above $4000
    sta $ff00
    lda $de01
    and #8
    beq :+
    ldx head
    lda DATA
    sta ring,x
    inc head
:   jmp $ff33
.segment "CODE"
.endif

; A = operation. Returns 0 or the error of the ESP (wire.h), 6 frame, 7 timeout.
.proc _link_call
    ldx #$e7
    stx dev
    ldx #0
    stx form
    inx
both:
    stx own
    sta op
    tsx
    stx sp
    lda $d030           ; the cartridge port runs at 1 MHz
    sta speed
    and #$fe
    sta $d030
    lda #0
    sta t
    sta t+1
    sta t+2
    inc seq
    lda own             ; carry is clear
    clc
    adc #6
    adc _link_n
    sta total
    lda _link_n+1
    adc #0
    sta total+1
    lda dev             ; sum with the carry added back in
    clc
    adc op
    adc #0
    adc total
    adc #0
    adc total+1
    adc #0
    adc form
    adc #0
    ldx own
    beq :+
    adc seq
    adc #0
:   sta sum
    jsr each
    bcs @summed         ; nothing to send
    ldy #0
:   lda _link_data,y
    adc sum             ; carry is clear on entry
    adc #0
    sta sum
    clc
    iny
    cpy _link_n
    bne :-
@summed:
    lda #$c0
    jsr raw
    lda own
    beq :+              ; FujiNet would take the second one for the end
    lda #$c0            ; also ends a frame that REMOTE128 has left unfinished
    jsr raw
:   lda dev
    jsr put
    lda op
    jsr put
    lda total
    jsr put
    lda total+1
    jsr put
    lda sum
    jsr put
    lda form
    jsr put
    lda own
    beq :+
    lda seq
    jsr put
:   jsr each
    bcs @sent
    ldy #0
:   lda _link_data,y
    jsr put
    iny
    cpy _link_n
    bne :-
@sent:
    lda #$c0
    jsr raw

    lda #0
    sta t
    sta t+1
    sta t+2
@hunt:
    jsr get
    cmp #$c0
    bne @hunt
@frame:
    ldy #0
    sty rsum
@head:
    jsr getu
    bcs @frame          ; $C0 again, a new start
    sta hdr,y
    cpy #4
    beq :+
    jsr add
:   iny
    cpy #6
    bne @head
    lda hdr
    cmp dev
    bne @again
    lda own
    beq @fuji
@own:
    jsr getu
    bcs @frame
    sta hdr,y
    jsr add
    iny
    cpy #8
    bne @own
    lda hdr+1
    cmp op
    bne @again
    lda hdr+6
    cmp seq
    bne @again
    beq @size
@again:
    jmp @hunt
@start:
    jmp @frame
@fuji:
    lda hdr+1
    cmp #ACK
    beq @ack
    cmp #NAK
    bne @again
    lda #ERR_NAK
    bne :+
@ack:
    lda #0
:   sta hdr+7
@size:
    sty rest
    lda hdr+2           ; without the header, 6 or 8 bytes
    sec
    sbc rest
    sta _link_size
    lda hdr+3
    sbc #0
    sta _link_size+1
    beq @some
    cmp #1
    bne @again
    lda _link_size
    bne @again          ; more than 256
@some:
    lda _link_size
    ora _link_size+1
    beq @end
    ldy #0
@body:
    jsr getu
    bcs @start
    sta _link_data,y
    jsr add
    iny
    cpy _link_size
    bne @body
@end:
    jsr getu
    bcc @bad
    lda rsum
    cmp hdr+4
    bne @bad
    lda hdr+7
    jmp leave
@bad:
    lda #ERR_FRAME
    jmp leave

hang:                   ; clears the command line of the text modem in the ESP
    sta speed
    and #$fe
    sta $d030
    lda #0
    sta t
    sta t+1
    sta t+2
    lda #29
    jsr raw
    lda #0
    jmp leave
each:                   ; carry set if there is no payload
    lda _link_n
    ora _link_n+1
    cmp #1
    lda #0
    rol a
    eor #1
    lsr a
    rts
add:
    clc
    adc rsum
    adc #0
    sta rsum
    rts
put:
    cmp #$c0
    beq @c0
    cmp #$db
    bne raw
    jsr raw
    lda #$dd
    bne raw
@c0:
    lda #$db
    jsr raw
    lda #$dc
raw:
    pha
    ldx #0
:
.ifdef VICE
    lda $de01
    and #$10
    bne :+
.else
    bit STAT
    bvs :+
.endif
    jsr late
    jmp :-
:   pla
    sta DATA
    rts
getu:                   ; carry set for a $C0 that ends or starts a frame
    jsr get
    cmp #$c0
    beq @end            ; carry is set
    cmp #$db
    bne @ok
    jsr get
    cmp #$dc
    bne :+
    lda #$c0
    clc
    rts
:   lda #$db
@ok:
    clc
@end:
    rts
get:
.ifdef VICE
    ldx tail
    cpx head
    beq @none
    lda ring,x
    inc tail
    rts
.else
    lda STAT
    lsr a
    bcs lost
    and #$40
    beq @none
    lda DATA
    rts
.endif
@none:
    jsr late
    jmp get
late:
    inc t
    bne :+
    inc t+1
    bne :+
    inc t+2
    pha
    lda t+2
    cmp _link_patience
    pla
    bcs @out
:   rts
@out:
    lda #ERR_TIME
    bne leave
lost:
    jsr _link_restart
    lda #ERR_FRAME
leave:
    ldx sp
    txs
    pha
    lda speed
    sta $d030
    pla
    ldx #0
    cmp #0
    rts
.endproc
; A = command for _fuji_dev, parameters and data in link_data. Returns 0, 1 refused, 6 frame, 7 timeout.
.proc _fuji_call
.ifdef VICE
    ldx head            ; whatever is left of an answer that came too late
    stx tail
.else
:   bit STAT
    bpl :+
    ldx DATA
    jmp :-
:
.endif
    ldx _fuji_dev
    stx dev
    ldx _fuji_form
    stx form
    ldx #0
    jmp _link_call::both
.endproc
.proc _link_hang
    tsx
    stx sp
    lda $d030
    jmp _link_call::hang
.endproc
