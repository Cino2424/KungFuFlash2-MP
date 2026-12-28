; Helper for sdweb.py: access to a drive on the serial bus through the KERNAL, and
; whole batches for the window of the KFF2 at $DF00 (t80web.h).
; Bank 0 $B000, called with MMU $0E (RAM bank 0, I/O, KERNAL) from a stub in low
; RAM. The Mac fills the mailbox with REMOTE128 and reads the results. IRQs stay on.
.setcpu "6502"
SETBNK=$ff68
SETLFS=$ffba
SETNAM=$ffbd
OPEN  =$ffc0
CLOSE =$ffc3
CHKIN =$ffc6
CHKOUT=$ffc9
CLRCHN=$ffcc
CHRIN =$ffcf
CHROUT=$ffd2
STOP  =$ffe1
ST    =$90
JIFFY =$a2
ptr   =$fb              ; free for user programs, saved
BUF   =$9000            ; 4 KB
NAME  =$b600
; Mailbox. Written in ascending order, cmd is the last byte.
lfn   =$b700
dev   =$b701
sa    =$b702
len   =$b703
count =$b704
want  =$b706            ; CRC of the data to write
seq   =$b708
cmd   =$b709            ; 1 open, 2 close, 3 read, 4 write, 5 read without storing, 6 quit
                        ; 7 requests to the KFF2, 8 blocks from the KFF2, see kff below
; Results. done is set last.
err   =$b710            ; 0, KERNAL error, $f0 CRC, $f1 STOP key, $f2 unknown command
stat  =$b711
got   =$b712
crc   =$b714
done  =$b716
alive =$b717            ; $a5 while running

.segment "LOADADDR"
    .word $b000
.segment "CODE"
    jmp start
    .byte "IEC",1
start:
    cld
    lda ptr
    pha
    lda ptr+1
    pha
    lda #0
    sta cmd
    lda #$a5
    sta alive
again:
    lda #0
    sta idle
    sta idle+1
wait:
    lda cmd
    bne work
    jsr STOP
    beq leave
    lda JIFFY
    cmp last
    beq wait
    sta last
    inc idle
    bne wait
    inc idle+1
    lda idle+1
    cmp #14             ; one minute without a command: give the C128 back
    bcc wait
leave:
    lda #114
    clc
    jsr CLOSE
    lda #113
    clc
    jsr CLOSE
    jsr CLRCHN
    lda #0
    sta alive
    pla
    sta ptr+1
    pla
    sta ptr
    rts
work:
    ldx #0
    stx err
    stx stat
    stx got
    stx got+1
    stx crc
    stx crc+1
    stx ST
    stx cmd
    stx ptr
    ldx #>BUF
    stx ptr+1
    cmp #6
    bne :+
    lda seq
    sta done
    jmp leave
:   sta op
    cmp #1
    beq open
    cmp #2
    beq close
    cmp #3
    beq read
    cmp #4
    bne :+
    jmp write
:
    cmp #5
    beq read
    cmp #7
    bne :+
    jmp give
:   cmp #8
    bne :+
    jmp take
:   lda #$f2
fail:
    sta err
finish:
    lda ST
    ora stat
    sta stat
    lda seq
    sta done
    jmp again
open:
    lda lfn
    ldx dev
    ldy sa
    jsr SETLFS
    lda #0
    tax
    jsr SETBNK
    lda len
    ldx #<NAME
    ldy #>NAME
    jsr SETNAM
    jsr OPEN
    bcs fail
    bcc finish
close:
    lda lfn
    clc
    jsr CLOSE
    jmp finish
read:
    ldx lfn
    jsr CHKIN
    bcs clear
@next:
    jsr more
    beq @end
    jsr CHRIN
    tay
    lda ST
    and #$bf            ; anything but end of file: this byte does not count
    bne @end
    lda op
    cmp #5
    beq :+
    tya
    sty hold
    ldy #0
    sta (ptr),y
    ldy hold
:   tya
    jsr sum
    jsr step
    lda ST
    bne @end
    jsr halted
    bne @next
    lda #$f1
    bne clear
@end:
    jsr CLRCHN
    jmp finish
clear:
    pha
    jsr CLRCHN
    pla
    jmp fail
