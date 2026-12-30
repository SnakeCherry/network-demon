"""Build a local Finder launcher using this Mac's offline runtime."""
import argparse
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
if not (Path(sys.prefix)/'pyvenv.cfg').is_file() or sys.version_info[:2] != (3,13):
    raise SystemExit('Build with uv run --locked python mac/build.py')
parser=argparse.ArgumentParser()
parser.add_argument('--faces',action='store_true')
faces=parser.parse_args().faces
if faces:
    import cv2
out=ROOT/'runs'/('faces' if faces else '')/'The Networker.app'
contents=out/'Contents'
resources=contents/'Resources'
binary=contents/'MacOS'/'TheNetworker'
binary.parent.mkdir(parents=True,exist_ok=True)
resources.mkdir(parents=True,exist_ok=True)
for package in ('the_networker','mobile'):
    shutil.copytree(ROOT/package,resources/package,dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
models=ROOT/'runs/face-models'
if faces:
    shutil.copytree(models,resources/'face-models',dirs_exist_ok=True)
elif (resources/'face-models').is_dir():
    shutil.rmtree(resources/'face-models')
server=shutil.which('llama-server') or next(Path('/nix/store').glob('*-llama-cpp-*/bin/llama-server'),'llama-server')
runtime=dict(path=os.environ['PATH'],server=str(server),rules=os.environ.get('ND_RULES',str(ROOT/'contact-rules.local.json')),
             python=sys.executable)
(resources/'Runtime.plist').write_bytes(plistlib.dumps(runtime))
info=dict(CFBundleName='The Networker',CFBundleExecutable=binary.name,
          CFBundleIdentifier='local.thenetworker.workspace',CFBundleShortVersionString='3.9',
          CFBundleVersion='39',CFBundlePackageType='APPL',LSUIElement=True,
          CFBundleIconFile='Network.icns',NSHighResolutionCapable=True)
(contents/'Info.plist').write_bytes(plistlib.dumps(info))
def run(*args):
    subprocess.run(args,check=True)
icons=ROOT/'runs/Network.iconset'
icons.mkdir(exist_ok=True)
for size in [16,32,128,256,512]:
    for scale in [1,2]:
        n=str(size*scale)
        name=f'icon_{size}x{size}'+('@2x' if scale==2 else '')+'.png'
        run('sips','-z',n,n,'mobile/icon.png','--out',icons/name)
run('iconutil','-c','icns',icons,'-o',resources/'Network.icns')
run('swiftc','mac/Launcher.swift','-o',binary)
run('codesign','--force','--sign','-',out)
run('codesign','--verify','--strict',out)
print(out)
