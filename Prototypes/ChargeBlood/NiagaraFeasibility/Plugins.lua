return function(root,log)
    local api=StaticFindObject("/Script/Engine.Default__PluginBlueprintLibrary")
    for _,p in ipairs({"Niagara","NiagaraFluids","NiagaraSimCaching","UIWS","MissingProbePlugin"}) do log("mounted "..p.." "..tostring(api:IsPluginMounted(p))) end
    local names=api:GetEnabledPluginNames()
    local f=assert(io.open(root.."/enabled-plugins.txt","w"))
    for _,entry in ipairs(names) do f:write((type(entry)=="string" and entry or entry:get():ToString()).."\n") end
    f:close();log("enabled plugin inventory saved")
    local renderer=StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    local context=FindFirstOf("GameInstance")
    for _,request in ipairs({false,true}) do
    local texture=renderer:CreateRenderTargetVolume(context,16,16,16,6,{R=0,G=0,B=0,A=0},false,request)
    log("UAV requested="..tostring(request))
    log(("volume %s %dx%dx%d UAV=%s format=%s"):format(texture:GetFullName(),texture.SizeX,texture.SizeY,texture.SizeZ,tostring(texture.bSupportsUAV),tostring(texture.OverrideFormat)))
    end
end
