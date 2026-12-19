"""Run with blender -b --factory-startup -P blender_campus_game.py"""
import bpy, random, shutil
from pathlib import Path
from math import sin, cos, pi, atan2, hypot
from mathutils import Vector, Euler

root=Path(__file__).resolve().parent
web=root/'static/models'
ue=root/'ue5_package'
for folder in (web,ue): folder.mkdir(exist_ok=True)
random.seed(11)
r=random.uniform
parts={}
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts.clear()
def mesh(c,v,f,smooth=False):
    vs,fs=parts.setdefault((c,smooth),([],[]))
    n=len(vs)
    vs.extend(v)
    fs.extend(tuple(n+i for i in face) for face in f)
def box(c,x,y,z,w,d,h,a=0):
    mesh(c,[(x+i*w*cos(a)/2-j*d*sin(a)/2,y+i*w*sin(a)/2+j*d*cos(a)/2,z+k*h/2)
            for k in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],
         [(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)])
def rings(c,rows,smooth=False,loop=False):
    n=len(rows[0])
    faces=[]
    for j in range(len(rows) if loop else len(rows)-1):
        for i in range(n):
            a,b=j*n,((j+1)%len(rows))*n
            k=(i+1)%n
            faces.append((a+i,a+k,b+k,b+i))
    if not loop: faces.extend([tuple(reversed(range(n))),tuple(range(len(rows)*n-n,len(rows)*n))])
    mesh(c,sum(rows,[]),faces,smooth)
def orbit(n):
    return [2*pi*i/n for i in range(n)]
