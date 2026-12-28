"""Record the lines nobody recorded, with the shared cast of made voices: python -m wastes.classic.studio fallout-1 [--people tycho] [--minutes 10]

The voices are OpenNV's (art/voices), the way of speaking them is the one OpenNV uses while it runs, only with more care per
line. Nothing leaves this computer. It stops by itself when the card or the memory is needed elsewhere, and carries on
where it was the next time. Afterwards: python -m wastes.classic.voices fallout-1
"""
import argparse,ctypes,json,random,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class Memory(ctypes.Structure):_fields_=[('n',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ('all','free','page','pagefree','virt','virtfree','ext')]
def free():
    """Free memory in GB, or what Windows can still promise when that is less: it refuses a big model by the second number."""
    m=Memory();m.n=ctypes.sizeof(m);ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m));return min(m.free,m.pagefree)/2**30
def record(listing,minutes):
    sys.path.insert(0,str(ROOT));from wastes.crosscountry import booth
    refs=booth.prepare();rows=[r for r in json.loads(Path(listing).read_text(encoding='utf8')) if not Path(r['path']).is_file()]
    import numpy as np,soundfile as sf,torch
    from voxcpm import VoxCPM
    torch.set_num_threads(4)
    if torch.cuda.mem_get_info()[0]<7*2**30:raise SystemExit('The graphics card is busy.')
    voice=VoxCPM(str(booth.STUDIO/'Vox'),enable_denoiser=False,zipenhancer_model_path=None,optimize=False,device='cuda');rate=voice.tts_model.sample_rate;begin=time.monotonic();said=0;done=0
    with torch.inference_mode():
        for r in rows:
            torch.cuda.empty_cache()      # What the last line left behind is ours, not somebody else's.
            if time.monotonic()-begin>minutes*60 or free()<1.5 or torch.cuda.mem_get_info()[0]<.7*2**30:print('stopping early to leave room');break
            ref=str(booth.CAST/(r['voice']+'.wav'));random.seed(r['seed']);np.random.seed(r['seed']);torch.manual_seed(r['seed'])
            y=np.asarray(voice.generate(text=r['text'],reference_wav_path=ref,prompt_wav_path=ref,prompt_text=refs[r['voice']]['text'],cfg_value=2.,inference_timesteps=12,max_len=max(260,len(r['text'])*3),retry_badcase=False)).reshape(-1)
            # A take far too long for its words has lost the thread; the quick voice is better than that.
            long=len(y)/rate/max(1.2,len(r['text'])/14)
            if not np.isfinite(y).all() or abs(y).max()<.002 or long>2.6:print('bad take',r['script'],round(long,1),r['text'][:50],flush=True);continue
            out=Path(r['path']);out.parent.mkdir(exist_ok=True,parents=True);part=out.with_suffix('.part');sf.write(part,y,rate,subtype='PCM_16',format='WAV');part.replace(out);said+=len(y)/rate;done+=1
            if done%25==0:print(done,'of',len(rows),round(said),'s of speech in',round(time.monotonic()-begin),'s',flush=True)
    print('recorded',done,'of',len(rows),round(said),'s of speech in',round(time.monotonic()-begin),'s',flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('campaign');a.add_argument('--people',nargs='*',default=());a.add_argument('--minutes',type=float,default=60);a.add_argument('--list');a.add_argument('--need',type=float,default=6);a=a.parse_args()
    if a.list:record(a.list,a.minutes);raise SystemExit
    from .voices import script_for_studio
    from ..crosscountry import booth
    store,rows=script_for_studio(a.campaign);rows=[r for r in rows if not a.people or r['script'] in a.people];rows.sort(key=lambda r:(r['script'] not in ('tycho','killian','gizmo'),r['script']));print(len(rows),'lines,',sum(Path(r['path']).is_file() for r in rows),'already recorded')
    if free()<a.need:raise SystemExit(f'Only {free():.1f} GB of memory is free; the studio needs {a.need:.0f}.')
    listing=store/'studio.json';listing.write_text(json.dumps(rows),encoding='utf8')
    raise SystemExit(subprocess.run([str(booth.STUDIO/'python/Scripts/python.exe'),'-B',str(Path(__file__)),a.campaign,'--list',str(listing),'--minutes',str(a.minutes)]).returncode)
