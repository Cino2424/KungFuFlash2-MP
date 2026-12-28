; VDC output for TERM128. Screen at $0000, attributes at $0800, font at $2000.
.setcpu "6502"
.export _vdc_run, _vdc_set, _vdc_get, _vdc_fill, _vdc_copy, _vdc_font, _vdc_read, _vdc_write
.export _vat, _vattr, _run_end, _quick, _calm
.importzp ptr1, ptr2, tmp1, tmp2, tmp3
.import popa, popax
.segment "BSS"
_vat:   .res 2          ; screen offset for vdc_run
_vattr: .res 1
.segment "CODE"
.macro wait
:   bit $d600
    bpl :-
.endmacro
; X = register, A = value
put:
    stx $d600
    wait
    sta $d601
    rts
get:
    stx $d600
    wait
    lda $d601
    rts
_quick:                  ; 2 MHz while no cartridge register is touched
    lda $d030
    ora #1
    sta $d030
    rts
_calm:
    lda $d030
    and #$fe
    sta $d030
    rts
_vdc_set:               ; (register, value)
    pha
    jsr popa
    tax
    pla
    jmp put
_vdc_get:
    tax
    jsr get
    ldx #0
    rts
; A/X = address, for the following data
seek:
    pha
    txa
    ldx #18
    jsr put
    inx
    pla
    jmp put
; void vdc_run(const byte *text, byte n): text at vat with vattr
_vdc_run:
    sta tmp1
    jsr popax
    sta ptr1
    stx ptr1+1
    lda _vat
    ldx _vat+1
    jsr seek
    ldx #31
    stx $d600
    ldy #0
@next:
    lda (ptr1),y
    wait
    sta $d601
    iny
    cpy tmp1
    bne @next
    lda _vat
    ldx _vat+1
    pha
    txa
    clc
    adc #8
    tax
    pla
    jsr seek
    lda _vattr
    ldx tmp1
; A = byte, X = count, at the address already set
same:
    stx tmp1
    ldx #31
    jsr put
    dec tmp1
    beq @one
    lda tmp1
    dex
    jmp put             ; register 30 repeats the last byte
@one:
    rts
; void vdc_fill(word address, word count, byte value)
_vdc_fill:
    sta tmp2
    jsr popax
    sta ptr1
    stx ptr1+1
    jsr popax
    jsr seek
    ldx #24
    jsr get
    and #$7f
    jsr put
@next:
    lda ptr1+1
    bne @full
    lda ptr1
    beq @done
    tax
    lda #0
    sta ptr1
    beq @go
@full:
    dec ptr1+1
    inc ptr1            ; 256 = 255 + 1
    bne :+
    inc ptr1+1
:   ldx #255
@go:
    lda tmp2
    jsr same
    jmp @next
@done:
    rts
; void vdc_copy(word to, word from, word count), ascending
_vdc_copy:
    sta ptr1
    stx ptr1+1
    ora ptr1+1
    php
    jsr popax
    sta ptr2
    stx ptr2+1
    jsr popax
    plp
    beq @none
    jsr seek
    ldx #24
    jsr get
    ora #$80
    jsr put
    ldx #32
    lda ptr2+1
    jsr put
    inx
    lda ptr2
    jsr put
    ldx #30
@next:
    lda ptr1+1
    beq @last
    lda #255
    jsr put
    dec ptr1+1
    inc ptr1
    bne @next
    inc ptr1+1
    bne @next
@last:
    lda ptr1
    beq @end
    jsr put
@end:
    ldx #24
    jsr get
    and #$7f
    jmp put
@none:
    rts
; void vdc_read(word address, byte *to, word count) and vdc_write(address, from, count)
_vdc_read:
    jsr args
@next:
    wait
    lda $d601
    sta (ptr2),y
    jsr step
    bne @next
    rts
_vdc_write:
    jsr args
@next:
    lda (ptr2),y
    wait
    sta $d601
    jsr step
    bne @next
    rts
args:
    sta ptr1
    stx ptr1+1
    jsr popax
    sta ptr2
    stx ptr2+1
    jsr popax
    jsr seek
    ldx #31
    stx $d600
    ldy #0
    rts
step:
    iny
    bne :+
    inc ptr2+1
:   lda ptr1
    bne :+
    dec ptr1+1
:   dec ptr1
    lda ptr1
    ora ptr1+1
    rts
; void vdc_font(const byte *font): 256 characters of 8 lines, 16 bytes apart
_vdc_font:
    sta ptr2
    stx ptr2+1
    lda #0
    ldx #$20
    jsr seek
    ldx #31
    stx $d600
    ldx #0
@char:
    ldy #0
@row:
    lda (ptr2),y
    wait
    sta $d601
    iny
    cpy #8
    bne @row
    lda #0
@pad:
    wait
    sta $d601
    dey
    bne @pad
    lda ptr2
    clc
    adc #8
    sta ptr2
    bcc :+
    inc ptr2+1
:   inx
    bne @char
    rts
; byte run_end(const byte *p, byte n): how many of the n bytes are printable ($20 and up)
_run_end:
    sta tmp1
    jsr popax
    sta ptr1
    stx ptr1+1
    ldy #0
@next:
    lda (ptr1),y
    cmp #$20
    bcc @done
    iny
    cpy tmp1
    bne @next
@done:
    tya
    ldx #0
    rts
