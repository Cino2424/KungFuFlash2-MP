; REMOTE128: resident screen, keyboard and memory service for the C128.
; Lives at $1300 in bank 0, below BASIC text, and runs from the system IRQ.
; SYS 4864 installs or reconnects, SYS 4867 removes.
; Talks to the ESP32 with Link128 frames (wire.h) through the T80 registers.
.setcpu "6502"
.include "config.inc"

VERSION = 1
IIRQ    = $0314
IBRK    = $0316
ISTOP   = $0328
SYSVEC  = $0a00
IRQEND  = $ff33
PRIMM   = $ff7d
MMU     = $ff00
TX      = $0c00         ; RS-232 buffers, unused without device 2
RX      = $0d00
COPY    = $03e4         ; 11 free bytes in common RAM
ptr     = $fa           ; saved and restored in every tick
h1      = $fc
h2      = $fd
; Scratch for one tick. The Mac never sends a command that reaches this far, turbo.s neither.
row     = RX+247
width   = RX+248
stop    = RX+249
start   = RX+250
value   = RX+251
literal = RX+252
patience = RX+253
passes  = RX+254        ; how often idle may still go on in this tick

OP_OPEN  = 5
OP_WRITE = 6
OP_READ  = 7

.ifdef VICE             ; test only: Turbo232 at $DE00, NMI and a ring buffer
DATA    = $de00         ; stand in for the KFF2 registers and their FIFO
RING    = $0b00
.else
ID      = $de08
STAT    = $de09
DATA    = $de0a
.endif

.segment "LOADADDR"
    .word $1300
.segment "CODE"
    jmp install
    jmp remove
    .byte "R128",VERSION
host:   .byte HOST
port:   .word PORT
token:  .byte TOKEN

; ---------------------------------------------------------------- install
install:
.ifndef VICE
    lda ID              ; without the T80 registers nothing could be sent
    cmp #$54
    beq :+
    jsr PRIMM
    .byte 13,"KFF2 NICHT IM T80-MODUS, F6 DRUECKEN",13,0
    rts
:
.endif
    php
    sei
    jsr hookup
    jsr drop
    lda #1
    sta delay
    sta scanmask
    plp
    jsr PRIMM
    .byte 13,"REMOTE128 AKTIV - SYS4867 BEENDET",13,0
    rts
remove:
    php
    sei
    ldx #6
@next:
    jsr ours
    bne @skip
    lda old,x
    sta (ptr),y
    iny
    lda old+1,x
    sta (ptr),y
@skip:
    dex
    dex
    bpl @next
    jsr off
    plp
    jsr PRIMM
    .byte 13,"REMOTE128 AUS",13,0
    rts
; X = index of a vector. Z set if it already points to us. ptr = vector, Y = 0.
ours:
    lda where,x
    sta ptr
    lda where+1,x
    sta ptr+1
    ldy #1
    lda (ptr),y
    cmp mine+1,x
    bne @no
    dey
    lda (ptr),y
    cmp mine,x
@no:
    php
    ldy #0
    plp
    rts
hookup:
    ldx #6
@next:
    jsr ours
    beq @skip
    lda (ptr),y
    sta old,x
    lda mine,x
    sta (ptr),y
    iny
    lda (ptr),y
    sta old+1,x
    lda mine+1,x
    sta (ptr),y
@skip:
    dex
    dex
    bpl @next
    ldx #10
@copy:
    lda copier,x
    sta COPY,x
    dex
    bpl @copy
.ifdef VICE
    lda #<nmi
    sta $0318
    lda #>nmi
    sta $0319
    lda $de01
    lda DATA
.endif
    rts
.ifdef VICE
nmi:
    cld
    lda $de01
    and #8
    beq :+
    ldx head
    lda DATA
    sta RING,x
    inc head
:   jmp IRQEND
head:   .byte 0
tail:   .byte 0
.endif
where:  .word IIRQ,IBRK,ISTOP,SYSVEC
mine:   .word tick,trap,stopkey,warm
; X = MMU configuration, (ptr),y. Opcode at COPY+3 is $B1 or $91.
copier:
    stx MMU
    lda (ptr),y
    ldx #0
    stx MMU
    rts

