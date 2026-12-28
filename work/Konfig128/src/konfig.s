; Settings from C128.TXT in the root of the KFF2 card, see README.md. For .include, so
; REMOTE128, NETZ128 and VIER128 read them the same way. Needs KFF2 2.T6, nothing happens
; with older firmware, without a card or without the file.
; The includer defines KF, 70 bytes of RAM that nobody else touches meanwhile.
;   kf_host 4, kf_port 2, kf_code 8   same order as in REMOTE128 at $130B
; Put the built-in values there first. Only valid lines replace them.
; Strings are numbers here because cl65 -t c128 would turn them into PETSCII.
KF_IO    = $de00        ; $DE08 ID, $DE0B command, $DE0C status, $DE0D data, $DE0E/F argument
KF_R128  = $1306        ; "R128", version, then the same 14 bytes
KF_MOST  = 4            ; blocks of 256 bytes, the rest of the file is ignored
KF_LINE  = 30
kf_host  = KF
kf_port  = KF+4
kf_code  = KF+6
kf_flags = KF+14        ; 1 SERVER, 2 PORT, 4 CODE, 64 file found, 128 line not understood
kf_left  = KF+15
kf_cut   = KF+17        ; the end is not the end of the file
kf_pos   = KF+18
kf_block = KF+19
kf_n     = KF+20
kf_skip  = KF+21
kf_num   = KF+22
kf_tmp   = KF+24
kf_wait  = KF+30        ; and the next two
kf_line  = KF+33        ; KF_LINE + 1

; Takes over what REMOTE128 uses. Carry set if it is not in memory or has no address.
kf_remote:
    ldx #4
:   lda KF_R128,x
    cmp kf_sign,x
    bne kf_no
    dex
    bpl :-
    lda KF_R128+5
    beq kf_no
    ldx #13
:   lda KF_R128+5,x
    sta KF,x
    dex
    bpl :-
    clc
    rts
kf_no:
    sec
    rts
; Carry set if server or code are still missing.
kf_ready:
    lda kf_host
    beq kf_no
    lda kf_code
    beq kf_no
    clc
    rts

.ifdef KF_SAY
; For the programs that install REMOTE128 behind them: file, message. Carry set if nothing
; can be started because an address or the code is missing.
kf_start:
    ldx #13
:   lda KF_R128+5,x
    sta KF,x
    dex
    bpl :-
    jsr kf_load
    ldx #13
:   lda KF,x
    sta KF_R128+5,x
    dex
    bpl :-
    jmp kf_say
.endif

; Reads the file. Result in kf_flags and A.
kf_load:
    lda #0
    sta kf_flags
    lda $d030           ; the cartridge port runs at 1 MHz
    pha
    and #$fe
    sta $d030
    jsr kf_file
    pla
    sta $d030
    lda kf_flags
kf_quit:
    rts
kf_file:
.ifdef KF_TEST          ; VICE has no KFF2 registers, the file is part of the program
    lda #<(kf_testend-kf_testtext)
    sta kf_left
    lda #>(kf_testend-kf_testtext)
    sta kf_left+1
    lda #0
    sta kf_cut
.else
    lda KF_IO+8
    cmp #$54
    bne kf_quit
    lda KF_IO+11
    cmp #$4b
    bne kf_quit
    lda #10             ; root directory
    ldx #0
    jsr kf_simple
    bcs kf_quit
    lda #1              ; list all files
    tax
    jsr kf_simple
    bcs kf_quit
@entry:
    lda #2
    ldx #0
    jsr kf_simple
    bcs kf_quit
    lda KF_IO+13        ; 0 after the last one
    beq @close
    lda KF_IO+13
    sta kf_left
    lda KF_IO+13
    sta kf_left+1
    ldx #22
:   lda KF_IO+13
    dex
    bne :-
    lda KF_IO+13        ; length of the name, 0 before 2.T6
    cmp #8
    bne @entry
:   lda KF_IO+13
    jsr kf_upper
    cmp kf_name,x
    bne @entry
    inx
    cpx #8
    bne :-
    ldx kf_left
    ldy kf_left+1
    lda #8              ; open
    jsr kf_command
    bcs @none
    lda KF_IO+13
    sta kf_left
    lda KF_IO+13
    sta kf_left+1
    lda KF_IO+13
    ora KF_IO+13
    sta kf_cut
    bne @long
    lda kf_left+1
    cmp #KF_MOST
    bcc @read
    bne @long
    lda kf_left
    beq @read
