; For Remote128/src/rom.s, right after JSR $1300, with bin/auto.bin behind the label AUTO.
; ROM and I/O are visible there. Starts START128.PRG from the KFF2 card.
    ldx #0
:   lda auto,x
    sta $0e00,x
    lda auto+240,x
    sta $0ef0,x
    inx
    bne :-
    jsr $0f18