write:
@check:
    jsr more
    beq @good
    ldy #0
    lda (ptr),y
    jsr sum
    jsr step
    jmp @check
@good:
    lda crc
    cmp want
    bne @bad
    lda crc+1
    cmp want+1
    beq @send
@bad:
    ldx #0
    stx got
    stx got+1
    lda #$f0
    jmp fail
@send:
    ldx #0
    stx got
    stx got+1
    stx ptr
    ldx #>BUF
    stx ptr+1
    ldx lfn
    jsr CHKOUT
    bcs clear
@next:
    jsr more
    beq @end
    ldy #0
    lda (ptr),y
    jsr CHROUT
    lda ST
    bne @end
    jsr step
    jsr halted
    bne @next
    lda #$f1
    bne clear
@end:
    jsr CLRCHN
    jmp finish

; KFF2 window. The buffer is at $5000. count = number of records, below 256. got counts the
; good ones. The Mac has made the requests complete with their CRC, the firmware checks it.
RECORDS=$5000
WINDOW =$df00
SIZE   =221             ; a request fills $DF23-$DFFF, the last byte starts it
; Low bytes of the addresses of the answer. sa is 0, or 32 with the REU on (2.T7).
place:
    lda sa
    sta block+1
    ora #4
    sta number+1
    ora #1
    sta status+1
    ora #2
    sta check+1
    sta keep+1
    rts
give:
    jsr place
    ldx #>RECORDS
    stx ptr+1
givenext:
    jsr more
    beq enough
    ldy #0
:   lda (ptr),y
    sta WINDOW+256-SIZE,y
    iny
    cpy #SIZE
    bne :-
    jsr patience
givewait:
    jsr tired
    beq late
    ldy #214            ; the answer carries the same number
    lda (ptr),y
number:
    cmp WINDOW+4
    bne givewait
status:
    lda WINDOW+5
    cmp #1
    bne refused
    lda #SIZE
    jsr forward
    bne givenext        ; always
refused:
    sta stat
enough:
    jmp finish
late:
    lda #$f3
    jmp fail
; Blocks of 224 bytes. Reading the last byte makes the KFF2 show the next one, a new
; CRC tells when. want = 1: the first one is there already.
take:
    jsr place
    ldx #>RECORDS
    stx ptr+1
takenext:
    jsr more
    beq enough
    jsr patience
    lda want
    bne there
takewait:
    jsr tired
    beq late
    ldx #3
check:
    lda WINDOW+7,x
    cmp shown,x
    bne there
    dex
    bpl check
    bmi takewait
there:
    lda #0
    sta want
    ldx #3
keep:
    lda WINDOW+7,x
    sta shown,x
    dex
    bpl keep
    ldy #0
block:
    lda WINDOW,y
    sta (ptr),y
    iny
    cpy #224
    bne block
    tya
    jsr forward
    bne takenext        ; always
forward:                ; ptr + A, Z never set on return
    clc
    adc ptr
    sta ptr
    bcc :+
    inc ptr+1
:   inc got
    rts
patience:
    lda #0
    sta idle
    sta idle+1
    rts
tired:                  ; Z set after ten seconds or by the STOP key
    lda JIFFY
    cmp last
    beq @no
    sta last
    inc idle
    bne :+
    inc idle+1
:   jsr STOP
    beq @yes
    lda idle+1
    cmp #2
    rts
@no:
    lda #1
@yes:
    rts

more:                   ; Z set when got = count
    lda got
    cmp count
    bne :+
    lda got+1
    cmp count+1
:   rts
step:
    inc ptr
    bne :+
    inc ptr+1
:   inc got
    bne :+
    inc got+1
:   rts
halted:                 ; Z set by the STOP key, looked at every 256 bytes
    lda got
    bne :+
    jmp STOP
:   rts
sum:                    ; CRC-16, polynomial $1021, start 0
    eor crc+1
    sta crc+1
    lsr
    lsr
    lsr
    lsr
    tax
    asl
    eor crc
    sta crc
    txa
    eor crc+1
    sta crc+1
    asl
    asl
    asl
    tax
    asl
    asl
    eor crc+1
    tay
    txa
    rol
    eor crc
    sta crc+1
    sty crc
    rts
idle: .word 0
last: .byte 0
op:   .byte 0
hold: .byte 0
shown: .res 4
