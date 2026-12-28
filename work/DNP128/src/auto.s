; Autostart of START128.PRG from the KFF2 card, 496 bytes for $0E00: run.s and behind
; it the search. A function ROM copies this to $0E00 and calls $0F18 with I/O visible
; at the end of the BASIC cold start. It leaves SYS3584 in the keyboard buffer.
; Without the file, without KFF2 in F6 mode, with firmware before 2.T6 or with the
; Shift key (or Shift Lock) held down it does nothing. Changes A, X, Y, no zero page.
AUTO=1
.include "run.s"
SHIFT=$d3
size=RUNARG+3           ; what run.s expects
index=RUNARG+8
.assert codeend=$0f18, error, "run.s hat eine andere Laenge, Einsprung anpassen"
auto:
    lda SHIFT
    and #1
    bne no
    lda IO+11
    cmp #$4b
    bne no
    lda #10             ; root directory, refused before 2.T6
    ldx #0
    jsr command
    bne no
    lda #1
    ldx #1              ; all files
    jsr command
    beq entry
no: rts
entry:
    lda #2
    jsr command
    bne no
    lda IO+13
    beq no              ; end of the directory
    pha                 ; type
    lda IO+13
    sta index
    lda IO+13
    sta index+1
    ldx #22             ; blocks, short name, size
:   lda IO+13
    dex
    bne :-
    pla
    cmp #2              ; PRG
    bne entry
    lda IO+13           ; length of the name
    cmp #nameend-name
    bne entry
:   lda IO+13
    cmp #$61
    bcc :+
    and #$df            ; upper case
:   cmp name,x
    bne entry
    inx
    cpx #nameend-name
    bne :--
    lda #8
    ldx index
    ldy index+1
    jsr command2
    bne no
:   lda IO+13           ; X is 0 after command
    sta size,x
    inx
    cpx #4
    bne :-
    lda size+2          ; below 64 KB. run.s stops at $FF00
    ora size+3
    bne no
    lda #9
    sta op
    ldx #0
    jsr command
    bne no
    lda IO+13
    cmp #1
    bne no
    lda IO+13
    cmp #$1c
    bne no
    stx arg
    stx arg+1
    ldx #8
    stx NKEYS
:   lda keys-1,x
    sta KEYS-1,x
    dex
    bne :-
    rts
; command A with argument X, Z set if it succeeded
command:
    ldy #0
command2:
    stx IO+14
    sty IO+15
    sta IO+11
:   lda IO+12
    bmi :-
    ldx #0
    cmp #1
    rts
name:   .byte $53,$54,$41,$52,$54,$31,$32,$38,$2e,$50,$52,$47   ; ASCII: START128.PRG
nameend:
keys:   .byte $53,$59,$53,$33,$35,$38,$34,13                     ; SYS3584
.assert *<=RUNARG, error, "auto.s zu lang"
