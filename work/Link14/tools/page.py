"""Packt web/files.html als page128.h für die Firmware. PlatformIO ruft das vor jedem Build auf."""
import gzip,sys
from pathlib import Path
def make(source,target):
    b=gzip.compress(Path(source).read_bytes(),9,mtime=0);target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    text='static const unsigned char page128[]={'+','.join(map(str,b))+'};\n'
    if not target.exists() or target.read_text()!=text:target.write_text(text)
try:
    Import('env')
    here=Path(env.subst('$PROJECT_DIR'));out=Path(env.subst('$BUILD_DIR'))/'page'
    make(here.parent/'web/files.html',out/'page128.h');env.Append(CPPPATH=[str(out)])
except NameError:
    if __name__=='__main__':make(*sys.argv[1:])
