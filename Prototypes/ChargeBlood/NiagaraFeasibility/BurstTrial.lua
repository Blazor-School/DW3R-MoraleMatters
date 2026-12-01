return function(root,log)
    local pc=FindFirstOf("PlayerController")
    if not pc or not pc:IsValid() then log("WAIT_PLAYER");return end
    local sys=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    local game=StaticFindObject("/Script/Engine.Default__GameplayStatics")
    local mathlib=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    local function load(path) return sys:LoadAsset_Blocking(sys:Conv_SoftObjPathToSoftObjRef(sys:MakeSoftObjectPath(path))) end
    local path="/Game/NativeWater/WaterBurst.WaterBurst"
    local asset=load(path)
    if not asset or not asset:IsValid() then log("WATER_LOAD_FAILED");return end
    log("WATER_SYSTEM "..asset:GetFullName())
    local stageCount=0
    asset.EmitterHandles:ForEach(function(_,item)
        local handle=item:get();local emitter=handle.VersionedInstance.Emitter
        if emitter and emitter:IsValid() then emitter.VersionData:ForEach(function(_,value)
            local data=value:get();local n=0
            data.SimulationStages:ForEach(function() n=n+1 end)
            log("EMITTER "..handle.Name:ToString().." target="..tostring(data.SimTarget).." stages="..n)
            stageCount=stageCount+n
        end) end
    end)
    local world=pc:GetWorld();log("WATER_WORLD "..world:GetFullName())
    local function v(x,y,z)return {X=x,Y=y,Z=z} end
    local rot={Pitch=0,Yaw=0,Roll=0};local lab=world:GetFullName():find("WaterLab",1,true)
    for _,actor in ipairs(FindAllOf("NiagaraActor") or {}) do if actor:IsValid() and actor:GetWorld():GetAddress()==world:GetAddress() then actor:K2_DestroyActor() end end
    local z=lab and 0 or 5000
    local at=v(0,0,z+150)
    local floor=world:SpawnActor(StaticFindObject("/Script/Engine.StaticMeshActor"),v(0,0,z+175),rot)
    local mesh=floor.StaticMeshComponent;mesh:SetMobility(2);local cube=load("/Engine/BasicShapes/Cube.Cube");mesh:SetStaticMesh(cube)
    floor:SetActorScale3D(v(45,45,.50));floor.Tags[1]=FName("collider")
    local walls={}
    local function wall(x,y,sx,sy)
        local a=world:SpawnActor(StaticFindObject("/Script/Engine.StaticMeshActor"),v(x,y,z+285),rot)
        local m=a.StaticMeshComponent;m:SetMobility(2);m:SetStaticMesh(cube)
        a:SetActorScale3D(v(sx,sy,1.7));a.Tags[1]=FName("collider")
        a:SetActorHiddenInGame(true)
        walls[#walls+1]=a
    end
    wall(-170,0,.25,3.65);wall(170,0,.25,3.65);wall(0,-170,3.65,.25);wall(0,170,3.65,.25)
    local sun=world:SpawnActor(StaticFindObject("/Script/Engine.DirectionalLight"),v(120,-200,z+700),{Pitch=-52,Yaw=48,Roll=0})
    sun.LightComponent:SetMobility(2);sun.LightComponent:SetIntensity(5)
    local fill=world:SpawnActor(StaticFindObject("/Script/Engine.PointLight"),v(80,-250,z+580),rot)
    fill.LightComponent:SetMobility(2);fill.LightComponent:SetIntensity(28000)
    local pm=pc.PlayerCameraManager
    if pm and pm:IsValid() then pm:StopCameraFade() end
    local camPos=v(520,-600,z+470)
    local cam=world:SpawnActor(StaticFindObject("/Script/Engine.CameraActor"),camPos,mathlib:FindLookAtRotation(camPos,v(0,0,z+310)))
    pc:SetViewTargetWithBlend(cam,0,0,0,false)
    local sim=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
    local cacheAPI=StaticFindObject("/Script/Niagara.Default__NiagaraSimCacheFunctionLibrary")
    local cfg={AttributeCaptureMode=0,bAllowSerializeLargeCache=true}
    local capture=world:SpawnActor(StaticFindObject("/Script/Engine.SceneCapture2D"),camPos,mathlib:FindLookAtRotation(camPos,v(0,0,z+310)))
    local grab=capture.CaptureComponent2D
    local render=StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    local target=render:CreateRenderTarget2D(pc,960,540,2,{R=0,G=0,B=0,A=1},false,false)
    grab.TextureTarget=target;grab.CaptureSource=2;grab.FOVAngle=64;grab.bCaptureEveryFrame=true;grab.bCaptureOnMovement=false
    local function shot(label)
        pc:SetViewTargetWithBlend(cam,0,0,0,false)
        if pm and pm:IsValid() then pm:StopCameraFade() end
        grab:CaptureScene()
        render:ExportRenderTarget(pc,target,root.."/TrayEvidence",label..".png")
        sys:ExecuteConsoleCommand(pc,"Shot",pc);log("SHOT "..label)
    end
    local function later(ms,fn) ExecuteInGameThreadWithDelay(ms,function() local ok,e=pcall(fn);if not ok then log("WATER_ERROR "..tostring(e)) end end) end
    local function trial(number)
        local comp=sim:SpawnSystemAtLocation(pc,asset,at,rot,v(1,1,1),false,false,0,false)
        assert(comp and comp:IsValid(),"water component creation failed")
        comp:SetVariableBool(FName("User.Show Bounds"),false)
        comp:SetVariableBool(FName("User.Collide_Meshes"),true)
        local sources=StaticFindObject("/Script/Niagara.Default__NiagaraDIRigidMeshCollisionFunctionLibrary")
        for _,parameter in ipairs({"User.PhysicsCollisions","User.StaticMeshCollisions"}) do sources:SetSourceActors(comp,FName(parameter),{floor,walls[1],walls[2],walls[3],walls[4]}) end
        comp:Activate(true);log("WATER_ACTIVE "..tostring(comp:IsActive()).." trial="..number)
        log("INSTANTANEOUS_BURST_TEMPLATE")
        local function sample(when)
            local cache=cacheAPI:CreateNiagaraSimCache(pc)
            local ok=cacheAPI:CaptureNiagaraSimCacheImmediate(cache,cfg,comp,{},false,0)
            log("CACHE "..number.." "..when.." ok="..tostring(ok).." frames="..cache:GetNumFrames())
            if not ok then return end
            for idx=0,cache:GetNumEmitters()-1 do
                local name=cache:GetEmitterName(idx);local pos={}
                cache:ReadPositionAttribute(pos,FName("Position"),name,true,0)
                local low,high=math.huge,-math.huge
                local onbed,escaped,w=0,0,0
                local bedz=z+200+(number==2 and 90 or 0)
                local heights={};local speeds={};local vel={}
                cache:ReadVectorAttribute(vel,FName("Velocity"),name,0)
                for _,item in ipairs(vel) do local q=item:get();speeds[#speeds+1]=math.sqrt(q.X*q.X+q.Y*q.Y+q.Z*q.Z) end
                table.sort(speeds)
                if #speeds>0 then log(("SPEED trial=%d ms=%d p50=%.2f p90=%.2f"):format(number,when,speeds[math.ceil(#speeds*.5)],speeds[math.ceil(#speeds*.9)])) end
                for _,p in ipairs(pos) do local q=p:get();heights[#heights+1]=q.Z;low=math.min(q.Z,low);high=math.max(q.Z,high);if math.abs(q.Z-bedz)<20 then onbed=onbed+1 end;if q.Z<bedz-20 then escaped=escaped+1 end;w=math.max(w,math.abs(q.X)) end
                table.sort(heights)
                if #heights>0 then log(("QUANT trial=%d ms=%d p10=%.1f p50=%.1f p90=%.1f"):format(number,when,heights[math.ceil(#heights*.1)],heights[math.ceil(#heights*.5)],heights[math.ceil(#heights*.9)])) end
                log(("BED trial=%d ms=%d near=%d below=%d maxAbsX=%.1f"):format(number,when,onbed,escaped,w))
                log(("MARKERS trial=%d ms=%d emitter=%s count=%d zmin=%.2f zmax=%.2f"):format(number,when,name:ToString(),#pos,low,high))
            end
        end
        for _,ms in ipairs({100,250,650,900,1500,2200,4200,7000,12000,20000}) do later(ms,function() shot(number.."-"..ms);sample(ms) end) end
        later(20700,function()
            comp:Deactivate();comp:K2_DestroyComponent(comp)
        end)
        if number==1 then later(21200,function()
            floor:K2_SetActorLocation(v(0,0,z+265),false,{},true);for _,w in ipairs(walls) do local a=w:K2_GetActorLocation();w:K2_SetActorLocation(v(a.X,a.Y,z+375),false,{},true) end;log("RAISED_FLOOR 90cm");trial(2)
        end) else later(20900,function() log("WATER_TRIALS_DONE") end) end
    end
    later(600,function() shot("baseline");later(500,function() trial(1) end) end)
end