def ball(c,x,y,z,w,d,h,tilt=0,n=10):
    M=Euler((0,tilt,0)).to_matrix()
    rings(c,[[Vector((x,y,z))+M@Vector((w*cos(t)*cos(u),d*sin(t)*cos(u),h*sin(u))) for t in orbit(n)]
             for u in [-1.56+3.12*j/(n//2) for j in range(n//2+1)]],n>12)
def post(c,x,y,z,h,w,top=None,n=12):
    rings(c,[[(x+rad*cos(t),y+rad*sin(t),a) for t in orbit(n)] for a,rad in [(z,w),(z+h,w if top is None else top)]])
def halo(c,x,y,z,size,tube):
    rings(c,[[(x+(size+tube*cos(b))*cos(a),y+(size+tube*cos(b))*sin(a),z+tube*sin(b)) for a in orbit(48)] for b in orbit(10)],True,True)
def export(name):
    for (c,smooth),(v,f) in parts.items():
        m=bpy.data.meshes.new(name+'_'+c)
        m.from_pydata(v,[],f)
        m.update()
        o=bpy.data.objects.new(m.name,m)
        bpy.context.collection.objects.link(o)
        mat=bpy.data.materials.new('M_'+c)
        mat.use_nodes=True
        node=mat.node_tree.nodes.get('Principled BSDF')
        rgba=[(b/255)**2.2 for b in bytes.fromhex(c)]+[1]
        mat.diffuse_color=rgba
        node.inputs['Base Color'].default_value=rgba
        node.inputs['Roughness'].default_value=.44 if smooth else .79
        if c in [gold,cyan]:
            node.inputs['Emission Color'].default_value=rgba
            node.inputs['Emission Strength'].default_value=1.4
        m.materials.append(mat)
        if smooth:
            for p in m.polygons: p.use_smooth=True
    bpy.ops.export_scene.gltf(filepath=str(web/(name+'.glb')),export_format='GLB',export_yup=True)
    shutil.copy2(web/(name+'.glb'),ue)
    bpy.ops.export_scene.fbx(filepath=str(ue/(name+'.fbx')),object_types={'MESH'},use_triangles=True,add_leaf_bones=False)
gold,cyan='ffcb59','58eaff'
wood,wall,tile,edge,glass='9e5842','ffedcb','147367','55ad8c','38617c'
reset()
box('52c8db',0,0,-.48,155,150,.5)
for _ in range(460):
    box('9ce9e4',r(-40,40),r(-25,32),-.22,r(.15,1.6),.055,.014)
for i in range(36):
    t=2*pi*i/36
    ball(random.choice(['71b4af','619f9c','83c1b3']),45*cos(t),45*sin(t),-1,10,10,r(4,13))
box('b69275',-4,2,-.52,28,32,.88)
box('96ca76',-4,2,-.08,28,32,.16)
for i in range(-12,14):
    for j in range(-12,14):
        if abs(i)<3 or abs(j-2)<3 or (j>6 and abs(i)<6):
            if i<10: box(random.choice(['e5d6bf','eddcc6','f1dfce']),i,j,.013,.993,.993,.03)
for x in [-3.06,3.06]:
    box('fff4d9',x,0,.04,.18,26,.08)
def roof(x,y,z,w,d,h):
    for a,offset in enumerate([0,.18]):
        rows=[]
        for q,u in [(1,0),(.84,.10),(.42,.69),(.32,1)]:
            rows.append([(x+i*w*q/2,y+j*d*q/2,z+u*h+offset) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]])
        rings(tile if a else edge,rows)
    box(edge,x,y,z+h+.21,w*.43,.24,.18)
    for k in [-1,1]:
        ball(edge,x+k*w*.215,y,z+h+.32,.16,.16,.23)
        for l in [-1,1]: ball(tile,x+k*w*.493,y+l*d*.49,z+.18,.24,.18,.33,-k*.65)
def house(x,y,w,d,floors,shop=False):
    for f in range(floors):
        z=f*2.1
        box(wall,x,y,z+1.06,w,d,2.1)
        box('d9ae7e',x,y,z+.14,w+.2,d+.2,.25)
        for i in range(int(w)):
            a=x-w/2+i+.5
            box('ffbf61' if shop else glass,a,y-d/2-.03,z+1.16,.66,.1,1.21)
            box(wood,a,y-d/2-.1,z+1.16,.06,.06,1.26)
            box(wood,a,y-d/2-.1,z+1.43,.69,.06,.08)
        for k in [-1,1]:
            for j in range(int(d)): box(glass,x+k*w/2,y-d/2+j+.5,z+1.08,.1,.68,1.1)
        box(wood,x,y,z+2,w+.35,d+.35,.21)
    roof(x,y,2.1*floors,w+1.3,d+1.2,1.1)
    for k in [-1,1]:
        post(wood,x+k*(w/2-.14),y-d/2-.33,0,2.1*floors,.14)
        if shop: ball(gold,x+k*(w/2-.55),y-d/2-.52,1.62,.23,.23,.35)
    if shop: box(gold,x,y-d/2-.42,1.88,w*.62,.18,.55)
house(0,12,13,4,2)
house(0,11,5,5,3)
roof(0,11,5.12,6.4,6.2,.82)
for i in range(7): box('efdbbc',0,6.7+i*.26,.075*i,5.6,.32,.16)
for x in [-2.25,-1.45,1.45,2.25]:
    post('b84934',x,8.06,.5,3.66,.16)
    post('ffda89',x,8.06,3.74,.32,.23)
box(wood,0,8,3.36,2.55,.23,.82)
house(-8,5,5,4,1,True)
house(-8,-4,4,3,1,True)
for y in (-7,2,11): house(-14,y,5,6,3)
for i in range(39): box('cb8e59',8+i*.255,2,.045,.245,3,.12)
for x in range(10,18):
    for y in [.55,3.45]: post(wood,x,y,-.4,1.12,.085)
for x in [14,17]:
    for y in [.7,3.3]: post(wood,x,y,0,3,.13)
roof(15.5,2,3,5,4.8,1.62)
for side in [-1,1]:
    for y in [-9,-5.8,5.4,9,14]:
        x=side*(6.9 if y<0 else 4.65 if y<8 else 7.6)
        post('704450',x,y,0,3,.25,.12)
        for k in [-1,1]: ball('704450',x+k*.47,y,2.52,.12,.14,.98,k*.64)
        for i in range(42):
            t=i*2.4
            radius=r(.2,2.28)
            ball(random.choice(['ffacca','ffb9d3','ffdae3','f18aaa','ffc3d6']),x+radius*cos(t),y+radius*sin(t),4.62-radius*.55+r(-.61,.78),r(.58,1.17),.95,.78,n=8)
        for i in range(20):
            a,b=x+r(-1.4,1.4),y+r(-1,1)
            ball(random.choice(['4f9e68','68b970','85ce71']),a,b,.24,.53,.41,r(.32,.65),n=8)
            ball('fff4ab',a,b,.65,.105,.105,.12,n=6)
for i in range(440):
    ball('ffaabd',r(-4,4),r(-9,8),.049,.055,.027,.012,n=6)
for i,(x,y) in enumerate([(8,2),(-5,2),(-2,-1),(1.55,6)]):
    post('ac8059',x,y,.03,.09,.82,n=48)
    halo(gold if i%2 else cyan,x,y,.15,.8,.052)
    halo(gold,x,y,.152,.59,.019)
export('wuhan_campus')
reset()
blue,cream,ink='84cff7','fff4e2','152853'
ball(blue,0,0,1.03,.81,.69,.79,n=48)
ball(blue,0,.13,.47,.62,.56,.64,n=36)
ball(cream,0,-.14,.43,.49,.48,.55,n=36)
ball(cream,0,-.31,.865,.716,.444,.444,n=40)
for k in [-1,1]:
    ball(blue,k*.66,0,.47,.18,.16,.38,k*(.88 if k>0 else -1.04),24)
    ball(blue,k*.18,.69,.16,.16,.34,.09,n=20)
    ball('ffffff',k*.355,-.609,1.125,.151,.081,.17,n=32)
    ball(ink,k*.355,-.652,1.124,.126,.068,.142,n=32)
    ball('ffffff',k*.355-.036,-.716,1.18,.037,.017,.036,n=20)
    ball('80b5ff',k*.355+.03,-.706,1.054,.038,.012,.019,n=16)
    ball('405178',k*.355,-.562,1.363,.058,.03,.029,n=18)
    ball('ff9c92',k*.516,-.624,.931,.105,.042,.068,n=24)
ball('75283a',0,-.751,.909,.224,.042,.119,n=32)
ball('ff675e',0,-.783,.862,.128,.02,.055,n=20)
post('ffffff',.136,-.795,.898,.079,.001,.044,20)
ball(blue,0,-.695,1.033,.267,.167,.146,n=36)
export('tuntun_3d')
(root/'.runtime/blender-version.txt').write_text(bpy.app.version_string)

