"""Blender background renderer. Supply a master PNG or one corresponding print PNG."""
import argparse
from pathlib import Path
import sys
import bpy
from mathutils import Vector

def material(name,color,roughness,art=None,ratio=1):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    nodes=m.node_tree.nodes
    bs=nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Roughness'].default_value=roughness
    if art:
        tex=nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(str(art),check_existing=True)
        tex.extension='EXTEND'
        coords=nodes.new('ShaderNodeTexCoord')
        mapping=nodes.new('ShaderNodeMapping')
        scale=tex.image.size[0]/tex.image.size[1]/ratio
        mapping.inputs['Scale'].default_value=(1,scale,1)
        mapping.inputs['Location'].default_value=(0,(1-scale)/2,0)
        if art.stem.endswith(('postcard','fridge_magnet','tote_bag')):
            u,v=tex.image.size
            mapping.inputs['Scale'].default_value=(1-71/u,1-71/v,1)
            mapping.inputs['Location'].default_value=(35.5/u,35.5/v,0)
        for a,b in [(coords.outputs['UV'],mapping.inputs[0]),(mapping.outputs[0],tex.inputs[0]),(tex.outputs['Color'],bs.inputs['Base Color'])]:
            m.node_tree.links.new(a,b)
    return m

def block(name,x,y,z,w,h,t,mat,radius):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z))
    obj=bpy.context.object
    obj.name=name
    obj.dimensions=(w,h,t)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.data.materials.append(mat)
    bevel=obj.modifiers.new('Rounded edges','BEVEL')
    bevel.width=radius
    bevel.segments=6
    return obj

def render(pid,art,dest):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.render.engine='CYCLES'
    scene.cycles.samples=32
    scene.render.resolution_x=1400
    scene.render.resolution_y=1400
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    bag=pid=='tote_bag'
    w,h,t={'postcard':(0.148,0.100,0.00065),'tote_bag':(0.34,0.38,0.009),'fridge_magnet':(0.070,0.050,0.004)}[pid]
    rough=.17 if pid=='fridge_magnet' else .85
    body=material('Cotton' if bag else 'Paper or enamel',(.86,.76,.59),rough)
    block(pid,0,0,t/2,w,h,t,body,t*.43)
    if bag:
        for z in (.002,.006):
            curve=bpy.data.curves.new('Handle','CURVE')
            curve.dimensions='3D'
            curve.bevel_depth=.009
            curve.bevel_resolution=4
            spline=curve.splines.new('BEZIER')
            spline.bezier_points.add(4)
            for point,(x,y) in zip(spline.bezier_points,[(-.09,.17),(-.084,.285),(0,.337),(.084,.285),(.09,.17)]):
                point.co=(x,y,z+.008)
                point.handle_left_type=point.handle_right_type='AUTO'
            handle=bpy.data.objects.new('Canvas handle',curve)
            scene.collection.objects.link(handle)
            curve.materials.append(body)
        w,h=0.24,0.28
    bpy.ops.mesh.primitive_plane_add(size=1,location=(0,0,t+.00002))
    face=bpy.context.object
    face.name='Print UV'
    edge=0 if bag else t*.86
    face.scale=(w-edge,h-edge,1)
    face.data.materials.append(material('Artwork',(.8,.8,.8),rough,art,w/h))
    block('Studio',0,0,-.01,5,5,.02,material('Stone',(.36,.42,.38),.9),.002)
    target=Vector((0,.072 if bag else 0,0))
    span=.68 if bag else w*1.4
    def aim(obj):
        obj.rotation_euler=(target-obj.location).to_track_quat('-Z','Y').to_euler()
    for pos,power in [((-1,-1,2),55),((1,.3,1.5),22),((0,1,1),12)]:
        bpy.ops.object.light_add(type='AREA',location=target+Vector(pos)*span)
        lamp=bpy.context.object
        lamp.data.energy=power*span**2
        lamp.data.size=span*1.1
        aim(lamp)
    bpy.ops.object.camera_add(location=target+Vector((.43,-.74,2))*span)
    scene.camera=bpy.context.object
    aim(scene.camera)
    scene.camera.data.type='ORTHO'
    scene.camera.data.ortho_scale=span
    scene.render.filepath=str(dest/(pid+'.png'))
    bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--artwork',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--product',choices=['postcard','tote_bag','fridge_magnet','all'],default='all')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    args.output_dir.mkdir(parents=True,exist_ok=True)
    for product in (['postcard','tote_bag','fridge_magnet'] if args.product=='all' else [args.product]):
        render(product,args.artwork.resolve(),args.output_dir.resolve())