@long:
    lda #0
    sta kf_left
    lda #KF_MOST
    sta kf_left+1
    sta kf_cut
@read:
.endif
    lda #64
    sta kf_flags
    jsr kf_parse
@close:
.ifndef KF_TEST
    lda #5
    ldx #0
    jmp kf_simple
.endif
@none:
    rts

.ifndef KF_TEST
; A = command, X = argument below 256, Y/X for kf_command. Carry set on error, X = 0 after.
kf_simple:
    ldy #0
kf_command:
    pha
    tya
    ldy #0              ; indexed stores, see DNP128/kff/README.md
    sta KF_IO+15,y
    txa
    sta KF_IO+14,y
    sty kf_wait
    sty kf_wait+1
    sty kf_wait+2
    pla
    sta KF_IO+11,y
@wait:
    lda KF_IO+12
    cmp #128
    bne @done
    inc kf_wait
    bne @wait
    inc kf_wait+1
    bne @wait
    inc kf_wait+2
    lda kf_wait+2
    cmp #4              ; about four seconds
    bcc @wait
    rts
@done:
    ldx #0
    cmp #1
    bne :+
    clc
    rts
:   sec
    rts
.endif
; Next character. Carry set at the end.
kf_get:
    lda kf_left
    ora kf_left+1
    beq @end
    lda kf_pos
    bne @have
.ifndef KF_TEST
    lda #9
    ldx kf_block
    jsr kf_simple
    bcs @bad
.endif
    inc kf_block
@have:
    ldy kf_pos
    inc kf_pos
    lda kf_left
    bne :+
    dec kf_left+1
:   dec kf_left
.ifdef KF_TEST
    lda kf_testtext,y
.else
    lda KF_IO+13
.endif
    clc
    rts
@bad:
    inc kf_cut
@end:
    sec
    rts
kf_upper:
    cmp #$61
    bcc :+
    cmp #$7b
    bcs :+
    and #$df
:   rts

kf_parse:
    lda #0
    sta kf_pos
    sta kf_block
@line:
    lda #0
    sta kf_n
    sta kf_skip
@next:
    jsr kf_get
    bcs @last
    cmp #13
    beq @end
    cmp #10
    beq @end
    cmp #$23            ; #
    beq @rest
    cmp #$3b            ; ;
    beq @rest
    cmp #33             ; blanks, tabs, the zeros of UTF-16
    bcc @next
    cmp #$7f            ; byte order marks
    bcs @next
    ldx kf_skip
    bne @next
    jsr kf_upper
    ldx kf_n
    cpx #KF_LINE        ; longer than anything valid, stays wrong
    bcs @next
    sta kf_line,x
    inc kf_n
    bne @next
@rest:
    inc kf_skip
    bne @next
    dec kf_skip
    bne @next
@end:
    jsr kf_apply
    jmp @line
@last:
    lda kf_cut          ; half a line could still look valid
    bne kf_done
kf_apply:
    ldx kf_n
    beq kf_done
    lda #0
    sta kf_line,x
    ldy #0
@key:
    ldx #0
@compare:
    lda kf_keys,y
    beq kf_wrong        ; end of the list
    cmp #1
    beq @found
    cmp kf_line,x
    bne @other
    inx
    iny
    bne @compare
@other:
    iny
    lda kf_keys-1,y
    cmp #1
    bne @other
    iny                 ; behind the number of the setting
    bne @key
@found:
    lda kf_keys+1,y
    beq kf_done         ; known, but for the Mac only
    cmp #2
    bcc kf_isserver
    beq kf_isport
; CODE: eight digits
    ldy #0
:   lda kf_line,x
    jsr kf_digit
    bcs kf_wrong
    lda kf_line,x
    sta kf_num,y        ; collects in kf_num to kf_tmp+5
    inx
    iny
    cpy #8
    bne :-
    lda kf_line,x
    bne kf_wrong
    ldx #7
:   lda kf_num,x
    sta kf_code,x
    dex
    bpl :-
    lda #4
    bne kf_good
kf_wrong:
    lda #128
kf_good:
    ora kf_flags
    sta kf_flags
kf_done:
    rts
kf_isserver:
    ldy #0
@part:
    sty kf_tmp+4
    jsr kf_number
    bcs kf_wrong
    ldy kf_num+1
    bne kf_wrong
    ldy kf_tmp+4
    sta kf_tmp,y        ; A = low byte
    lda kf_line,x
    inx
    cpy #3
    beq @four
    cmp #$2e            ; .
    bne kf_wrong
    iny
    bne @part