; STOP/RESTORE resets the RAM vectors, then continues through $0A00.
warm:
    php
    sei
    lda ptr
    pha
    lda ptr+1
    pha
    jsr hookup
    pla
    sta ptr+1
    pla
    sta ptr
    plp
    jmp (old+6)
stopkey:
    lda stopflag
    beq :+
    lda #0
    sta stopflag
    lda #$7f
    sta $91
:   jmp (old+4)
; BRK in RAM: hold the program, keep serving the Mac until GO.
trap:
    cld
    lda #1
hold:
    sta stopped         ; 1 BRK, 2 PAUSE
    tsx
    stx bframe
    lda #0
    sta resume
    cli
:   lda resume
    beq :-
    sei
    lda #0
    sta stopped
    jmp IRQEND

; ------------------------------------------------------------------- tick
; Stack on entry: MMU, Y, X, A, P, PCL, PCH at $0101+SP.
tick:
    cld
    tsx
    stx frame
    ldx #3
:   lda ptr,x
    pha
    dex
    bpl :-
    lda $d030
    pha
    and #$fe
    sta $d030
    jsr service
    pla
    sta $d030
    ldx #0
:   pla
    sta ptr,x
    inx
    cpx #4
    bne :-
    lda stopflag        ; a STOP nobody asked for expires after a second
    beq :+
    dec stopflag
:   lda pause
    beq :+
    lda #0
    sta pause
    lda #2              ; same stack layout as BRK
    bne hold
:   jmp (old)

service:
.ifndef VICE
    lda ID
    cmp #$54
    bne quit
.endif
    ldy #2
    sty passes
    lda phase
    beq idle
    inc age
    beq bad
    cmp #1
    bne :+
    lda #80
    jmp send
:   jmp recv
bad:
    jmp drop
quit:
    rts

idle:
    lda linked
    bne @linked
    dec delay
    bne quit
    jsr on
    ldx #5
:   lda host,x
    sta TX+7,x
    dex
    bpl :-
    ldy #6
    lda #OP_OPEN
    jmp begin
@linked:
    dec passes
    bmi quit
    lda paired
    beq @poll
    lda scanmask
    beq @poll
    lda turn            ; poll after two rows, so commands get through
    cmp #2
    bcs @poll
    jsr scan
    bcs @row
@poll:
    ldy #0
    sty turn
    lda #OP_READ
    bne begin
@row:
    inc turn
    lda #OP_WRITE

; A = request, Y = payload bytes already at TX+7.
begin:
    jsr prepare
    lda #20             ; less than in a tick of its own, a row was read before
    bne send
prepare:
    sta TX+1
    tya
    clc
    adc #7
    sta txlen
    sta TX+2
    lda #$e7
    sta TX
    lda #0
    sta TX+3
    sta TX+4
    sta TX+5
    sta txpos
    sta txdone
    sta age
    inc seq
    ldx seq
    stx TX+6
    ldy txlen
    clc
:   adc TX-1,y
    dey
    bne :-
    adc #0
    adc #0
    sta TX+4
    lda #$c0
    sta txesc
    lda #1
    sta phase
    lda linked          ; 29 hangs up the text modem. Leftovers there, such as noise
    bne :+              ; at power on, would keep the ESP from seeing our frames.
    inc hangup
:   rts
send:
    sta budget
@next:
    ldx #40
@wait:
.ifdef VICE
    lda $de01
    and #$10
    bne @ready
.else
    bit STAT
    bvs @ready
.endif
    dex
    bne @wait
    rts
@ready:
    jsr nextbyte
    sta DATA
    lda txdone
    bne @done
    dec budget
    bne @next
    rts
@done:
    lda #2
    sta phase
    lda #0
    sta active
    sta age
    lda hot             ; for a second after a key wait for the answer to a poll
    beq :+
    dec hot
    lda TX+1
    lsr a
    bcc :+              ; OP_WRITE
    lda #200
    bne wait
:   rts
; Give up the connection and try again after about three seconds.
drop:
    jsr off
    lda #0
    sta phase
    sta linked
    sta paired
    sta have
    lda #180
    sta delay
    rts

.ifdef VICE
off:
    rts
on: lda head
    sta tail
    lda #$09
    sta $de02
    lda #$1f            ; 38400 baud, leaves time for one NMI per byte
    sta $de03
    lda DATA
    rts
