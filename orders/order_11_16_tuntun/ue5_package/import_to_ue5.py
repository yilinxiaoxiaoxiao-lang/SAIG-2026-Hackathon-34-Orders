"""UE Editor > File > Execute Python Script. Run in a fresh empty level."""
from pathlib import Path
import unreal as u

SOURCE = Path(__file__).resolve().parent
DEST = "/Game/TuntunCampus"
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
tools = u.AssetToolsHelpers.get_asset_tools()


def import_mesh(name):
    path = f"{DEST}/{name}/{name}"
    if u.EditorAssetLibrary.does_asset_exist(path):
        mesh = u.load_asset(path)
        if not isinstance(mesh, u.StaticMesh):
            raise RuntimeError("Asset name occupied: " + path)
        return mesh
    options = u.FbxImportUI()
    options.set_editor_property("automated_import_should_detect_type", False)
    options.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
    options.set_editor_property("import_as_skeletal", False)
    options.set_editor_property("import_mesh", True)
    options.set_editor_property("import_materials", True)
    options.set_editor_property("import_textures", True)
    data = options.get_editor_property("static_mesh_import_data")
    data.set_editor_property("combine_meshes", True)
    data.set_editor_property("auto_generate_collision", False)
    data.set_editor_property("convert_scene", True)
    data.set_editor_property("convert_scene_unit", True)
    task = u.AssetImportTask()
    for key, value in dict(filename=str(SOURCE/(name+".fbx")), destination_path=DEST+"/"+name,
                           destination_name=name, automated=True, save=True,
                           replace_existing=False, options=options, factory=u.FbxFactory()).items():
        task.set_editor_property(key, value)
    tools.import_asset_tasks([task])
    meshes = [obj for obj in task.get_objects() if isinstance(obj, u.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"{name}: expected one combined static mesh. Check FBX importer settings.")
    return meshes[0]


def spawn(cls, label, location, pitch=0, yaw=0):
    obj = actors.spawn_actor_from_class(cls, u.Vector(*location), u.Rotator(pitch=pitch,yaw=yaw,roll=0))
    if not obj:
        raise RuntimeError("Could not place "+label)
    obj.set_actor_label("Tuntun_"+label)
    return obj


def main():
    if any(a.get_actor_label().startswith("Tuntun_") for a in actors.get_all_level_actors()):
        raise RuntimeError("Tuntun actors already present. Open an empty level.")
    campus, pet = map(import_mesh, ("wuhan_campus", "tuntun_3d"))
    with u.ScopedEditorTransaction("Build Wuhan campus"):
        for mesh, label, loc, scale in [(campus,"Campus",(0,0,0),1), (pet,"Buddy",(90,290,105),.62)]:
            actor = spawn(u.StaticMeshActor, label, loc)
            actor.static_mesh_component.set_static_mesh(mesh)
            actor.set_actor_scale3d(u.Vector(scale,scale,scale))
        spawn(u.SkyAtmosphere,"Sky",(0,0,0))
        light = spawn(u.DirectionalLight,"Afternoon",(0,0,1200),-48,-56)
        light.get_component_by_class(u.DirectionalLightComponent).set_editor_property("atmosphere_sun_light", True)
        spawn(u.SkyLight,"Fill",(0,0,700))
        camera = spawn(u.CineCameraActor,"Arrival",(0,970,385),-19,-90)
        camera.get_cine_camera_component().set_editor_property("current_focal_length", 22.0)
        actors.set_selected_level_actors([camera])
    u.log("Campus staged. Pilot Tuntun_Arrival and save level as desired.")


if __name__ == "__main__":
    main()
