"""Erzeugt src/font.s: alle CP437-Zeichen, die der Zeichensatz des C128 nicht hat.
Buchstaben und Ziffern holt TERM128 zur Laufzeit aus dem VDC, Akzente setzt es darauf."""
import sys
from pathlib import Path
G={}
def g(code,*rows):
    assert len(rows)==8 and all(len(r)==8 for r in rows),(code,rows)
    G[code]=bytes(int(''.join('1' if c=='#' else '0' for c in r),2) for r in rows)
def h(code,hexs):G[code]=bytes.fromhex(hexs);assert len(G[code])==8
# Klammern und Sonderzeichen, die in der deutschen ROM-Fassung Umlaute sind
h(0x40,'3c666e6e60623c00');h(0x5b,'3c30303030303c00');h(0x5c,'0060301806030000');h(0x5d,'3c0c0c0c0c0c3c00')
h(0x5e,'183c660000000000');h(0x5f,'00000000000000ff');h(0x60,'30180c0000000000')
h(0x7b,'0e18187018180e00');h(0x7c,'1818181818181800');h(0x7d,'7018180e18187000');h(0x7e,'0000769c00000000')
# 1 bis 31
h(1,'7e81a581bd99817e');h(2,'7effdbffc3e7ff7e');h(3,'6cfefefe7c381000');h(4,'10387cfe7c381000')
h(5,'387c38fefed61038');h(6,'10387cfefe7c1038');h(7,'0000183c3c180000');h(8,'ffffe7c3c3e7ffff')
h(9,'003c664242663c00');h(10,'ffc399bdbd99c3ff');h(11,'0f070f7dcccccc78');h(12,'3c6666663c187e18')
h(13,'3f333f303070f0e0');h(14,'7f637f636367e6c0');h(15,'995a3ce7e73c5a99');h(16,'80e0f8fef8e08000')
h(17,'020e3efe3e0e0200');h(18,'183c7e18187e3c18');h(19,'6666666666006600');h(20,'7fdbdb7b1b1b1b00')
h(21,'3e61386c6c38cc78');h(22,'000000007e7e7e00');h(23,'183c7e187e3c18ff');h(24,'183c7e1818181800')
h(25,'181818187e3c1800');h(26,'00180cfe0c180000');h(27,'003060fe60300000');h(28,'0000c0c0c0fe0000')
h(29,'002466ff66240000');h(30,'00183c7effff0000');h(31,'00ffff7e3c180000');h(127,'0010386cc6c6fe00')
# Buchstaben ohne einfache Vorlage
h(135,'003c60603c180c38');h(128,'3c6660603c180c38')
h(145,'00006c1a7ed86e00');h(146,'3e6ccccfeccccf00')
h(0x9b,'18187ec0c07e1818');h(0x9c,'386c64f060e6fc00');h(0x9d,'66663c7e187e1818');h(0x9e,'f8ccccfac6cfc6c7');h(0x9f,'0e1b183c1818d870')
h(0xa6,'3c6c6c3e007e0000');h(0xa7,'386c6c38007c0000');h(0xa8,'180018306066 3c00'.replace(' ',''))
h(0xa9,'000000fcc0c00000');h(0xaa,'000000fc0c0c0000');h(0xab,'c3c6ccde3366cc0f');h(0xac,'c3c6ccdb376fcf03')
h(0xad,'1800181818181800');h(0xae,'003366cc66330000');h(0xaf,'00cc663366cc0000')
# Schattierungen und Blöcke
h(176,'2288228822882288');h(177,'55aa55aa55aa55aa');h(178,'dd77dd77dd77dd77')
h(219,'ff'*8);h(220,'00'*4+'ff'*4);h(221,'f0'*8);h(222,'0f'*8);h(223,'ff'*4+'00'*4)
h(254,'00003c3c3c3c0000')
# Rahmen: Arme oben, unten, links, rechts, je 0 (keiner), 1 (einfach), 2 (doppelt)
V={1:0x18,2:0x66}
def box(code,u,d,l,r):
    b=[0]*8
    vert=max(u,d);horz=max(l,r)
    for y in range(8):
        rows={0:(3,3),1:(3,3),2:(2,4)}[horz]
        if u and y<=(rows[1] if vert==1 or not horz else rows[0]):b[y]|=V[u]
        if d and y>=(rows[0] if vert==1 or not horz else rows[1]):b[y]|=V[d]
    lines={0:(),1:(3,),2:(2,4)}[horz]
    for i,y in enumerate(lines):
        if vert==2:
            # äußere Linie durchgehend, innere nur bis zur nahen Senkrechten
            if l:b[y]|=0xe0
            if r:b[y]|=0x07
            outer=(i==0 and not u) or (i==len(lines)-1 and not d) or horz==1
            if outer:
                if not(l and r):b[y]|=0x7e if l or r else 0
                else:b[y]|=0xff
            if horz==1 and u and d and not(l and r):
                b[y]&=0xe7;b[y]|=0
        else:
            if l:b[y]|=0xf8
            if r:b[y]|=0x1f
    if horz==2 and vert:                        # offene Fläche zwischen Doppellinien
        if vert==2 and u and d:b[3]|=0x66 if not(l and r) else 0
        if vert==2 and u and d and l and not r:b[3]=0x06
        if vert==2 and u and d and r and not l:b[3]=0x60
        if vert==1 and u and d:b[3]=0x18
    G[code]=bytes(b)
