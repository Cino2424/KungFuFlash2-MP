"""Vier gewinnt: Regeln und Computergegner. Ein Zug ist ein Byte, die Spalte 0 bis 6."""
import random
W,H=7,6
class Board:
    def __init__(s):s.cols=[[] for _ in range(W)];s.count=0
    def free(s):return [c for c in (3,2,4,1,5,0,6) if len(s.cols[c])<H]
    def at(s,c,r):return s.cols[c][r] if 0<=c<W and 0<=r<len(s.cols[c]) else None
    def drop(s,c,who):
        """Legt einen Stein und sagt, ob er gewinnt"""
        s.cols[c].append(who);s.count+=1;r=len(s.cols[c])-1
        for dc,dr in ((1,0),(0,1),(1,1),(1,-1)):
            n=1
            for k in (1,-1):
                i=1
                while s.at(c+k*i*dc,r+k*i*dr)==who:n+=1;i+=1
            if n>=4:return True
        return False
    def undo(s,c):s.cols[c].pop();s.count-=1
def lines(b,who):
    """Offene Viererreihen als grobe Bewertung"""
    v=0
    for c in range(W):
        for r in range(H):
            for dc,dr in ((1,0),(0,1),(1,1),(1,-1)):
                if not (0<=c+3*dc<W and 0<=r+3*dr<H):continue
                k=[b.at(c+i*dc,r+i*dr) for i in range(4)]
                m,o=k.count(who),k.count(1-who)
                if not o:v+=m*m
                if not m:v-=o*o
    return v
def search(b,who,depth,lo,hi):
    moves=b.free()
    if not moves:return 0
    if not depth:return lines(b,who)
    for c in moves:
        v=10000+depth if b.drop(c,who) else -search(b,1-who,depth-1,-hi,-lo)
        b.undo(c)
        if v>=hi:return v
        lo=max(lo,v)
    return lo
def best(b,who,depth=3):
    """Schlagbar: sieht vier Züge weit und wählt unter fast gleich guten zufällig"""
    rated=[]
    for c in b.free():
        v=20000 if b.drop(c,who) else -search(b,1-who,depth,-99999,99999)
        b.undo(c);rated.append((v,c))
    top=max(rated)[0]
    return random.choice([c for v,c in rated if v>=top-(2 if abs(top)<9000 else 0)])
class Bot:
    name='Computer';pause=.7
    def start(s,seat,first,seed):s.b,s.me,s.turn,s.over=Board(),seat,first,False
    def get(s,data):
        """Zug des Gegners"""
        if s.over or s.turn==s.me or len(data)!=1 or data[0] not in s.b.free():return
        s.over=s.b.drop(data[0],s.turn) or not s.b.free();s.turn=s.me
    def move(s):
        """Eigener Zug oder None"""
        if s.over or s.turn!=s.me:return None
        c=best(s.b,s.me);s.over=s.b.drop(c,s.me) or not s.b.free();s.turn=1-s.me
        return bytes([c])