.else
off:
    lda #0
    sta ID
    rts
on: lda #$54
    sta ID
    rts
.endif

nextbyte:
    lda hangup
    beq :+
    ldx #0
    stx hangup
    lda #29
    rts
:   lda txesc
    beq :+
    ldx #0
    stx txesc
    rts
:   ldy txpos
    cpy txlen
    beq @end
    inc txpos
    lda TX,y
    cmp #$c0
    beq @c0
    cmp #$db
    bne @out
    ldx #$dd
    bne @esc
@c0:
    ldx #$dc
@esc:
    stx txesc
    lda #$db
@out:
    rts
@end:
    inc txdone
    lda #$c0
    rts

recv:
    lda #1
wait:
    sta patience
    lda #80
    sta budget
@next:
.ifdef VICE
    ldx tail
    cpx head
    beq @none
    lda RING,x
    inc tail
.else
    lda STAT
    lsr a
    bcs @bad
    and #$40
    beq @none
    lda DATA
.endif
    jsr push
    bcc :+
    jmp frameend
:
    dec budget
    bne @next
    rts
@none:
    dec patience
    bne @next
    rts
@bad:
    jmp drop
; SLIP decoder. Header to hdr, payload to RX+have. Carry set at the end.
push:
    cmp #$c0
    bne @data
    lda active
    beq @start
    lda rxn
    beq @start
    sec
    rts
@start:
    lda #0
    sta rxn
    sta rxesc
    sta sum
    lda #1
    sta active
    clc
    rts
@data:
    ldx active
    beq @skip
    ldx rxesc
    bne @unesc
    cmp #$db
    bne @store
    inc rxesc
@skip:
    clc
    rts
@unesc:
    ldx #0
    stx rxesc
    cmp #$dc
    bne :+
    lda #$c0
    bne @store
:   lda #$db
@store:
    ldy rxn
    cpy #$ff
    beq @skip           ; too long, the length check fails later
    inc rxn
    cpy #4
    beq @head
    pha
    clc
    adc sum
    adc #0
    sta sum
    pla
    cpy #8
    bcs @body
@head:
    sta hdr,y
    clc
    rts
@body:
    pha
    tya
    sbc #8              ; carry is set
    clc
    adc have
    tay
    pla
    bcs :+              ; beyond the page: drop, noticed through have
    sta RX,y
:   clc
    rts

frameend:
    lda #0
    sta phase
    lda rxn
    cmp #8
    bcc @bad
    cmp hdr+2
    bne @bad
    lda hdr
    cmp #$e7
    bne @bad
    lda hdr+1
    cmp TX+1
    bne @bad
    lda hdr+4
    cmp sum
    bne @bad
    lda hdr+6
    cmp seq
    bne @bad
    lda hdr+3
    ora hdr+7
    bne @bad
    lda hdr+1
    cmp #OP_OPEN
    beq @open
    cmp #OP_READ
    beq @read
@idle:
    jmp idle
@bad:
    jmp drop
@open:
    lda #1
    sta linked
    lda #25
    sta force
    lda #0
    sta have
    beq @idle
@read:
    lda rxn
    sec
    sbc #8
    clc
    adc have
    bcs @bad
    sta have
    ldx paired
    beq @pair
    cmp #2
    bcc @idle
    sbc #2
    cmp RX+1
    bcc @idle
    bne @bad
    jmp execute
@pair:
    cmp #8
    bcc @idle
    bne @bad
    ldx #7
:   lda RX,x
    cmp token,x
    bne @bad
    dex
    bpl :-
    inc paired
    lda #1
    sta RX
    lda #0
    sta RX+1

; ---------------------------------------------------------------- commands
; RX: op, length, data. Reply: op, length, data. Unknown or wrong: op 127.
execute:
    lda #0
    sta have
    lda RX
    beq refuse
    cmp #10
    bcs refuse
    asl a
    tax
    lda table-1,x
    pha
    lda table-2,x
    pha
    rts
table:  .word info-1,peek-1,poke-1,keys-1,break-1,regs-1,setscan-1,go-1,halt-1
refuse:
    lda #127
    sta RX
    ldy #0
; Y = number of data bytes at TX+9.
answer:
    lda RX
    sta TX+7
    sty TX+8
    iny
    iny
    lda #OP_WRITE
    jmp begin

