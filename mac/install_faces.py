"""Provision the offline Mac build. Executed explicitly, never during chat."""
import hashlib
from pathlib import Path
import sys
from urllib.request import urlopen

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from network_demon.photo_faces import MODELS,WEIGHTS

LICENSES={'face_detection_yunet':'c83b8120c50ccbd4c4f96edf53141bdd566ebb8f8e9227e415326aa1b1aba958',
          'face_recognition_sface':'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30'}

def ensure(name,url,digest):
    path=MODELS/name
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()==digest:
        return
    with urlopen(url,timeout=120) as response:
        data=response.read()
    if hashlib.sha256(data).hexdigest()!=digest:
        raise ValueError('Unexpected checksum for '+name)
    path.write_bytes(data)


if __name__=='__main__':
    MODELS.mkdir(parents=True,exist_ok=True)
    for stem,digest in WEIGHTS.items():
        group=stem.rsplit('_',1)[0]
        folder='opencv/opencv_zoo/main/models/'+group+'/'
        ensure(stem+'.onnx','https://media.githubusercontent.com/media/'+folder+stem+'.onnx',digest)
        ensure(stem+'.LICENSE','https://raw.githubusercontent.com/'+folder+'LICENSE',LICENSES[group])
