"""Local entry point for $fan-ice-mv. Downloads occur only for explicit asset commands."""
import argparse, sys, shutil, os, subprocess, importlib.metadata, json
from pathlib import Path
HERE=Path(__file__).resolve().parent
# A machine-local installation may point the launcher at an already verified
# interpreter. The portable copy carries no executable path or private media.
runtime={}
home=Path(os.environ.get("CODEX_HOME",Path.home()/".codex"))
if HERE.resolve()==(home/"skills"/"fan-ice-mv"/"scripts").resolve():
    profile=HERE/"runtime.local.json"
    if profile.is_file():runtime=json.loads(profile.read_text("utf-8-sig"))
MODES={'direct':'studio.py','motion':'mocap.py','assets':'asset_lookup.py','beats':'rhythm.py','inspect':'inspect_mv.py','light':'lighting.py','edit':'cine.py','index':'index_mv.py'}
def blender(override=None):
    if override:return str(Path(override).expanduser())
    if os.getenv('BLENDER_EXE'):return os.environ['BLENDER_EXE']
    if runtime.get("blender") and Path(runtime["blender"]).is_file():return runtime["blender"]
    if shutil.which('blender'):return shutil.which('blender')
    pf=Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Blender Foundation'
    return next((str(q)for q in sorted(pf.glob('Blender */blender.exe'),reverse=True)),None)
def doctor():
    results={'python':sys.executable,'blender':blender(),'modules':{},'Gl43':None,'local_example':runtime.get('example')}
    for name in ['numpy','scipy','imageio-ffmpeg','opencv-python-headless','opencv-python','skia-python','moderngl']:
        try:results['modules'][name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:results['modules'][name]=None
    try:
        import moderngl as gl
        import cine
        ctx=gl.create_standalone_context(require=430)
        op=cine.Blend(ctx)
        results['Gl43']=ctx.info['GL_RENDERER']
        results['shaders']=list(cine.NAMES)
        ctx.release()
    except Exception as ex:results['graphics_error']=str(ex)
    print(json.dumps(results,ensure_ascii=False,indent=2))
def main(argv):
    if not argv or argv[0] in ('-h','--help'):
        print("""fan-ice-mv  |  time is in seconds except where beats are specified
  mv.py doctor
  mv.py direct plan.json --out prepared [--movie movie.mp4 --index review.html]
  mv.py assets search pavement --type textures --cache catalog
  mv.py assets fetch --type models --id tea_set_01 --out props/tea --plan
  mv.py inspect reference.mp4 --out atlas --interval .5 [--times 1.25 1.65]
  mv.py beats track.wav --out analysis [--bpm 123 --offset 0]
  mv.py light video.mp4 --out review [--times 1 2 --look rain --render]
  mv.py motion dance.bvh --out steps.npz [--skip 1]
  mv.py mesh actor.blend --out export [--blender PROGRAM --views]
  mv.py edit --list
  mv.py edit score.json --out movie.mp4
  mv.py index movie.mp4 --score score.json --out review.html
Use COMMAND --help for details. For mesh, supply Blender with --blender or BLENDER_EXE.""")
        return 0
    name=argv[0]
    env=runtime.get("python")
    if env and not os.getenv("VOXEL_MV_USE_ACTIVE") and Path(env).is_file() and not os.path.samefile(env,sys.executable):
        return subprocess.run([env,'-B','-X','utf8',str(Path(__file__).resolve()),*argv],check=False).returncode
    if name=='doctor':
        doctor()
        return 0
    if name=='mesh':
        ps=argparse.ArgumentParser(description="Export a locally supplied Blender model")
        ps.add_argument("scene",type=Path)
        ps.add_argument("--blender")
        ps.add_argument("--out",required=True,type=Path)
        ps.add_argument("--views",action="store_true")
        ps.add_argument("--view-style",choices=("neutral","dark"),default="neutral")
        ps.add_argument("--unknown-part",choices=("error","skip"),default="error")
        a=ps.parse_args(argv[1:]);app=blender(a.blender)
        if not a.scene.is_file():ps.error("Input .blend missing")
        if not app:ps.error("Supply --blender or BLENDER_EXE")
        if a.out.exists() and (not a.out.is_dir() or any(a.out.glob(a.scene.stem+'*'))):ps.error("Use a fresh export destination")
        args=[app,'--disable-autoexec','-b',str(a.scene.resolve()),'--python-exit-code','1','-P',str(HERE/'blender_mesh.py'),'--','--out',str(a.out.resolve()),'--view-style',a.view_style,'--unknown-part',a.unknown_part]
        if a.views:args.append('--views')
    elif name in MODES:
        args=[sys.executable,'-B','-X','utf8',str(HERE/MODES[name]),*argv[1:]]
    else:raise SystemExit('No such command: '+name)
    return subprocess.run(args,check=False).returncode
if __name__=='__main__':
    raise SystemExit(main(sys.argv[1:]))