info:
    lda #VERSION
    sta TX+9
    lda stopped
    sta TX+10
    lda $d7
    sta TX+11
    lda $eb
    sta TX+12
    lda $ec
    sta TX+13
    lda $d0
    sta TX+14
    ldy #6
    jmp answer
break:
    lda #60
    sta stopflag
    ldy #0
    jmp answer
halt:
    lda stopped
    bne toolate
    inc pause
    ldy #0
    jmp answer
toolate:
    jmp refuse
setscan:
    lda RX+1
    beq refuse
    lda RX+2
    sta scanmask
    lda #25
    sta force
    ldy #0
    jmp answer
go:
    lda stopped
    beq refuse
    sta resume
    ldy #0
    jmp answer
regs:                   ; stopped, SP, then MMU Y X A P PCL PCH
    ldx frame
    lda stopped
    sta TX+9
    beq :+
    ldx bframe
:   stx TX+10
    ldy #0
:   lda $0101,x
    sta TX+11,y
    inx
    iny
    cpy #7
    bne :-
    ldy #9
    jmp answer
; lo, hi, MMU, count
peek:
    lda RX+1
    cmp #4
    bne @refuse
    ldy RX+5
    beq @refuse
    cpy #232
    bcc :+
@refuse:
    jmp refuse
:
    jsr target
    ldy #0
:   ldx RX+4
    jsr COPY
    sta TX+9,y
    iny
    cpy RX+5
    bne :-
    jmp answer
; lo, hi, MMU, data. Answers with the sum of the bytes read back.
poke:
    lda RX+1
    sec
    sbc #3
    beq :+
    bcs :++
:   jmp refuse
:
    sta count
    jsr target
    lda #$91
    sta COPY+3
    ldy #0
:   lda RX+5,y
    ldx RX+4
    jsr COPY
    iny
    cpy count
    bne :-
    lda #$b1
    sta COPY+3
    lda #0
    sta sum
    tay
:   ldx RX+4
    jsr COPY
    clc
    adc sum
    sta sum
    iny
    cpy count
    bne :-
    lda sum
    sta TX+9
    ldy #1
    jmp answer
target:
    lda RX+2
    sta ptr
    lda RX+3
    sta ptr+1
    rts
keys:
    ldy #0
@next:
    cpy RX+1
    beq @done
    ldx $d0
    cpx #10
    bcs @done
    lda RX+2,y
    sta $034a,x
    inc $d0
    iny
    bne @next
@done:
    sty TX+9
    ldy #1
    sty rowturn         ; the line with the cursor comes next
    dec rowturn
    lda #50
    sta hot
    jmp answer

; ------------------------------------------------------------------ screen
; Reads one row. Carry set and Y = payload length if it has to be sent.
scan:
    lda $d7
    and #$80
    cmp mode
    beq :+
    sta mode
    lda #25
    sta force
:   lda mode
    bpl :+
    jsr vdcfree
    bcc @clean
:   lda force
    bne @walk
    inc rowturn
    lda rowturn
    lsr a
    bcc @walk
    lda $eb             ; every other time the line with the cursor
    cmp #25
    bcc @have
@walk:
    ldx nextrow
    inx
    cpx #25
    bcc :+
    ldx #0
:   stx nextrow
    txa
@have:
    sta row
    lda #0
    sta h1
    sta h2
    bit mode
    bmi :+
    jsr read40
    jmp :++
:   jsr read80
:   ldx row
    lda force
    beq @compare
    dec force
    jmp @send
@compare:
    lda h1
    cmp hash1,x
    bne @send
    lda h2
    cmp hash2,x
    bne @send
@clean:
    clc
    rts
@send:
    lda h1
    sta hash1,x
    lda h2
    sta hash2,x
    lda #1              ; continue below, a scrolling screen changes everywhere
    sta rowturn
    lda #16
    sta TX+7
    stx TX+9
    lda width
    sta TX+10
    ldy #11
    ldx #0
    sta stop
    jsr pack
    lda width
    asl a
    sta stop
    jsr pack
    tya
    sec
    sbc #9
    sta TX+8
    tya
    sbc #7
    tay
    sec
    rts
; line[X..stop) to TX+Y. $80+n: repeat next byte, n: n literal bytes.
pack:
    lda #0
    sta literal
