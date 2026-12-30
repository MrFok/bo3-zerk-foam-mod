"""Cosmetic flight model using the Relay atlas."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from build import new_bone, xm
from geometry import Modeler


def generate():
    # Relay-24 packs foam, rubber and orange ABS across the second atlas row.
    geo = Modeler(False, tiles={
        'azure': (0,256,256,256),
        'navy': (512,256,256,256),
        'fire': (256,256,256,256),
    })
    geo.lathe(0,0,0,[(-8.9,.42),(-8.9,.77),(-8.87,.8),(-1.56,.8),
                     (-1.53,.77),(-1.53,.39),(-8.87,.39)],'azure',count=24,hollow=True)
    geo.lathe(0,0,0,[(-8.82,.385),(-1.55,.385),(-1.55,.36),(-8.82,.36)],
              'navy',count=24,hollow=True)
    geo.lathe(0,0,0,[(-1.54,.75),(-1.46,.81),(-.61,.81),(-.36,.77),
                     (-.18,.65),(-.07,.47),(-.015,.26),(0,.09)],'fire',count=24)
    model = xm.Model()
    model.bones = [new_bone('tag_origin',-1,(0,0,0))]
    model.materials = [xm.Material('fd_relay18','Phong',{'color':'fd_relay18_c.tga'})]
    model.meshes = geo.meshes
    for vertex in geo.mesh.verts:
        vertex.offset = tuple(v*0.45 for v in vertex.offset)
        vertex.weights = [(0,1.0)]
    path = HERE.parent/'bo3/model_export/fd/fd_dart.XMODEL_BIN'
    path.parent.mkdir(parents=True,exist_ok=True)
    model.WriteFile_Bin(str(path),version=6)


if __name__ == '__main__':
    generate()