S,D=1,2
for code,a in {179:(1,1,0,0),180:(1,1,1,0),181:(1,1,2,0),182:(2,2,1,0),183:(0,2,1,0),184:(0,1,2,0),185:(2,2,2,0),
 186:(2,2,0,0),187:(0,2,2,0),188:(2,0,2,0),189:(2,0,1,0),190:(1,0,2,0),191:(0,1,1,0),192:(1,0,0,1),193:(1,0,1,1),
 194:(0,1,1,1),195:(1,1,0,1),196:(0,0,1,1),197:(1,1,1,1),198:(1,1,0,2),199:(2,2,0,1),200:(2,0,0,2),201:(0,2,0,2),
 202:(2,0,2,2),203:(0,2,2,2),204:(2,2,0,2),205:(0,0,2,2),206:(2,2,2,2),207:(1,0,2,2),208:(2,0,1,1),209:(0,1,2,2),
 210:(0,2,1,1),211:(2,0,0,1),212:(1,0,0,2),213:(0,1,0,2),214:(0,2,0,1),215:(2,2,1,1),216:(1,1,2,2),217:(1,0,1,0),
 218:(0,1,0,1)}.items():box(code,*a)
# Griechisch und Mathematik
h(224,'000076dcc8dc7600');h(225,'3c6666 7c66667c60'.replace(' ',''));h(226,'fec6c0c0c0c0c000');h(227,'00fe6c6c6c6c6c00')
h(228,'fe6230183062fe00');h(229,'00007ed8d8d87000');h(230,'0066666666 7c60c0'.replace(' ',''));h(231,'0076dc1818181800')
h(232,'7e183c66663c187e');h(233,'386cc6fec66c3800');h(234,'386cc6c66c6cee00');h(235,'1c30187ccccc7800')
h(236,'00007edbdb7e0000');h(237,'060c7edbdb7e60c0');h(238,'3860c0f8c0603800');h(239,'78cccccccccccc00')
h(240,'00fe00fe00fe0000');h(241,'18187e1818007e00');h(242,'603018306000fc00');h(243,'183060301800fc00')
h(244,'0e1b1b1818181818');h(245,'1818181818d8d870');h(246,'1818007e00181800');h(247,'0076dc0076dc0000')
h(248,'386c6c3800000000');h(249,'0000001818000000');h(250,'0000000018000000');h(251,'0f0c0c0cec6c3c1c')
h(252,'786c6c6c6c000000');h(253,'7018306078000000')
# Akzente auf ROM-Buchstaben: 0 ¨ 1 ´ 2 ` 3 ^ 4 ° 5 ~
A={129:('u',0),130:('e',1),131:('a',3),132:('a',0),133:('a',2),134:('a',4),136:('e',3),137:('e',0),138:('e',2),
 139:('i',0),140:('i',3),141:('i',2),142:('A',0),143:('A',4),144:('E',1),147:('o',3),148:('o',0),149:('o',2),
 150:('u',3),151:('u',2),152:('y',0),153:('O',0),154:('U',0),160:('a',1),161:('i',1),162:('o',1),163:('u',1),
 164:('n',5),165:('N',5)}
def build():
    out=['; Erzeugt von tools/font.py, nicht von Hand ändern.','.export _own,_accents','.rodata','_own:            ; Code, acht Zeilen, Ende mit 0']
    for c in sorted(G):out.append('    .byte '+','.join(str(v) for v in [c,*G[c]]))
    out+=['    .byte 0','_accents:        ; Code, Buchstabe in ASCII, Akzent, Ende mit 0']
    for c,(b,a) in sorted(A.items()):out.append(f'    .byte {c},{ord(b)},{a}')
    out.append('    .byte 0')
    missing=set(range(1,256))-set(G)-set(A)-set(range(32,127))-{255}
    assert not missing,missing
    return '\n'.join(out)+'\n'
if __name__=='__main__':
    Path(__file__).resolve().parents[1].joinpath('src/font.s').write_text(build())
    if 'zeigen' in sys.argv:
        L=sorted(G)
        for k in range(0,len(L),10):
            print(' '.join(f'{c:<8}' for c in L[k:k+10]))
            for y in range(8):print(' '.join(f'{G[c][y]:08b}'.replace('0','.').replace('1','#') for c in L[k:k+10]))
