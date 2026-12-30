"""Sample local video with FFmpeg and cluster SFace descriptors across frames."""
import subprocess
from contextlib import closing
from . import photo_faces

MAX_GROUPS=120


def frames(path):
    import numpy as np
    # Restrict the demuxers to video containers. Never follow network playlists.
    cmd=['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file',
         '-format_whitelist','mov,matroska,webm,avi','-i',str(path),'-map','0:V:0',
         '-an','-sn','-vf',r"select=isnan(prev_selected_t)+gte(t-prev_selected_t\,1),scale=960:540:force_original_aspect_ratio=decrease,pad=960:540:(ow-iw)/2:(oh-ih)/2",
         '-fps_mode','passthrough','-pix_fmt','bgr24','-f','rawvideo','pipe:1']
    size=960*540*3
    try:
        with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
            try:
                while raw:=proc.stdout.read(size):
                    if len(raw)!=size:
                        raise ValueError('Incomplete video frame.')
                    yield np.frombuffer(raw,np.uint8).reshape(540,960,3)
                if proc.wait():
                    raise ValueError('Could not decode this video. Try MP4, MOV, WebM, MKV or AVI.')
            finally:
                if proc.poll() is None:
                    proc.kill()
    except FileNotFoundError:
        raise ValueError('Install FFmpeg and rebuild the Mac app to process videos.') from None


def group(samples):
    groups=[]
    count=0
    for count,faces in enumerate(samples,1):
        used=set()
        for vector,thumb in faces:
            scores=sorted(((float(vector@g[0]),i) for i,g in enumerate(groups) if i not in used),reverse=True)
            if scores and scores[0][0]>=0.56 and (len(scores)==1 or scores[0][0]-scores[1][0]>=0.06):
                index=scores[0][1]
            else:
                if len(groups)>=MAX_GROUPS:
                    raise ValueError('Too many distinct face previews. Try shorter clips.')
                index=len(groups)
                groups.append((vector,thumb,set()))
            used.add(index)
            groups[index][2].add(count)
    if not count:
        raise ValueError('No video frames could be read.')
    return groups,count


def analyse(path):
    with closing(frames(path)) as images:
        return group(photo_faces.detect(img) for img in images)
