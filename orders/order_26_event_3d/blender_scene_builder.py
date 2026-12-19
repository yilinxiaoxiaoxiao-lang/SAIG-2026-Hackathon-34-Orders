"""Export a standalone Blender program with an embedded, pre-typeset watermark."""
import base64, io, json, os, shutil, socket, subprocess, threading
from pathlib import Path

PROGRAM = r'''
import bpy, sys, math, json, base64, tempfile, struct, zlib
import numpy as np
from mathutils import Vector
from pathlib import Path

def build():
    plan=json.loads(DATA)
    target=Path(OUTPUT) if OUTPUT else Path(globals().get("__file__") or bpy.path.abspath("//blender_scene.py")).resolve().parent
    scene=bpy.data.scenes.new("Hummingbird "+plan["plan_id"])
    scene.world=bpy.data.worlds.new("Dusk")
    scene.world.color=(.16,.21,.25)
    scene.render.engine="CYCLES"
    scene.render.threads_mode="FIXED"
    scene.render.threads=8
    scene.cycles.samples=8
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1440
    scene.render.resolution_y=900
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGBA"
    scene.render.image_settings.color_depth="8"
    mats={}
    def link(name,data,pos):
        obj=bpy.data.objects.new(name,data)
        scene.collection.objects.link(obj)
        obj.location=pos
        return obj
    def box(name,x,y,z,w,d,h,color):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata([(i*w,-j*d,k*h) for k in range(2) for j in range(2) for i in range(2)],[],[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)])
        obj=link("GEO-"+name,mesh,(x,-y,z))
        if color not in mats:
            mat=bpy.data.materials.new(color)
            mat.use_nodes=True
            shader=mat.node_tree.nodes.get("Principled BSDF")
            rgb=tuple((int(color[i:i+2],16)/255)**2.2 for i in (1,3,5))+(1,)
            shader.inputs["Base Color"].default_value=rgb
            metal=color in ("#293b44","#8297ae","#edb86d")
            shader.inputs["Metallic"].default_value=.82 if metal else .02
            shader.inputs["Roughness"].default_value=.26 if metal else .52
            if color in ("#b06a41","#cfac82"):
                nodes=mat.node_tree.nodes
                links=mat.node_tree.links
                noise=nodes.new("ShaderNodeTexNoise")
                noise.inputs["Scale"].default_value=9
                mapping=nodes.new("ShaderNodeMapping")
                mapping.inputs["Scale"].default_value=(1,6,16)
                links.new(nodes.new("ShaderNodeTexCoord").outputs["Generated"],mapping.inputs[0])
                links.new(mapping.outputs[0],noise.inputs[0])
                ramp=nodes.new("ShaderNodeValToRGB")
                ramp.color_ramp.elements[0].color=(.13,.045,.016,1)
                ramp.color_ramp.elements[1].color=(.93,.55,.21,1)
                links.new(noise.outputs[0],ramp.inputs[0])
                links.new(ramp.outputs[0],shader.inputs["Base Color"])
            if color in ("#113e4b","#ffda87","#6ce6f5"):
                (shader.inputs.get("Emission Color") or shader.inputs["Emission"]).default_value=rgb
                shader.inputs["Emission Strength"].default_value=3
            mats[color]=mat
        mesh.materials.append(mats[color])
        bevel=obj.modifiers.new("Edge","BEVEL")
        bevel.width=min(.018,min(w,d,h)/5)
        bevel.segments=2
        return obj
    b=plan["brief"]
    L,W,H=b["length_m"],b["width_m"],b["height_m"]
    market=plan["market"]
    scene.world.use_nodes=True
    world=scene.world.node_tree.nodes["Background"]
    world.inputs["Color"].default_value=(.55,.79,1,1) if market else (.32,.43,.58,1)
    world.inputs["Strength"].default_value=.85 if market else .45
    (target/"renderer_version.txt").write_text(bpy.app.version_string,encoding="utf8")
    box("Floor",0,0,-.16,L,W,.16,"#e0d5be" if market else "#c9d4df")
    for i in range(1,int(L)):
        box("Joint",i,0,0,.009,W,.002,"#8297ae")
    for i in range(1,int(W)):
        box("Joint",0,i,0,L,.009,.002,"#8297ae")
    if market:
        box("Bank",-40,0,-.45,L+80,W+40,.22,"#b8b5a7")
        box("River",-60,-45,-.48,L+120,45,.1,"#52afbf")
        for i in range(-16,32):
            box("City",i*1.8,-32,0,1.65,2,2+5*abs(math.cos(i*7)),"#96afbf")
        for i in range(int(L)+1):
            box("Rail",i,0,0,.04,.04,1.04,"#293b44")
        for h in (.38,.7,1.04):
            box("Rail",0,0,h,L,.05,.04,"#293b44")
    else:
        box("Wall",0,-.14,0,L,.14,H,"#8498ac")
        for i in range(int(L)):
            box("Fin",i,0,0,.045,.08,H,"#293b44")
            if i%4==0:
                box("LED",i+.06,0,0,.045,.06,H,"#6ce6f5")
        for i in range(int(W)):
            box("Window",L,i,0,.05,.97,H,"#cfeafe")
            box("Frame",L,i,0,.09,.05,H,"#293b44")
        box("Lintel",0,0,H-.24,L,.16,.17,"#ffda87")
    shell=list(scene.objects)
    def light(pos,energy,size,color):
        data=bpy.data.lights.new("Softbox","AREA")
        data.energy=energy
        data.size=size
        data.color=color
        lamp=link("Light",data,pos)
        lamp.rotation_euler=(Vector((L/2,-W/2,1))-lamp.location).to_track_quat("-Z","Y").to_euler()
    for row in plan["scene"]:
        obj=box(*row)
        if row[0]=="P01" and row[-1] in ("#6ce6f5","#edb86d") and abs(row[6]-.26)<.01:
            # Alternating diagonal braces across the overhead truss.
            r=plan["points"][0]
            axis=1 if r["rotation"]%180 else 0
            span=(r["depth"] if axis else r["width"])/12
            index=round((row[axis+1]-r["xy"[axis]])/span)
            obj.scale.z=math.hypot(span,row[6])/row[6]
            obj.rotation_euler[1-axis]=math.atan2(span,row[6])*(-1 if index%2 else 1)
            if index%2: obj.location[axis]+=span*(-1 if axis else 1)
        if row[-1]=="#ffda87":
            light((row[1],-row[2],row[3]-.05),65,.35,(1,.62,.28))
    if market:
        import bmesh
        for r in plan["points"]:
            if r["point_id"] not in ("P06","P07","P08","P05"): continue
            x,y=r["x"]+.28,r["y"]+r["depth"]-.28
            box("Pot",x-.18,y-.18,0,.36,.36,.48,"#b06a41")
            for i in range(9):
                mesh=bpy.data.meshes.new("Leaf")
                bm=bmesh.new()
                bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
                bm.to_mesh(mesh)
                bm.free()
                obj=link("GEO-Leaf",mesh,(x,-y,.7+i*.035))
                obj.scale=(.11,.05,.42)
                obj.rotation_euler=(.65,0,i*2.4)
                mesh.materials.append(mats["#177161"])
    decor=[o for o in scene.objects if o not in shell]
    light((L*.5,2,H+3),L*W*22,L*.55,(.79,.88,1))
    light((L*.35,-W*.65,H+4),L*W*36,max(L,W)*.65,(1,.84,.69))
    light((L*.92,-W*.3,H+2),L*W*14,W*.6,(.7,.84,1))
    cam=link("Overview",bpy.data.cameras.new("Camera"),(L*.5+12,-W*.5-28,H*.4+22))
    cam.rotation_euler=(Vector((L*.5,-W*.5,H*.4))-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="ORTHO"
    cam.data.ortho_scale=max(L+.43*W,1.6*(.64*W+.27*L+.8*H))*1.15
    scene.camera=cam
    if "--preview" in sys.argv or "--survey" in sys.argv:
        def shot(name,pos,aim,scale=None):
            cam.location=pos
            cam.rotation_euler=(Vector(aim)-Vector(pos)).to_track_quat("-Z","Y").to_euler()
            cam.data.type="ORTHO" if scale else "PERSP"
            if scale: cam.data.ortho_scale=scale
            else: cam.data.lens=26
            scene.render.filepath=str(target/(name+".png"))
            bpy.ops.render.render(write_still=True,scene=scene.name)
        for o in decor: o.hide_render=True
        pos=(L*.5,-W-L*.79,H*1.12)
        aim=(L*.5,-W*.5,1.25)
        if "--preview" in sys.argv:
            shot("empty",pos,aim)
        if "--survey" in sys.argv or "--preview" in sys.argv:
            # Include the entrance and side boundaries outside the overview cutaway.
            edges=[]
            def edge(*args):
                edges.append(box(*args))
            if market:
                for x in (0,L):
                    for y in (2,W-2):
                        edge("Planter",x-.45,y,0,.9,1.8,.55,"#8498ac")
                        edge("Hedge",x-.39,y+.06,.55,.78,1.68,.5,"#177161")
                for x in (L/2-2,L/2+2):
                    edge("Bollard",x,W,0,.18,.18,.92,"#293b44")
                    edge("Lamp",x,W,.92,.18,.18,.1,"#ffda87")
            else:
                edge("West",-.15,0,0,.15,W,H,"#8498ac")
                for y in range(int(W)):
                    edge("Trim",0,y,0,.06,.04,H,"#293b44")
                for x in (0,L/2+2):
                    edge("Rear",x,W,0,L/2-2,.14,H,"#8498ac")
                for x in range(4):
                    edge("Door",L/2-2+x,W,0,.96,.09,3,"#cfeafe")
                edge("Header",L/2-2,W,3,4,.14,H-3,"#293b44")
                edge("Exit",L/2-.45,W-.04,3.1,.9,.06,.25,"#6ce6f5")
                for y in range(2,int(W),3):
                    edge("Beam",0,y,H-.2,L,.16,.2,"#293b44")
                    for x in (2,L-2):
                        edge("Anchor",x,y,H-.52,.1,.1,.35,"#edb86d")
            shot("empty_back",(L*.48,-.65,2.5),(L*.5,-W,1.45))
            shot("empty_left",(L*.47,-W*.91,2.2),(0,-W*.32,1.45))
            shot("empty_right",(L*.56,-W*.86,1.7),(L,-W*.35,1.15 if market else H*.61))
            if "--survey" in sys.argv:
                return
            for obj in edges: obj.hide_render=True
        for o in decor: o.hide_render=False
        shot("arranged",pos,aim)
        for o in shell:
            if not o.name.startswith(("GEO-Floor","GEO-Joint")): o.hide_render=True
        scene.render.resolution_x=960
        scene.render.resolution_y=600
        scene.cycles.samples=4
        shot("front",(L/2,-W-30,1.8),(L/2,-W/2,1.8),max(L,H*1.6)*1.12)
        shot("top",(L/2,-W/2,40),(L/2,-W/2,0),max(L,W*1.6)*1.15)
        shot("side",(L+30,-W/2,1.8),(L/2,-W/2,1.8),max(W,H*1.6)*1.15)
        return
    # Export only the generated venue, even when run inside an open Blender file.
    previous_scene=bpy.context.window.scene
    try:
        bpy.context.window.scene=scene
        bpy.context.view_layer.update()
        result=bpy.ops.export_scene.gltf(filepath=str(target/"scene.glb"), export_format='GLB',
            use_active_scene=True, export_apply=True, export_animations=False)
        if 'FINISHED' not in result:
            raise RuntimeError("GLB 导出失败")
    finally:
        bpy.context.window.scene=previous_scene
    if "--glb-only" in sys.argv:
        return
    with tempfile.TemporaryDirectory() as tmp:
        raw=Path(tmp)/"raw.png"
        mark=Path(tmp)/"mark.png"
        mark.write_bytes(base64.b64decode(MARK))
        scene.render.filepath=str(raw)
        bpy.ops.render.render(write_still=True,scene=scene.name)
        pic=bpy.data.images.load(str(raw),check_existing=False)
        layer=bpy.data.images.load(str(mark),check_existing=False)
        def pixels(image):
            arr=np.empty(1440*900*4,dtype=np.float32)
            image.pixels.foreach_get(arr)
            return arr.reshape(-1,4)
        a,m=pixels(pic),pixels(layer)
        a[:,:3]=a[:,:3]*(1-m[:,3:])+m[:,:3]*m[:,3:]
        a[:,3]=1
        pic.pixels.foreach_set(a.ravel())
        pic.update()
        pic.save()
        buf=raw.read_bytes()
        def chunk(kind,body):
            return struct.pack(">I",len(body))+kind+body+struct.pack(">I",zlib.crc32(kind+body))
        metadata=chunk(b"iTXt",b"watermark\0\0\0\0\0"+plan["watermark"].encode())+chunk(b"tEXt",b"is_concept_only\0true")
        dest=target/"blender_render.png"
        dest.write_bytes(buf[:33]+metadata+buf[33:])
        scene.render.filepath=str(dest)
        bpy.data.images.remove(pic)
        bpy.data.images.remove(layer)
        print("Saved",dest)
build()
'''
def export(plan,out):
    from renderer import overlay
    buf=io.BytesIO()
    overlay((1440,900)).save(buf,format="PNG")
    data=json.dumps({k:plan[k] for k in ("plan_id","brief","scene","watermark","market","points","bom")},ensure_ascii=False)
    header=f"DATA={data!r}\nMARK={base64.b64encode(buf.getvalue())!r}\nOUTPUT=globals().get('OUTPUT','')\n"
    (out/"blender_scene.py").write_text(header+PROGRAM,encoding="utf8")

