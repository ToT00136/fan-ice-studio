"""从素材库中选择材质和动作，返回可合入 voxel-mv-director 镜头表的字段。"""
from pathlib import Path
import json,argparse,sys

root=Path(__file__).resolve().parent
def load(name):return json.loads((root/name/'manifest.json').read_text('utf-8-sig'))
surfaces=load('材质')['surfaces']
actions=load('动作')['clips']
def select(ids=None,relative=False):
    selected=set(ids or [])
    missing=selected-{row['id'] for row in surfaces+actions}
    if missing:raise ValueError('找不到条目 '+', '.join(sorted(missing)))
    def local(group,file):
        f=root/group/file
        if not f.is_file():raise FileNotFoundError(f)
        return f.relative_to(root).as_posix() if relative else f.resolve().as_posix()
    return {'surfaces':[dict(name=row['id'],**{k:local('材质',row[k]) for k in ('color','normal','arm')}) for row in surfaces if not selected or row['id'] in selected],
            'motion':{a['id']:local('动作',a['file']) for a in actions if not selected or a['id'] in selected}}
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('ids',nargs='*',help='可选素材 ID，默认全部')
    ap.add_argument('--relative',action='store_true',help='路径相对本脚本目录')
    ap.add_argument('--out',type=Path,help='以 UTF-8 写入新 JSON，省略时直接打印')
    args=ap.parse_args()
    result=json.dumps(select(args.ids,args.relative),ensure_ascii=False,indent=2)
    if not args.out:
        sys.stdout.reconfigure(encoding='utf-8')
        print(result)
    else:
        with args.out.open('x',encoding='utf-8') as handle:handle.write(result+'\n')

