local directory=debug.getinfo(1,"S").source:gsub("^@",""):match("^(.*[/\\])")
local root=directory:match("^(.-)[/\\]Live[/\\]")
local function log(s) print("[NativeWater] "..s.."\n") end
local function attempt(label,fn)
    local ok,r=pcall(fn);log(label.." "..tostring(r))
end
local function run()
    local sys=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    attempt("engine",function() return sys:GetEngineVersion():ToString() end)
    attempt("build",function() return sys:GetBuildVersion():ToString() end)
    for _,name in ipairs({"NiagaraSystem","NiagaraComponent","NiagaraSimulationStageGeneric","NiagaraDataInterfaceGrid3DCollection","NiagaraDataInterfaceGrid3DCollectionReader","NiagaraDataInterfaceRasterizationGrid3D","NiagaraDataInterfaceRigidMeshCollisionQuery","NiagaraDataInterfaceCollisionQuery","NiagaraDataInterfaceLandscape","NiagaraDataInterfaceRenderTargetVolume","NiagaraDataInterfaceNeighborGrid3D","NiagaraDataInterfaceParticleRead","NiagaraMeshRendererProperties","NiagaraSpriteRendererProperties"}) do
        local obj=StaticFindObject("/Script/Niagara."..name);log(name.." "..tostring(obj and obj:IsValid()))
    end
    for _,name in ipairs({"Niagara","NiagaraShader","NiagaraFluids","NiagaraCore","NiagaraSimCaching"}) do
        attempt("package "..name,function() local obj=StaticFindObject("/Script/"..name);return obj and obj:IsValid() end)
    end
    local helper=StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
    local reg=helper:GetAssetRegistry()
    attempt("registry",function() return reg:GetFullName() end)
    local function query(label,cls,path)
        local rows={}
        if cls then
            reg:GetAssetsByClass({PackageName=FName("/Script/Niagara"),AssetName=FName(cls)},rows,false)
        else
            reg:GetAssetsByPath(FName(path),rows,true,true)
        end
        log(label.." count="..#rows)
        local out=assert(io.open(root.."/"..label..".txt","w"))
        for _,row in ipairs(rows) do
            local item=row:get()
            out:write(item.PackageName:ToString().."."..item.AssetName:ToString().."\n")
        end
        out:close()
    end
    attempt("systems",function() query("systems","NiagaraSystem") end)
    attempt("fluids",function() query("fluids",nil,"/NiagaraFluids") end)
    attempt("emitters",function() query("emitters","NiagaraEmitter") end)
    local file=io.open(root.."/systems.txt","r")
    if file then local name=file:read("*l");file:close();if name then attempt("load control",function() local a=LoadAsset(name:match(" (%S+)$") or name);return a:GetFullName() end) end end
    log("probe completed")
end
ExecuteInGameThreadWithDelay(7000,function() attempt("probe",run) end)
local previous=""
LoopInGameThreadWithDelay(850,function()
    local f=io.open(root.."/command.txt","r");if not f then return end
    local cmd=f:read("*l");f:close();if cmd==previous then return end;previous=cmd
    attempt("followup",function() dofile(directory.."Check.lua")(root,log) end)
end)