def status():
    launcher=Path(os.environ.get("LOCALAPPDATA",""))/"Microsoft/WindowsApps/blender-launcher.exe"
    exe=str(launcher) if launcher.is_file() else shutil.which("blender")
    for drive in ["C:","D:","E:","G:","H:"]:
        if exe:
            break
        for pattern in ["Program Files/Blender Foundation/Blender */blender.exe","Blender*/blender.exe","SteamLibrary/steamapps/common/Blender/blender.exe","软件/Blender*/blender.exe","Apps/Blender*/blender.exe","Tools/Blender*/blender.exe"]:
            found=next(Path(drive+"/").glob(pattern),None)
            if found:
                exe=str(found)
                break
    try:
        with socket.create_connection(("127.0.0.1",9876),timeout=.35):
            mcp=True
    except OSError:
        mcp=False
    return dict(executable=exe,mcp=mcp,available=bool(exe or mcp))

lock=threading.Lock()
jobs={}
def render(folder):
    cfg=status()
    script=folder/"blender_scene.py"
    command='blender -b --factory-startup -P blender_scene.py'
    if not cfg["available"]:
        return dict(status="unavailable",message="未发现 Blender，请下载脚本后在其所在目录执行",command=command)
    def run():
        target=folder/"blender_render.png"
        previous=target.stat().st_mtime_ns if target.exists() else None
        try:
            if cfg["executable"]:
                with (folder/"blender.log").open("w",encoding="utf8") as log:
                    subprocess.run([cfg["executable"],"-b","--factory-startup","--python-exit-code","1","-P",str(script)],cwd=folder,timeout=600,check=True,stdout=log,stderr=subprocess.STDOUT)
            else:
                code=f"exec(compile(open({str(script)!r},encoding='utf8').read(),'scene','exec'),{{'OUTPUT':{str(folder)!r}}})"
                with socket.create_connection(("127.0.0.1",9876),timeout=600) as sock:
                    sock.sendall(json.dumps(dict(type="execute_code",params={"code":code})).encode())
                    reply=sock.recv(65536)
                    if not reply or b'"error"' in reply:
                        raise RuntimeError("MCP 未成功执行")
            if not target.is_file() or target.stat().st_mtime_ns==previous:
                raise RuntimeError("未生成文件")
            import engine
            plan=engine.read(folder/"plan.json")
            if not (folder/"scene.glb").is_file():
                raise RuntimeError("未生成 GLB")
            plan["downloads"]["scene.glb"]=f"/api/plans/{folder.name}/download/scene.glb"
            plan["rendered"]=True
            engine.dump(folder/"plan.json",plan)
            engine.package(folder)
            jobs[folder.name]="done"
        except Exception as exc:
            jobs[folder.name]="failed"
            (folder/"render_error.txt").write_text(str(exc),encoding="utf8")
        finally:
            lock.release()
    if not lock.acquire(False):
        return dict(status="busy",message="已有任务正在渲染")
    jobs[folder.name]="running"
    threading.Thread(target=run,daemon=True).start()
    return dict(status="running",message="已提交本机渲染，请稍候")

