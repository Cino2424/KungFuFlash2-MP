; Fast transfer for whole pages. Not resident: the Mac puts COMMON behind the send
; buffer and sends GET or PUT together with its command, so it runs in the receive
; buffer. Interrupts stay off until the block is through, there are no ticks.
; Entry from execute in remote.s, inside the IRQ. Ends in answer or drop there,
; the Mac fills in both addresses.
;   RX+2 address, RX+4 MMU for bank 0 with I/O visible, RX+5 pages, RX+8 GET or PUT
.setcpu "6502"
RX    = $0d00
TX    = $0c00
ptr   = $fa             ; saved by tick
sum   = $fc             ; of one frame
chk   = $fd             ; of the whole block as it is in memory, depends on the order
MMU   = $ff00
STAT  = $de09
DATA  = $de0a
ANSWER = $fff0          ; replaced by the Mac
DROP   = $fff1
hdr   = TX              ; the send buffer is free while a command runs
wait  = TX+16
ys    = TX+18
sp    = TX+21
pages = RX+5
COMMON = TX+174         ; rows need 173 bytes at most, only a long PEEK gets here

.org COMMON
; X = 0 sends "running now", record 9 without data, and waits for the ESP.
const:                  ; frames that are always the same
    lda wait+1          ; give up here if it is nearly time, never within a frame
    cmp #$f0
    bcs fail
    lda #$c0
:   jsr out
    lda frames,x
    inx
    cmp #$c0
    bne :-
out:
    bit STAT
    bvs :+
    jsr tired
    bne out
:   sta DATA
    rts
raw:
    lda STAT
    bmi :+
    jsr tired
    bne raw
:   lda DATA
    rts
tired:                  ; Z never set on return, gives up after about two seconds
    inc wait
    bne tired-1         ; an RTS
    inc wait+1
    bne tired-1
fail:
    ldx sp
    txs
    lda #0
    sta MMU
    jmp DROP
.ifdef PUT
unesc:
    jsr raw
    cmp #$dd
    lda #$c0
    bcc :+
    lda #$db
:   rts
.endif
.assert * <= TX+256, error, "COMMON too long"
.res TX+256-*

.org RX+8
    tsx
    stx sp
    lda RX+2
    sta ptr
    lda RX+3
    sta ptr+1
    lda RX+4
    sta MMU
    ldx #0
    stx chk
    stx ys
    stx wait
    stx wait+1
    jsr const

.ifdef PUT
    ldy #10             ; the answer to that, what matters is checked below
:   jsr raw
    dey
    bne :-
next:
    ldx #10
    jsr const
    ldy #0
    sty sum
    jsr raw
    cmp #$c0
    bne wrong
head:
    jsr raw
    cmp #$db
    bne :+
    jsr unesc
:   sta hdr,y
    cpy #4
    beq :+
    clc
    adc sum
    adc #0
    sta sum
:   iny
    cpy #8
    bne head
    lda hdr+7           ; status, the connection may be gone
    beq :+
wrong:
    jmp fail
:   lda hdr+2           ; carry is set
    sbc #8
    tax                 ; 0 stands for 256 if the high byte is set
    bne some
    lda hdr+3
    bne some
empty:                  ; nothing from the Mac yet
    dex
    bne empty
    beq end
some:
    ldy ys
byte:
    lda STAT
    bpl hold
    lda DATA
    cmp #$db
    beq esc
store:
    sta (ptr),y
    clc
    adc sum
    adc #0
    sta sum
    lda chk
    asl a
    adc (ptr),y
    sta chk
    iny
    beq page
more:
    dex
    bne byte
    sty ys
    stx wait            ; data came in, the patience starts anew
    stx wait+1
end:
    jsr raw
    cmp #$c0
    bne wrong
    lda hdr+4
    cmp sum
    bne wrong
    lda STAT            ; bytes lost?
    lsr a
    bcs wrong
    lda pages
    beq done
    jmp next
page:
    dec pages
    inc ptr+1
    bne more            ; always
hold:
    jsr tired
    bne byte
esc:
    jsr unesc
    bne store           ; always
.elseif .defined(BAUD)
; RX+5 = 1 or 2 for 230400 or 460800 baud to the ESP. Answers 1, or 0 if the KFF2 (before
; 2.T6) or the ESP (before 1.6) cannot do it, everything stays as it is then. Both go back to
; 115200 on their own when the connection is given up.
    jsr acked
    ldy #0
    sty TX+9
    lda #1              ; is the register there? nothing is on the way now
    jsr rate
    bne over
    lda #0
    jsr rate
    bne wrong
    lda RX+5
    sta ask+8
    clc
    adc #$f9
    sta ask+5
    ldx #0
:   lda ask,x
    jsr out
    inx
    cpx #10
    bne :-
    ldx #0
:   jsr raw
    sta hdr,x
    inx
    cpx #10
    bne :-
    lda #0              ; the frame also covered the place of the answer
    sta TX+9
    lda hdr+5
    cmp #$f9            ; right for status 0 only
    bne over
    lda RX+5
    jsr rate
    beq :+
wrong:
    jmp fail
:   ldy #4              ; about 5 ms, the ESP switches after its last byte
:   dex
    bne :-
    dey
    bne :-
    inc TX+9
over:
    lda #0
    sta MMU
    ldy #1
    jmp ANSWER
rate:                   ; Z set if the KFF2 has switched
    tax
    ora #$b0
    sta STAT
    txa
    asl a
    sta ys
    ldx #0
    ldy #64
:   lda STAT
    and #6
    cmp ys
    beq :+
    dex
    bne :-
    dey
    bne :-
    dey                 ; not zero
:   rts
ask: .byte $c0,$e7,9,8,0,0,0,1,0,$c0
.else
    jsr acked
next:
    ldy #0
    sty wait
    sty wait+1
    lda #$f6            ; the rest of the header
    clc
:   adc (ptr),y
    iny
    bne :-
    adc #0
    adc #0
    sta head+4
    lda #$c0
    jsr out
:   lda head,y
    jsr put
    iny
    cpy #7
    bne :-
    ldy #0
:   lda (ptr),y
    jsr put
    iny
    bne :-
    lda #$c0
    jsr out
    jsr acked
    inc ptr+1
    dec pages
    bne next
    beq done
put:
    cmp #$c0
    beq :+
    cmp #$db
    bne plain
    jsr out
    lda #$dd
    bne plain
:   lda #$db
    jsr out
    lda #$dc
plain:
    jmp out
head: .byte $e7,6,7,1,0,0,1
.endif
.ifndef BAUD
done:
    lda #0
    sta MMU
    lda chk
    sta TX+9
    ldy #1
    jmp ANSWER
.endif
.ifndef PUT
acked:                  ; the only answer to WRITE that is not an error
    ldy #0
:   jsr raw
    cmp good,y
    bne wrongack
    iny
    cpy #10
    bne :-
    rts
wrongack:
    jmp fail
.endif
frames: .byte $e7,6,9,0,1,0,1,9,0,$c0
.ifdef PUT
        .byte $e7,7,7,0,$f6,0,1,$c0
.else
good: .byte $c0,$e7,6,8,0,$f6,0,1,0,$c0
.endif
.assert * <= RX+247, error, "too long for one command"
