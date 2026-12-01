import unreal as u
assets=u.EditorAssetLibrary
u.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/NiagaraFluids","/Game","/Engine/BasicShapes"],True)
source=u.load_asset("/NiagaraFluids/Templates/Liquid/3D/Systems/Grid3D_Flip_Hose.Grid3D_Flip_Hose")
assert source
system=u.load_asset("/Game/NativeWater/WaterHose") if assets.does_asset_exist("/Game/NativeWater/WaterHose") else u.AssetToolsHelpers.get_asset_tools().duplicate_asset("WaterHose","/Game/NativeWater",source)
if not system: system=assets.load_asset("/Game/NativeWater/WaterHose")
assert system
assets.save_loaded_asset(system,False)
level=u.get_editor_subsystem(u.LevelEditorSubsystem)
assert level.new_level("/Game/NativeWater/WaterLab",False)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
def actor(cls,xyz):
    return actors.spawn_actor_from_class(cls,u.Vector(*xyz))
floor=actor(u.StaticMeshActor,(0,0,-20))
floor.static_mesh_component.set_static_mesh(assets.load_asset("/Engine/BasicShapes/Cube"))
floor.set_actor_scale3d(u.Vector(7,7,.4));floor.set_editor_property("tags",["collider"])
water=actor(u.NiagaraActor,(0,0,150));water.niagara_component.set_asset(system)
light=actor(u.DirectionalLight,(-200,-300,600));light.set_actor_rotation(u.Rotator(-55,0,-35),False)
sky=actor(u.SkyLight,(0,0,400))
camera=actor(u.CameraActor,(530,-580,380))
camera.set_actor_rotation(u.MathLibrary.find_look_at_rotation(camera.get_actor_location(),u.Vector(0,0,135)),False)
camera.set_editor_property("auto_activate_for_player",u.AutoReceiveInput.PLAYER0)
assert level.save_current_level()
u.log("NATIVE_WATER_LAB_SAVED")

