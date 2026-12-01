import unreal as u
asset=u.load_asset("/NiagaraFluids/Templates/Liquid/3D/Systems/Grid3D_Flip_Splash.Grid3D_Flip_Splash")
assert asset
result=u.AssetToolsHelpers.get_asset_tools().duplicate_asset("WaterBurst","/Game/NativeWater",asset)
assert result and u.EditorAssetLibrary.save_loaded_asset(result,False)