@four:
    cmp #0
    bne kf_wrong
    lda kf_tmp
    beq kf_wrong
    cmp #224            ; multicast and beyond
    bcs kf_wrong
    ldx #3
:   lda kf_tmp,x
    sta kf_host,x
    dex
    bpl :-
    lda #1
    bne kf_good
kf_isport:              ; REMOTE128, the drive and the games use the next two
    jsr kf_number
    bcs kf_wrong
    lda kf_line,x
    bne kf_wrong
    lda kf_num+1
    cmp #$04            ; 1024 to 65279
    bcc kf_wrong
    cmp #$ff
    bcs kf_wrong
    sta kf_port+1
    lda kf_num
    sta kf_port
    lda #2
    bne kf_good
; Decimal number at kf_line,x. Carry set if there is none or it is too large. A = low byte.
kf_number:
    lda #0
    sta kf_num
    sta kf_num+1
    lda kf_line,x
    jsr kf_digit
    bcs @bad
@next:
    lda kf_line,x
    jsr kf_digit
    bcs @end
    pha
    ldy kf_num+1
    cpy #26             ; 6656 * 10 is too large
    bcs @big
    lda kf_num          ; * 10
    asl a
    rol kf_num+1
    pha
    lda kf_num+1
    sta kf_wait
    pla
    pha
    asl a
    rol kf_num+1
    asl a
    rol kf_num+1
    sta kf_num
    pla
    clc
    adc kf_num
    sta kf_num
    lda kf_wait
    adc kf_num+1
    sta kf_num+1
    bcs @big
    pla
    clc
    adc kf_num
    sta kf_num
    bcc :+
    inc kf_num+1
    beq @bad
:   inx
    bne @next
@end:
    lda kf_num
    clc
    rts
@big:
    pla
@bad:
    sec
    rts
kf_digit:               ; carry set if A is no digit, otherwise A = value
    cmp #$30
    bcc @no
    cmp #$3a
    bcs @no
    and #15
    rts
@no:
    sec
    rts

.ifdef KF_TEST
kf_testtext: .incbin "c128.txt"
kf_testend:
.endif
.ifdef KF_SAY
; One line for the start: the address in use, or what is missing. Kernal ROM on.
kf_say:
    bit kf_flags
    bpl :+
    ldx #kf_t_wrong-kf_texts
    jsr kf_print
:   jsr kf_ready
    bcc :+
    ldx #kf_t_missing-kf_texts
    jsr kf_print
    sec
    rts
:   ldx #kf_t_server-kf_texts
    jsr kf_print
    ldy #0
@part:
    ldx #$ff
    lda kf_host,y
    sec
:   inx
    sbc #100
    bcs :-
    adc #100
    pha
    stx kf_tmp          ; hundreds
    txa
    beq :+
    jsr kf_out
:   pla
    ldx #$ff
    sec
:   inx
    sbc #10
    bcs :-
    adc #10
    pha
    txa
    ora kf_tmp
    beq :+
    txa
    jsr kf_out
:   pla
    jsr kf_out
    iny
    cpy #4
    beq :+
    lda #$2e
    jsr $ffd2
    jmp @part
:   lda #13
    jsr $ffd2
    clc
    rts
kf_out:
    ora #$30
    jmp $ffd2
kf_print:
    lda kf_texts,x
    beq :+
    jsr $ffd2
    inx
    bne kf_print
:   rts
kf_texts:
kf_t_server:  .byte 13,"SERVER ",0
kf_t_wrong:   .byte 13,"C128.TXT: FEHLERHAFTE ZEILE",0
kf_t_missing: .byte 13,"C128.TXT: SERVER UND CODE FEHLEN",13,0
.endif

kf_sign:
    .byte $52,$31,$32,$38,1                     ; R128
kf_name:
    .byte $43,$31,$32,$38,$2e,$54,$58,$54       ; C128.TXT
kf_keys:                                        ; name, =, 1, number
    .byte $53,$45,$52,$56,$45,$52,$3d,1,1       ; SERVER=
    .byte $50,$4f,$52,$54,$3d,1,2               ; PORT=
    .byte $43,$4f,$44,$45,$3d,1,3               ; CODE=
    .byte $45,$53,$50,$3d,1,0                   ; ESP=
    .byte 0
