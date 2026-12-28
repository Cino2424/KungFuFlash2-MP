.export _pos, _op, _input, _fetch
.import _sector
.code
_pos:
    tay
    txa
    tax
    clc
    jmp $fff0
_op:
    jsr $ffc0
    bcs bad
    lda #0
bad:rts
_input:
    tax
    jsr $ffc6
    bcs bad
    lda #0
    rts
_fetch:
    lda #0
    sta write+1
    lda #>_sector
    sta write+2
    lda #<_sector
    sta write+1
    lda #0
    sta count+1
read:
    jsr $ffcf
write: sta $ffff
    inc write+1
    bne ok
    inc write+2
ok: inc count+1
    beq good
    jsr $ffb7
    beq read
count: lda #0
    rts
good: lda #0
    rts
