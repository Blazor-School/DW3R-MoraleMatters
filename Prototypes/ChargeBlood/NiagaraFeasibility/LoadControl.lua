return function(root,log)
    local path="/UIWS/ParticleEffects/Niagara/NS_TestSplash.NS_TestSplash"
    local ok,asset=pcall(LoadAsset,path)
    if not ok or not asset or not asset:IsValid() then
        log("REGISTRY_LOOKUP_MISS "..path)
        local sys=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
        local soft=sys:Conv_SoftObjPathToSoftObjRef(sys:MakeSoftObjectPath(path))
        asset=sys:LoadAsset_Blocking(soft)
        if not asset or not asset:IsValid() then log("CONTROL_NAME_ABSENT "..path);return end
    end
    log("CONTROL_NAME_LOADED "..asset:GetFullName())
    local pc=FindFirstOf("PlayerController")
    if not pc or not pc:IsValid() then pc=FindFirstOf("GameInstance") end
    local lib=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
    local comp=lib:SpawnSystemAtLocation(pc,asset,{X=0,Y=0,Z=100},{Pitch=0,Yaw=0,Roll=0},{X=1,Y=1,Z=1},false,true,0,false)
    log("CONTROL_COMPONENT "..comp:GetFullName().." active="..tostring(comp:IsActive()).." asset="..comp:GetAsset():GetFullName())
end
