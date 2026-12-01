return function(root,log,pc,command)
    local world=pc:GetWorld()
    local function api(name) return StaticFindObject("/Script/Engine.Default__"..name) end
    local game,sys,mathlib=api("GameplayStatics"),api("KismetSystemLibrary"),api("KismetMathLibrary")
    local function v(x,y,z) return {X=x,Y=y,Z=z} end
    local function plus(a,x,y,z) return v(a.X+x,a.Y+y,a.Z+z) end
    local function later(ms,fn)
        ExecuteInGameThreadWithDelay(ms,function() local ok,e=pcall(fn);if not ok then log("ERROR "..tostring(e)) end end)
    end
    local clear={R=0,G=0,B=0,A=0}
    local volume=StaticFindObject("/Script/Engine.Volume")
    local function trace(a,b)
        local ignored={}
        for i=1,16 do
            local hit={}
            if not sys:LineTraceSingleForObjects(pc,a,b,{0},true,ignored,0,hit,true,clear,clear,0) then return end
            local c=hit.Component:get()
            if not c or not c:IsValid() then return end
            local obj=c:GetOwner()
            if not obj:IsA(volume) then
                local h,n=hit.ImpactPoint,hit.ImpactNormal
                return v(h.X,h.Y,h.Z),v(n.X,n.Y,n.Z),c,obj,game:GetSurfaceType(hit)
            end
            ignored[#ignored+1]=obj
        end
    end
    local cam
    local function view(eye,aim)
        local rot=mathlib:FindLookAtRotation(eye,aim)
        if not cam then cam=world:SpawnActor(StaticFindObject("/Script/Engine.CameraActor"),eye,rot)
        else cam:K2_SetActorLocationAndRotation(eye,rot,false,{},true) end
        pc:SetViewTargetWithBlend(cam,0,0,0,false)
        pc.PlayerCameraManager:StopCameraFade()
    end
    local function shot(label)
        sys:ExecuteConsoleCommand(pc,"Shot",pc);log("SHOT "..command.." "..label)
    end
    local function run()
        local sites={}
        for _,a in ipairs({{"rock",.375,.74},{"path",.846,.837},{"grass",.674,.807},{"slope",.77,.71}}) do
            local o,d={},{}
            assert(pc:DeprojectScreenPositionToWorld(a[2]*1920,a[3]*1080,o,d))
            local h,n,c,obj,mat=trace(o,plus(o,d.X*20000,d.Y*20000,d.Z*20000))
            if h then
                sites[a[1]]={h=h,n=n,c=c,obj=obj}
                log(("SITE %s %.2f %.2f %.2f normal %.3f %.3f %.3f type %s %s"):format(a[1],h.X,h.Y,h.Z,n.X,n.Y,n.Z,tostring(mat),c:GetFullName()))
            end
        end
                if command:find("objects") then
            local objs={}
            for _,actor in ipairs(FindAllOf("StaticMeshActor") or {}) do
                if actor:IsValid() and actor:GetWorld():GetAddress()==world:GetAddress() then
                    local c=actor.StaticMeshComponent
                    if c:IsValid() and c.StaticMesh:IsValid() and c:GetCollisionEnabled()~=0 then
                        local pos=actor:K2_GetActorLocation()
                        local d=(pos.X-60484)^2+(pos.Y+31932)^2
                        objs[#objs+1]={d=d,c=c,p=pos}
                    end
                end
            end
            table.sort(objs,function(a,b)return a.d<b.d end)
            for i=1,math.min(25,#objs) do
                local a=objs[i];log(("OBJECT %.0f %.0f %.0f dist=%.0f %s %s"):format(a.p.X,a.p.Y,a.p.Z,math.sqrt(a.d),a.c:GetFullName(),a.c.StaticMesh:GetFullName()))
            end
            return
        end
        if command:find("survey") then shot("survey");return end
        local k=assert(command:match("^(%a+)"))
                if k=="pot" then
            local h,n,c,obj=trace(v(64042,-33857,1400),v(64042,-33857,200))
            assert(c and c:GetFullName():find("StaticMeshDestructionActor",1,true),"pot not traced")
            sites.pot={h=h,n=n,c=c,obj=obj}
            log(("SITE pot %.2f %.2f %.2f %s"):format(h.X,h.Y,h.Z,c:GetFullName()))
        end
        local s=assert(sites[k],"no surface "..k)
        dofile(root.."Emission.lua")({pc=pc,world=world,game=game,sys=sys,v=v,plus=plus,view=view,shot=shot,later=later,trace=trace,root=root,log=log,command=command,site=s})
    end
    view(v(60150,-34402,1145),v(60603,-33731,717))
    later(1400,run)
end