@loop:
    cpx stop
    beq @done
    stx start
    lda line,x
@run:
    inx
    cpx stop
    beq @end
    cmp line,x
    beq @run
@end:
    sta value
    txa
    sec
    sbc start
    cmp #3
    bcc @short
    ora #$80
    sta TX,y
    iny
    lda value
    sta TX,y
    iny
    lda #0
    sta literal
    beq @loop
@short:
    sta count
    lda literal
    bne @more
    sty literal
    sta TX,y
    iny
@more:
    lda value
    sta TX,y
    iny
    stx start
    ldx literal
    inc TX,x
    ldx start
    dec count
    bne @more
    beq @loop
@done:
    rts

read40:
    lda #40
    sta width
    jsr offset
    ora #$04
    sta ptr+1
    ldx #0
    jsr @part
    lda ptr+1
    and #$03
    ora #$d8
    sta ptr+1
@part:
    ldy #0
@next:
    lda (ptr),y
    cpx #40
    bcc :+
    and #15
:   sta line,x
    clc
    adc h1
    sta h1
    adc h2
    sta h2
    inx
    iny
    cpy #40
    bne @next
    rts

; The selected VDC register cannot be read back. Skip this tick if the
; interrupted code has selected one and is about to access $D601.
vdcfree:
    ldx frame
    lda $0101,x
    and #$c0
    bne @busy
    lda $0101,x
    sta count
    lda $0106,x
    sta ptr
    lda $0107,x
    sta ptr+1
    ldy #8
@next:
    ldx count
    jsr COPY
    dey
    bmi @free
    cmp #$d6
    bne @next
    ldx count
    jsr COPY
    cmp #$01
    bne @next
@busy:
    clc
    rts
@free:
    sec
    rts
read80:
    lda #80
    sta width
    ldx #18
    jsr vget
    pha
    inx
    jsr vget
    pha
    ldy #0
    ldx #12
    jsr @part
    ldx #20
    jsr @part
    pla
    ldx #19
    tay
    pla
    dex
    jsr vput
    inx
    tya
    jsr vput
    ldx #31             ; streaming code expects the data register
    stx $d600
    rts
@part:
    jsr vget
    pha
    inx
    jsr vget
    pha
    jsr offset
    asl ptr
    rol ptr+1
    pla
    adc ptr
    sta ptr
    pla
    adc ptr+1
    ldx #18
    jsr vput
    inx
    lda ptr
    jsr vput
    ldx #31
    stx $d600
    ldx #80
@next:
    bit $d600
    bpl @next
    lda $d601
    sta line,y
    clc
    adc h1
    sta h1
    adc h2
    sta h2
    iny
    dex
    bne @next
    rts
vget:
    stx $d600
:   bit $d600
    bpl :-
    lda $d601
    rts
vput:
    stx $d600
:   bit $d600
    bpl :-
    sta $d601
    rts
offset:                 ; ptr = 40 * row, high byte in A, carry clear
    lda #0
    sta ptr+1
    lda row
    asl a
    asl a
    asl a
    sta ptr
    asl a
    rol ptr+1
    asl a
    rol ptr+1
    adc ptr
    sta ptr
    lda #0
    adc ptr+1
    sta ptr+1
    rts

; Part of the file, so that loading gives a defined state.
phase:    .byte 0       ; 0 idle, 1 sending, 2 receiving
linked:   .byte 0
paired:   .byte 0
delay:    .byte 1
stopped:  .byte 0
resume:   .byte 0
stopflag: .byte 0
pause:    .byte 0
scanmask: .byte 1
seq:      .byte 0
mode:     .byte 1
nextrow:  .byte 0
rowturn:  .byte 0
turn:     .byte 0
force:    .byte 25
have:     .byte 0
hangup:   .byte 0
hot:      .byte 0
.bss
old:      .res 8
frame:    .res 1
bframe:   .res 1
age:      .res 1
budget:   .res 1
txlen:    .res 1
txpos:    .res 1
txesc:    .res 1
txdone:   .res 1
active:   .res 1
rxn:      .res 1
rxesc:    .res 1
sum:      .res 1
hdr:      .res 8
count:    .res 1
hash1:    .res 25
hash2:    .res 25
line:     .res 160
