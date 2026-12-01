return function(e)
    local pc,sys,root,log=e.pc,e.sys,e.root,e.log
    local cmd,site,plus,v=e.command,e.site,e.plus,e.v
    local at=site.h
    local function asset(p) return sys:LoadAsset_Blocking(sys:Conv_SoftObjPathToSoftObjRef(sys:MakeSoftObjectPath(p))) end
    local name=cmd:find("native") and "FieldLandscape" or "WaterBurst"
    local system=assert(asset("/Game/NativeWater/"..name.."."..name))
    assert(system:IsValid(),"missing "..name)
    local ni=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
    local cacheAPI=StaticFindObject("/Script/Niagara.Default__NiagaraSimCacheFunctionLibrary")
    local origin=plus(at,-65,0,cmd:find("aloft") and 668 or (cmd:find("lower") and -65 or -32))
    local floor=function(x,y) return e.trace(v(x,y,at.Z+1200),v(x,y,at.Z-2000)) end
    local function camera(mult)
        e.view(plus(at,-390*mult,-430*mult,240*mult),plus(at,0,0,50))
    end
    camera(cmd:find("wide") and 2.3 or 1)
            for _,key in ipairs({"r.GenerateMeshDistanceFields","r.DistanceFields","r.AOGlobalDistanceField","r.DistanceFields.SupportEvenIfHardwareRayTracingSupported"}) do
        log("CVAR "..key.." "..tostring(sys:GetConsoleVariableIntValue(key)))
    end
    local foliage={}
    if cmd:find("grass") then
        for _,c in ipairs(FindAllOf("FoliageInstancedStaticMeshComponent") or {}) do
            if c:IsValid() and c:GetWorld():GetAddress()==pc:GetWorld():GetAddress() and c.StaticMesh:IsValid() and c.StaticMesh:GetFullName():find("/Plants/Grass/",1,true) then
                local hits=c:GetInstancesOverlappingSphere(at,220,true)
                if #hits>0 then
                    log(("FOLIAGE instances=%d collision=%s %s"):format(#hits,tostring(c:GetCollisionEnabled()),c.StaticMesh:GetFullName()))
                    foliage[#foliage+1]={component=c,visible=c:IsVisible()}
                end
            end
        end
    end
        local movie=cmd:find("movie")~=nil
    if movie then sys:ExecuteConsoleCommand(pc,"r.SetRes 960x540w",pc) end
    local function record()
        local start=e.game:GetTimeSeconds(pc)
        local frames=assert(io.open(root.."Motion/"..cmd..".tsv","w"))
        local i=0
        local function frame()
            local t=e.game:GetTimeSeconds(pc)-start
            local path=("%sMotion/%s-%04d.png"):format(root,cmd,i)
            sys:ExecuteConsoleCommand(pc,'Shot filename="'..path..'" -nosuffix',pc)
            frames:write(("%d\t%.6f\n"):format(i,t))
            i=i+1
            if t<3.8 then e.later(30,frame) else frames:close();log("MOVIE_FRAMES "..cmd.." "..i) end
        end
        frame()
    end
    local function trial()
        local comp=ni:SpawnSystemAtLocation(pc,system,origin,{Pitch=0,Yaw=0,Roll=0},v(1,1,1),false,false,0,false)
        assert(comp and comp:IsValid())
        comp:SetVariableBool(FName("User.Show Bounds"),false)
        -- Collide_Meshes is the rigid-mesh data interface in the stock splash asset.
                if cmd:find("rock") or cmd:find("pot") then
            local function inspect(label,get)
                local ok,val=pcall(get)
                log("ROCK "..label.." "..(ok and tostring(val) or "unavailable"))
            end
            inspect("collision",function() return site.c:GetCollisionEnabled() end)
            inspect("instances",function() return site.c:GetInstanceCount() end)
            inspect("traceflag",function() return site.c.StaticMesh.BodySetup.CollisionTraceFlag end)
            inspect("affectsDF",function() return site.c.bAffectDistanceFieldLighting end)
            for _,param in ipairs({"User.Collide_Meshes","User.PhysicsCollisions","User.StaticMeshCollisions"}) do
                inspect(param,function() return comp:GetDataInterface(param):GetFullName() end)
            end
        end
        if cmd:find("bind") then
            local rigid=StaticFindObject("/Script/Niagara.Default__NiagaraDIRigidMeshCollisionFunctionLibrary")
            if cmd:find("actual") then
                rigid:SetSourceActors(comp,FName("User.Collide_Meshes"),{site.obj})
                log("RIGID_SOURCES "..tostring(#comp:GetDataInterface("User.Collide_Meshes").SourceActors))
            end
            rigid:SetSourceActors(comp,FName("User.PhysicsCollisions"),{site.obj})
            rigid:SetSourceActors(comp,FName("User.StaticMeshCollisions"),{site.obj})
        end
        if cmd:find("nomesh") then comp:SetVariableBool(FName("User.Collide_Meshes"),false) end
        if cmd:find("large") then
            comp:SetVariableVec3(FName("User.World Grid Extents"),v(850,850,400))
            comp:SetVariableInt(FName("User.Num Cells Max Axis"),224)
        end
        local di=comp:GetDataInterface("User.LandscapeCollisions")
        if di and di:IsValid() then
            log("LANDSCAPE_DI "..di:GetFullName().." mode="..tostring(di.SourceMode))
            if cmd:find("explicit") then
                assert(site.obj:IsA(StaticFindObject("/Script/Landscape.Landscape")))
                di.SourceLandscape=site.obj
                log("BOUND "..di.SourceLandscape:GetFullName())
            end
        end
        local t0=e.game:GetTimeSeconds(pc)
        comp:Activate(true)
        log(("BEGIN %s %s origin %.1f %.1f %.1f"):format(cmd,system:GetFullName(),origin.X,origin.Y,origin.Z))
                if movie then
            e.later(5800,function() sys:ExecuteConsoleCommand(pc,"r.SetRes 1920x1080w",pc);comp:Deactivate();comp:K2_DestroyComponent(comp);log("DONE "..cmd) end)
            return
        end
        local f=assert(io.open(root..cmd..".tsv","w"))
        f:write("nominal_ms\tsim_s\tworld_s\ttotal\trow\tx\ty\tz\tvx\tvy\tvz\treceiver_z\treceiver\tscreen_x\tscreen_y\tuid\n")
        local function sample(ms)
            local cache=cacheAPI:CreateNiagaraSimCache(pc)
            if not cacheAPI:CaptureNiagaraSimCacheImmediate(cache,{AttributeCaptureMode=0,bAllowSerializeLargeCache=true},comp,{},false,0) then return end
            local sim=cache:GetStartSeconds()
            local world=e.game:GetTimeSeconds(pc)-t0
            local em=cache:GetEmitterName(0);local pos,vel={},{}
            cache:ReadPositionAttribute(pos,FName("Position"),em,true,0)
            cache:ReadVectorAttribute(vel,FName("Velocity"),em,0)
                        local ids={}
            cache:ReadIntAttribute(ids,FName("UniqueID"),em,0)
                        local indices={}
            if cmd:find("cohort") then
                assert(#ids==#pos,"UniqueID unavailable")
                for i,id in ipairs(ids) do if id:get()%97==0 then indices[#indices+1]=i end end
                if ms==150 then
                    local values={}
                    cache:ReadPositionAttribute(values,FName("Grid3D_FLIP_FluidControl_Emitter.Grid3D_CreateUnitToWorldTransform.GridCenterPosition"),FName("None"),true,0)
                    if #values>0 then local a=values[1]:get();log(("GRID_CENTER %.2f %.2f %.2f"):format(a.X,a.Y,a.Z)) end
                end
            else
                for i=1,#pos,math.max(1,math.floor(#pos/320)) do indices[#indices+1]=i end
            end
            local used,near,below=0,0,0
            for _,i in ipairs(indices) do
                local q=pos[i]:get();local d=vel[i]:get()
                local h,_,c=floor(q.X,q.Y)
                if h then
                    local dz=q.Z-h.Z
                    used=used+1
                    if math.abs(dz)<=15 then near=near+1 elseif dz< -15 then below=below+1 end
                end
                local screen={}
                local onscreen=pc:ProjectWorldLocationToScreen(v(q.X,q.Y,q.Z),screen,false)
                local uid=ids[i] and ids[i]:get() or -1
                f:write(("%d\t%.4f\t%.4f\t%d\t%d\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\t%s\t%s\t%.1f\t%.1f\t%d\n"):format(ms,sim,world,#pos,i,q.X,q.Y,q.Z,d.X,d.Y,d.Z,h and ("%.2f"):format(h.Z) or "",c and c:GetFullName() or "",onscreen and screen.X or -1,onscreen and screen.Y or -1,uid))
            end
            f:flush();log(("SAMPLE %s %d sim=%.3f count=%d traced=%d near=%d below=%d"):format(cmd,ms,sim,#pos,used,near,below))
        end
        for _,ms in ipairs({150,300,500,750,1050,1500,2500,4500,8000,16000}) do
            e.later(ms,function()
                if not cmd:find("cohort") and (ms==300 or ms==750 or ms==1050 or ms==1500 or ms==2500 or ms==16000) then e.shot(tostring(ms)) end
                sample(ms)
            end)
        end
        if #foliage>0 then
            e.later(16150,function() e.game:SetGamePaused(pc,true);for _,r in ipairs(foliage) do r.component:SetVisibility(false,false) end end)
            e.later(16450,function() e.shot("grass-hidden") end)
            e.later(16750,function() for _,r in ipairs(foliage) do r.component:SetVisibility(r.visible,false) end;e.game:SetGamePaused(pc,false) end)
        end
        e.later(16900,function() f:close();comp:Deactivate();comp:K2_DestroyComponent(comp);log("DONE "..cmd) end)
    end
    e.later(800,function() if movie then record() else e.shot("clean") end;e.later(400,trial) end)
end
