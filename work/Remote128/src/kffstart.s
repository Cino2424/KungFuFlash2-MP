; Loads the program chosen in the KFF2 menu and starts it. rom.s copies this to $0E00 and
; types SYS3584, so it runs from BASIC after the kernal has looked for a boot disk.
; Fetches kffdrive.s from the upper half of the function ROM first.
; With FERN=1 it is the part of SDWeb that starts a program at READY without a reset: the
; second half at $1C01 goes to the folder or disk image and asks for the program there. The
; Mac puts both halves and the names in place, types SYS3584 and restores $1C01 on failure.
.setcpu "6502"
IO      = $de00
MMU     = $ff00
SPEED   = $d030
KEYS    = $034a
NKEYS   = $d0
FA      = $ba
TEXTTOP = $1210
TEXTMAX = $1212
DRIVE   = $0b00
HIGHPAGE= $fb
PAGES   = 4
from    = $fa
to      = $fc
ROMALL  = %00101010     ; RAM 0, I/O, function ROM at $8000 and $C000
RAMIO   = $3e
.ifdef FERN
RESULT  = $0ffc         ; 0 pending, 1 loading, 2 no 2.T8, 3 other ROM on the card, 4 program
                        ; not found, 5 too large, 6 other address, 7 folder or image not found
.org $0dfe
    .word lowend-$0e00  ; for the Mac
.else
.org $0e00
.endif
    lda SPEED
    pha
    and #$fe
    sta SPEED
.ifdef FERN
    jmp ask             ; behind the names at $1C01
known:
.else
    lda #16
    jsr command
    bne failed
    lda IO+13           ; version
    lda IO+13
    sta device
    lda IO+13
    beq failed             ; nothing chosen
    lda #22             ; no name: the chosen program
    jsr command
    bne failed
    lda IO+13
    bne failed
    ldx #3
:   lda IO+13           ; size, address
    sta size,x
    dex
    bpl :-
    lda size+1
    cmp #1
    bne failed
    lda size
    cmp #$1c
    bne failed
.endif
    lda size+3          ; size+3 low, size+2 high
    clc
    adc #1
    sta TEXTTOP
    lda size+2
    adc #$1c
    sta TEXTTOP+1
    bcs failed
    cmp #$ff
    bcs failed
    cmp #HIGHPAGE       ; otherwise it needs the memory of the drive
    bcs :+
    jsr install
    jmp :+
failed:
    jmp bad
:   lda #<$1c01
    sta to
    lda #>$1c01
    sta to+1
part:
    lda #23
    jsr command
    bne bad
    ldx IO+13
    beq done
next:
    ldy to+1
    cpy #$d0
    bcc quick
    cpy #$e0
    bcs quick
    lda IO+13
    ldy #0
    sei
    sty hold
    ldy #$3f            ; RAM behind the I/O
    sty MMU
    ldy hold
    sta (to),y
    sty MMU
    cli
    beq stored          ; always, Y is 0
quick:
    ldy #0
    lda IO+13
    sta (to),y          ; into the RAM under the ROM
stored:
    inc to
    bne :+
    inc to+1
:   dex
    bne next
    beq part
bad:
    lda #0              ; empty program
    sta $1c01
    sta $1c02
    lda #<$1c03
    sta TEXTTOP
    lda #>$1c03
    sta TEXTTOP+1
    pla
    sta SPEED
    jsr $ff7d
    .byte 13,$4c,$41,$44,$45,$46,$45,$48,$4c,$45,$52,13,0     ; LADEFEHLER
    rts
done:
    lda device          ; programs look here for their own drive
    sta FA
    pla
    sta SPEED
    lda #$52            ; R, shift U: RUN
    sta KEYS
    lda #$d5
    sta KEYS+1
    lda #13
    sta KEYS+2
    lda #3
    sta NKEYS
    rts
install:
    lda #$f0
    ldy #>DRIVE
    jsr page
    ldx #0
