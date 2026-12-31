"""This folder needs nothing of another project and names no folder of one PC: python worlds/tests/check-stands-alone.py

Reads the source only, so it needs no game and takes a second.
"""
import ast
import re
import sys
from pathlib import Path

SOURCE=Path(__file__).resolve().parents[1]
KINDS=('.py','.ps1','.cmd','.md','.txt','.json')
# What a build, a film or a voice take needs from outside. Everything else has to be here or in Python itself.
PACKAGES={'numpy','PIL','pyffi','cv2','bpy','bmesh','bpy_extras','mathutils','io_scene_nifly','kokoro_onnx','onnxruntime','soundfile','torch','voxcpm','qwen_tts','phonemizer','espeakng_loader'}
PRIVATE=re.compile(r'(?i)[a-z]:[\\/]+(?:users[\\/]|steamlibrary|ttwvr|code[\\/])|ttwvr-seated')

def strangers(path,ours):
    """Modules that are neither Python's, nor a known package, nor a file of ours."""
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8-sig'))):
        names=[n.name for n in node.names] if isinstance(node,ast.Import) else [node.module] if isinstance(node,ast.ImportFrom) and not node.level else []
        for top in {n.split('.')[0] for n in names}:
            if top not in ours and top not in PACKAGES and top not in sys.stdlib_module_names:yield top

def main():
    faults=[];ours={p.stem for p in SOURCE.rglob('*.py')}|{SOURCE.name}
    for path in SOURCE.rglob('*'):
        if path.suffix not in KINDS or '__pycache__' in path.parts:continue
        name=path.relative_to(SOURCE).as_posix()
        if path.suffix=='.py':faults+=[(name,'needs',top) for top in strangers(path,ours)]
        if path!=Path(__file__).resolve():
            faults+=[(name,n,m[0]) for n,line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(),1) for m in PRIVATE.finditer(line)]
    assert not faults,faults
    print('ok check-stands-alone')

if __name__=='__main__':main()
