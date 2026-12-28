; Schickt AT-Befehle an den ESP32, während REMOTE128 geladen bleibt, und legt die Antwort ab.
; tools/ota.py setzt die Befehle ein. SYS 8192 in BANK 15, der Speicher ab $2000 muss frei sein.
; REMOTE128 läuft im IRQ und steht so lange still. Es verbindet sich danach von selbst neu.
.setcpu "6502"
.ifdef VICE             ; nur Test: Turbo232 statt KFF2
DATA = $de00
.else
ID   = $de08
STAT = $de09
DATA = $de0a
.endif
OUT  = $2200            ; bis $23FF, Länge davor in $21FE/$21FF, höchstens 512
LEN  = $21fe
.segment "LOADADDR"
    .word $2000
.segment "CODE"
start:
    php
    sei
    lda #0
    sta LEN
    sta LEN+1
    sta done
    sta high
.ifdef VICE
    lda #$0b            ; ohne NMI, hier wird abgefragt
    sta $de02
.else
    lda ID
    cmp #$54
    bne quit
    lda #0              ; KFF2 zurück auf 115200 Baud, nach großen Übertragungen sind es 460800
    sta ID
.endif
    ; Der ESP32 geht nach drei Sekunden ohne Paket auf 115200 Baud zurück
    ; und verwirft nach 1,5 Sekunden ein angefangenes Paket.
    lda #200
    jsr collect
.ifndef VICE
    lda #$54            ; Empfang an
    sta ID
.endif
    lda #5
    jsr collect
    lda #0
    sta LEN
    sta LEN+1
    ldx #0
@send:
    stx pos
    lda #0
    sta high
    lda #50
    sta frames
@ready:
    jsr take
    jsr clock
    beq quit            ; der Sender wird nicht frei
.ifdef VICE
    lda $de01
    and #$10
    beq @ready
.else
    bit STAT
    bvc @ready
.endif
    ldx pos
    lda text,x
    beq @sent
    sta DATA
    inx
    bne @send
@sent:
    lda #200            ; vier Sekunden, bei 60 Hz gut drei
    jsr collect
    inc done
quit:
.ifdef VICE
    lda #$09
    sta $de02
.endif
    plp
    rts
; A = Bilder, so lange alles Ankommende ablegen
collect:
    sta frames
:   jsr take
    jsr clock
    bne :-
    rts
; Z, wenn die Zeit um ist. Zählt am Rasterstrahl, denn der IRQ steht still.
clock:
    lda $d011
    and #$80
    cmp high
    beq @same
    sta high
    tax
    bne @same
    dec frames
@same:
    lda frames
    rts
take:
.ifdef VICE
    lda $de01
    and #8
    beq @none
.else
    lda STAT
    bpl @none
.endif
    lda DATA
    ldy LEN
    ldx LEN+1
    beq @low
    dex
    bne @none           ; voll
    sta OUT+256,y
    beq @count
@low:
    sta OUT,y
@count:
    inc LEN
    bne @none
    inc LEN+1
@none:
    rts
done:   .byte 0
high:   .byte 0
frames: .byte 0
pos:    .byte 0
text:                   ; 29 legt im Textmodem auf und leert die Zeile
