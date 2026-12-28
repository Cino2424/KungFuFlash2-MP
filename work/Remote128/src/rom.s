; REMOTE128 as an external C128 function ROM (4 KB at $8000, 4 KB at $F000).
; The kernal logs it at reset (ID other than 1) and BASIC calls the cold entry
; at the end of its own cold start, through JSRFAR. That runs with interrupts
; enabled and with the cartridge at $C000 too, so the high part must hold the
; interrupt entries. The KFF2 firmware repeats both 4 KB halves in their areas.
.setcpu "6502"
SOURCE = $fa            ; free user zero page
TARGET = $fc
MMU    = $ff00
ROMCFG = %00001010      ; RAM 0, I/O, function ROM at $8000, kernal at $C000
.segment "CODE"
    jmp cold
    jmp cold
    .byte 128           ; ID: anything but 0 and 1
    .byte "CBM"
cold:
    php
    sei
    lda MMU
    pha
    lda #ROMCFG         ; JSRFAR had the function ROM at $C000 as well
    sta MMU
    ldx #3
:   lda SOURCE,x
    pha
    dex
    bpl :-
    lda #<image
    sta SOURCE
    lda #>image
    sta SOURCE+1
    lda #<$1300
    sta TARGET
    lda #>$1300
    sta TARGET+1
    ldx #>(imageend-image+255)
    ldy #0
@copy:
    lda (SOURCE),y
    sta (TARGET),y
    iny
    bne @copy
    inc SOURCE+1
    inc TARGET+1
    dex
    bne @copy
; Reset vector in RAM bank 1: The kernal looks for the ROMs before it leaves the 2 MHz of
; FAST, and the KFF2 answers ROM reads at 1 MHz only. IOINIT sets 1 MHz and returns into the
; reset routine. Only the kernal's own entry is replaced, not one a program has set.
    lda #<$fff5
    sta SOURCE
    lda #>$fff5
    sta SOURCE+1
    ldy #4
:   ldx #1              ; bank 1
    lda #SOURCE
    jsr $ff74           ; INDFET
    cmp vector,y
    bne @keep
    dey
    bpl :-
    lda #ROMCFG|$40     ; the same with RAM bank 1, stores go below the kernal
    sta MMU
    lda #<$ff84
    sta $fff8
    lda #>$ff84
    sta $fff9
    lda #ROMCFG
    sta MMU
@keep:
    ldx #0
:   pla
    sta SOURCE,x
    inx
    cpx #4
    bne :-
    jsr kf_start        ; C128.TXT on the KFF2 card replaces address, port and code
    bcs :+
    jsr $1300
:
    jsr chosen
    pla
    sta MMU
    plp
    rts
; A program was chosen in the KFF2 menu (2.T8): kffstart.s loads and starts it from BASIC.
; Without a choice, with older firmware or without KFF2 nothing happens.
vector: .byte "CBM",$24,$e2
chosen:
    lda $de08
    cmp #$54
    bne @no
    lda $de0b
    cmp #$4b
    bne @no
    lda #16
    ldy #0
    sta $de0b,y
:   lda $de0c
    bmi :-
    cmp #1
    bne @no
    lda $de0d           ; version, device, 1 if there is a program
    cmp #$d8            ; before 2.T8 the command does nothing and old data would follow
    bne @no
    lda $de0d
    lda $de0d
    beq @no
    ldx #0
    stx $0ac1           ; no other function ROM this time, a menu there would wait for a key.
    stx $0ac2           ; The kernal fills the table again at the next reset. Ours was last
    stx $0ac3           ; to be logged and first to be called.
:   lda starter,x
    sta $0e00,x
    lda starter+256,x
    sta $0f00,x
    inx
    bne :-
    ldx #8
    stx $d0
:   lda @keys-1,x
    sta $034a-1,x
    dex
    bne :-
@no:
    rts
@keys: .byte $53,$59,$53,$33,$35,$38,$34,13     ; SYS3584
starter:
    .incbin "kffstart.bin"
    .res 512-(*-starter)
KF = $0c00             ; RS-232 buffers, REMOTE128 takes them over afterwards
KF_SAY = 1
.include "../../Konfig128/src/konfig.s"
image:
    .incbin "resident.bin",2
imageend:
.assert imageend-image <= $900, lderror, "Resident zu gross"

.segment "DRIVE"        ; for kffstart.s: one page for $0B00, four for $FB00
    .incbin "kfflow.bin"
    .incbin "kffhigh.bin"

; Same addresses as in the kernal: after the store the kernal continues.
.segment "HIGH"
.org $ff05
nmi:
    sei
    pha
    txa
    pha
    tya
    pha
    lda MMU
    pha
    lda #0
    sta MMU
    jmp ($0318)
irq:
    pha
    txa
    pha
    tya
    pha
    lda MMU
    pha
    lda #0
    sta MMU
    jmp ($0314)
    .res $ff33-*,$ff
leave:                  ; the kernal exit comes back here with the old MMU value
    pla
    sta MMU
    pla
    tay
    pla
    tax
    pla
    rti
.assert irq = $ff17, lderror, "IRQ-Einsprung"
.reloc
.segment "VECTORS"
    .word nmi,$ff3d,irq
