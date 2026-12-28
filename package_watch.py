"""Build only from reviewed local sources."""
from pathlib import Path
import zipfile

def build(path):
    with zipfile.ZipFile(path,'x') as out:
        for name in ('launcher','watch','voice_watch','trends'):
            entry=zipfile.ZipInfo(('__main__' if name=='launcher' else name)+'.py')
            out.writestr(entry,Path(__file__).with_name(name+'.py').read_bytes())

if __name__=='__main__':
    build('vyldor.pyz')
