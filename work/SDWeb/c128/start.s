; Starts a BASIC 7 program from any folder of the KFF2 card without a reset, so REMOTE128
; keeps running. sdweb.py writes the first part to $0E00 (sprite area), the second one and
; the path behind it to $1C01, where the program goes anyway, and types SYS3864. If it
; fails, the Mac restores $1C01. The loader run.s of DNP128 reads the file and leaves RUN
; in the keyboard buffer. Runs from BASIC in bank 15.
; Needs firmware 2.T6 for commands 1, 8, 9 and 10 at $DE0B, see DNP128/kff.
AUTO=1
.include "../../DNP128/src/run.s"
kind  =RUNARG+8
index =RUNARG+9
part  =RUNARG+11        ; offset of the part to look for
result=RUNARG+12        ; 0 pending, 1 loading, 2 no answer from the KFF2, 3 card error,
                        ; 4 not found, 5 too large, 6 other load address
.assert codeend=$0f18, error, "run.s hat eine andere Laenge, SYS-Adresse anpassen"
    jmp search          ; the Mac puts RTS here if BASIC does not get to it in time
.org $1c01
search:
    ldx #0
    ldy #0
    sty part
    lda IO+11
    cmp #$4b
    bne silent
    lda #10             ; root directory, refused before 2.T6
    jsr command
    bne silent
folder:
    lda #1
    ldx #1              ; all files
    ldy #0
    jsr command
    bne card
entry:
    lda #2
    jsr command
    bne card
    lda IO+13
    beq none            ; end of the directory
    sta kind
    lda IO+13
    sta index
    lda IO+13
    sta index+1
    ldx #22             ; blocks, short name, size
:   lda IO+13
    dex
    bne :-
    ldy part
    lda IO+13           ; length of the name
    cmp PATH,y
    bne entry
    tax
@next:
    lda IO+13
    cmp #$61
    bcc :+
    cmp #$7b
    bcs :+
    and #$df
:   iny
    cmp PATH,y
    bne entry
    dex
    bne @next
    iny
    lda kind
    ldx PATH,y
    beq program
    cmp #6
    bne entry
    sty part
    lda #3              ; into the folder
    jsr indexed
    beq folder
    bne card            ; always
; X is 0 here, see command
other:
    inx
large:
    inx
none:
    inx
card:
    inx
silent:
    inx
    inx
    stx result
    rts
program:
    cmp #2              ; PRG
    bne entry
    lda #8
    jsr indexed
    bne card
:   lda IO+13           ; X is 0 after command
    sta left,x
    inx
    cpx #4
    bne :-
    ldx #0
    lda left+2
    ora left+3
    bne large
    lda left+1
    cmp #$e3            ; run.s stops at $FF00
    bcs large
    stx arg
    stx arg+1
    ldy #0
    lda #9
    sta op
    jsr command
    bne card
    lda IO+13
    cmp #1
    bne other
    lda IO+13
    cmp #$1c
    bne other
    lda #1
    sta result
    jmp $0e00           ; run.s
; command A with argument X/Y or the index, Z set if it succeeded
indexed:
    ldx index
    ldy index+1
command:
    stx IO+14
    sty IO+15
    sta IO+11
:   lda IO+12
    bmi :-
    ldx #0
    cmp #1
    rts
PATH:
; per part: length, name with a-z in upper case. Ends with 0