:   txa
    pha
    clc
    adc #$f1
    pha
    txa
    clc
    adc #HIGHPAGE
    tay
    pla
    jsr page
    pla
    tax
    inx
    cpx #PAGES
    bne :-
    lda #0
    sta TEXTMAX
    lda #HIGHPAGE
    sta TEXTMAX+1
    lda device
    sta DRIVE+11
    jmp DRIVE
page:                   ; A = page in the ROM, Y = page in RAM
    sta from+1
    sty to+1
    ldy #0
    sty from
    sty to
    php
    sei
    lda #ROMALL
    sta MMU
:   lda (from),y
    sta (to),y
    iny
    bne :-
    sty MMU
    plp
    rts
command:
    sta IO+11
:   lda IO+12
    bmi :-
    cmp #1
    rts
device: .byte 0
hold:   .byte 0
size:   .res 4
lowend:
.ifdef FERN
.assert * <= RESULT, error, "zu lang"
.org $1c01
ask:
    ldy #2
    lda IO+11
    cmp #$4b
    bne no
    lda #16
    jsr command
    bne no
    ldy #2
    lda IO+13           ; version
    cmp #$d8
    bne no
    lda IO+13
    sta device
    php                 ; the drive has to be in the function ROM
    sei
    lda #ROMALL
    sta MMU
    ldx #4
:   lda $f006,x
    cmp mark,x
    bne :+
    dex
    bpl :-
:   lda #0
    sta MMU
    plp
    ldy #3
    txa
    bmi found
    bpl no              ; always
missing:
    ldy #4
no: sty RESULT
    pla
    sta SPEED
    rts
found:
    jsr closeall
    lda #12             ; out of a disk image and its folders
    sta count
:   ldx #<up
    ldy #>up
    jsr send
    dec count
    bne :-
    ldx #<PATH
    ldy #>PATH
    jsr send
    jsr status
    ldy #7
    cmp #'0'
    bne no
    jsr status
    ldy #7
    cmp #'0'
    bne no
    jsr closeall
    sta IO+12           ; the name of the program behind the command
    ldy #0
    ldx PATH
:   lda PATH+1,x
    sta IO+13
    inx
    iny
    cpy PATHLEN
    bne :-
    lda #22
    jsr command
    bne missing
    lda IO+13
    bne missing
    ldx #3
:   lda IO+13           ; size, address
    sta size,x
    dex
    bpl :-
    ldy #6
    lda size+1
    cmp #1
    bne no
    lda size
    cmp #$1c
    bne no
    ldy #5
    lda size+3
    cmp #$ff            ; as below: the end is $1C01 plus this
    lda size+2
    adc #$1c
    bcs large
    cmp #$ff
    bcs large
    lda DRIVE+7         ; an older copy or NETZ128 has to let go first
    cmp #'1'
    bne go
    lda DRIVE+6
    cmp #'K'
    beq :+
    cmp #'N'
    bne go
:   jsr DRIVE+3
    lda #0
    sta MMU
go: lda #1
    sta RESULT
    jmp known
large:
    jmp no
closeall:
    lda #18
    ldy #15
    sty IO+14
    jmp command
status:
    lda #19
    ldy #15
    sty IO+14
    jsr command
    lda IO+13
    rts
send:                   ; string at X/Y with its length in front, to channel 15
    stx from
    sty from+1
    ldy #0
    lda (from),y
    sta left
:   iny
    lda (from),y
    sty at
    sta IO+15
    lda #15
    sta IO+14
    lda #20
    jsr command
    ldy at
    cpy left
    bne :-
    lda #15
    sta IO+14
    lda #21
    jmp command
mark:   .byte $4b,$31,$32,$38,1
up:     .byte 3,"CD_"
left:   .byte 0
at:     .byte 0
count:  .byte 0
PATHLEN:                ; length of the name, then the command for the folder with its length,
PATH = PATHLEN+1        ; then the name. Added by the Mac
.else
.assert * <= $1000, error, "zu lang"
.endif
