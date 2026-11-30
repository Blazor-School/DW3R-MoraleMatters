local Renderer = {}
local empty = {}
local zero = {X=0,Y=0,Z=0}
local unit = {X=1,Y=1,Z=1}
local identity = {X=0,Y=0,Z=0,W=1}
local rotation = {Pitch=0,Yaw=0,Roll=0}
local transparent = {R=0,G=0,B=0,A=0}
local staticObjects = {0}
local transform = {Translation=zero,Rotation=identity,Scale3D=unit}
local function valid(object) return object and object:IsValid() end

local function resource(name)
    local object=StaticFindObject(name)
    assert(valid(object),"Missing engine resource "..name)
    return object
end

local function color(r,g,b) return {R=r,G=g,B=b,A=1} end

function Renderer.resources()
    return {
        actor=resource("/Script/Engine.Actor"),
        root=resource("/Script/Engine.SceneComponent"),
        mesh=resource("/Script/ProceduralMeshComponent.ProceduralMeshComponent"),
        materialLib=resource("/Script/Engine.Default__KismetMaterialLibrary"),
        system=resource("/Script/Engine.Default__KismetSystemLibrary"),
        math=resource("/Script/Engine.Default__KismetMathLibrary")
    }
end

local function component(r,actor)
    local mesh=actor:AddComponentByClass(r.mesh,false,transform,false)
    assert(valid(mesh),"Could not create a procedural mesh component")
    mesh:SetHiddenInGame(true,false)
    mesh:SetCollisionEnabled(0)
    mesh:SetCastShadow(false)
    return mesh
end

local function material(r,actor,parent,tint,roughness)
    local result=r.materialLib:CreateDynamicMaterialInstance(actor,parent,FName("None"),0)
    assert(valid(result),"Could not create a blood material instance")
    result:SetVectorParameterValue(FName("Color"),tint)
    result:SetScalarParameterValue(FName("Roughness"),roughness)
    return result
end

local function section(mesh,data,finish)
    mesh:CreateMeshSection_LinearColor(0,data.vertices,data.triangles,data.normals,empty,empty,empty,empty,empty,empty,false,false)
    mesh:SetMaterial(0,finish)
end

local function pose(row, p, q, scale)
    local t=row.transform
    t.Translation=p
    t.Rotation=q
    t.Scale3D.X,t.Scale3D.Y,t.Scale3D.Z=scale,scale,scale
    row.mesh:K2_SetWorldTransform(t,false,row.hit,true)
end

local function hide(row)
    row.mesh:SetHiddenInGame(true,false)
    row.active=false
end

function Renderer.new(r,g,world,config,log)
    local stage = {}
    local sprays,stains,landings,pendingPools={}, {}, {}, {}
    local sprayLimit=({5,8,10})[config.ParticleQuality]
    local emission=({125,240,355})[config.ParticleQuality]
    local capacity=({12,17,22})[config.ParticleQuality]
    local streamSlots=({1,3,4})[config.ParticleQuality]
    local streamDistance=({650,1000,1350})[config.ParticleQuality]
    local traceLimit=({5,7,9})[config.ParticleQuality]
    local tokens=emission*0.22
    local activeDrops=0
    local lastTime, nextPool
    local stats={sprays=0,drops=0,streams=0,ground=0,wall=0,pools=0,denied=0}
    stage.stats=stats

    local add,sub,scale,dot,unitVector=g.add,g.sub,g.scale,g.dot,g.unit
    local vector=g.vector
    local up=vector(0,0,1)
    local colors={
        {color(0.068,0.0042,0.0053),0.54},
        {color(0.055,0.0030,0.0047),0.58},
        {color(0.057,0.0021,0.0031),0.46},
        {color(0.074,0.0032,0.0043),0.38}
    }
    local finishes,patterns={},{}
    local actor=world:SpawnActor(r.actor,zero,rotation)
    assert(valid(actor),"Could not spawn the effect owner")
    stage.actor=actor
    local ok,err=pcall(function()
        assert(valid(actor:AddComponentByClass(r.root,false,transform,false)),"Could not create the effect root")
        local parent=LoadAsset("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")
        assert(valid(parent),"Installed Engine BasicShapeMaterial could not be loaded")
        -- Lua wrappers do not keep UObjects alive. Retain every finish in an
        -- Unreal-owned material array, including those first used much later.
        local holder=component(r,actor)
        for i,finish in ipairs(colors) do
            finishes[i]=material(r,actor,parent,finish[1],finish[2])
            holder:SetMaterial(i-1,finishes[i])
        end
        for i=1,8 do patterns[i]=g.stain(i*9161,i>5) end
    end)
    if not ok then actor:K2_DestroyActor(); error(err,0) end

    function stage.clear()
        if valid(actor) then actor:K2_DestroyActor() end
    end

    local function newRow()
        return {mesh=component(r,actor), transform={Translation=zero,Rotation=identity,Scale3D={X=1,Y=1,Z=1}},hit={}}
    end

    local function warm()
        if #sprays>=sprayLimit then return end
        local row=newRow()
        row.stream = #sprays<streamSlots and {} or nil
        row.data=g.dropMesh(capacity,row.stream~=nil)
        row.drops={}
        section(row.mesh,row.data,finishes[(#sprays%2)+1])
        assert(row.mesh:GetNumSections()==1,"Blood spray mesh section could not be created")
        sprays[#sprays+1]=row
        if #sprays==sprayLimit then log("Spray pool ready with "..sprayLimit.." reusable slots") end
    end

    local function trace(a,b)
        if stage.traces<=0 then return end
        stage.traces=stage.traces-1
        local hit={}
        if not r.system:LineTraceSingleForObjects(actor,a,b,staticObjects,false,empty,0,hit,true,transparent,transparent,0) then return end
        local point,normal=hit.ImpactPoint,hit.ImpactNormal
        if g.finite(point) and g.finite(normal) and dot(normal,normal)>0.8 then return point,normal end
    end

    -- Reject patches where the footprint crosses a ledge, corner or badly curved surface.
    local probes={{1,0},{-1,0},{0,1},{0,-1}}
    local function supports(point,normal,forward,width,length)
        if stage.traces<#probes then return false end
        local tangent=unitVector(sub(forward,scale(normal,dot(forward,normal))),nil)
        if not tangent then
            tangent=unitVector(g.cross(normal,vector(0,1,0)),vector(1,0,0))
        end
        local side=g.cross(normal,tangent)
        local offset=scale(normal,6)
        for _,probe in ipairs(probes) do
            local sample=add(add(point,scale(tangent,probe[1]*length)),scale(side,probe[2]*width))
            local p,n=trace(add(sample,offset),sub(sample,offset))
            if not p or dot(normal,n)<0.89 or math.abs(dot(sub(p,point),normal))>2 then return false end
        end
        return true
    end

    local function stainSlot(pool)
        local oldest
        for _,row in ipairs(stains) do
            if not row.active then return row end
            if not row.pool and (not oldest or row.expires<oldest.expires) then oldest=row end
        end
        if #stains<config.MaxActiveDecals then
            local row=newRow()
            stains[#stains+1]=row
            return row
        end
        if pool or config.MaxActiveDecals>2 then return oldest end
    end

    local function mark(point,normal,direction,id,size,now,pool)
        local onGround=normal.Z>=0.57
        if (pool and not onGround) or (not pool and ((onGround and not config.EnableGroundSplatter) or (not onGround and (normal.Z < -0.25 or not config.EnableWallSplatter)))) then return end
        if not supports(point,normal,direction,(pool and 25 or 15)*size,(pool and 33 or 22)*size) then return end
        local row=stainSlot(pool)
        if not row then return end
        local index=pool and (6+id%3) or (1+id%5)
        if row.pattern~=index then
            section(row.mesh,patterns[index],finishes[pool and 4 or 3])
            row.pattern=index
        end
        local q=r.math:Conv_RotatorToQuaternion(r.math:MakeRotFromZX(normal,direction))
        row.point,row.rotation=add(point,scale(normal,0.7)),q
        row.size,row.started,row.expires,row.pool=size,now,now+config.DecalLifetime,pool
        row.lastScale,row.lastUpdate=pool and size*0.18 or size,now+0.075
        pose(row,row.point,q,row.lastScale)
        row.mesh:SetHiddenInGame(false,false)
        row.active=true
        local key=pool and "pools" or (onGround and "ground" or "wall")
        stats[key]=stats[key]+1
    end

    local function scheduleLanding(row,event,now)
        if config.MaxActiveDecals==0 or #landings>=8 or not (config.EnableGroundSplatter or config.EnableWallSplatter) or event.distance>1450 or stage.traces<3 then return end
        local d=row.drops[1]
        local from=event.origin
        local times={0.17,0.35,0.6}
        for _,t in ipairs(times) do
            local to=add(event.origin,g.flight(d,t))
            local p,n=trace(from,to)
            if p then
                -- Time the mark to the point where the visible leading droplet reaches this surface.
                local delta=sub(to,from)
                local last=t==times[1] and 0 or (t==times[2] and times[1] or times[2])
                local ratio=math.min(1,math.max(0,dot(sub(p,from),delta)/math.max(1,dot(delta,delta))))
                local arrival=last+(t-last)*ratio
                d.cut=arrival
                landings[#landings+1]={point=p,normal=n,direction=event.direction,id=event.id,due=now+arrival,size=(0.55+event.id%11*0.025)*event.size}
                return
            end
            from=to
        end
    end

    local function schedulePool(event,now)
        if not config.EnableBloodPools or config.MaxActiveDecals<1 or not event.dead or now<(nextPool or 0) or #pendingPools>=3 then return end
        if event.distance>(event.officer and 1650 or 850) or (not event.officer and event.id%5~=0) then return end
        for _,pending in ipairs(pendingPools) do
            if pending.address==event.address then return end
        end
        nextPool=now+1.15
        pendingPools[#pendingPools+1]={victim=event.victim,address=event.address,officer=event.officer,direction=event.direction,id=event.id,due=now+0.55,expires=now+1.45}
    end

    local function updateSpray(row,now)
        local visible=g.update(row.data,row.drops,row.count,capacity,now-row.started,row.hasStream and row.stream or nil)
        if visible then
            row.mesh:UpdateMeshSection_LinearColor(0,row.data.vertices,row.data.normals,empty,empty,empty,empty,empty,empty,false)
        end
        return visible
    end

    function stage.emit(event,now)
        local p=g.profiles[event.kind]
        local credits=math.floor(tokens)
        local count=math.min(capacity,math.floor(p.count*event.density+0.5),credits,sprayLimit*capacity-activeDrops)
        if count<3 then stats.denied=stats.denied+1;return false end
        local streamCost=(event.kind=="charge" or event.kind=="musou") and 5 or 3
        local detailed=event.kind~="projectile" and event.distance<=streamDistance and event.density>=0.55 and credits>=3+streamCost
        local row, fallback
        for _,slot in ipairs(sprays) do
            if not slot.active then
                if (slot.stream~=nil)==detailed then row=slot;break end
                fallback=fallback or slot
            end
        end
        row=row or fallback
        if not row then stats.denied=stats.denied+1;return false end
        row.hasStream=detailed and row.stream~=nil and g.stream(row.stream,event)
        if row.hasStream then
            count=math.min(count,math.max(3,math.floor(count*0.78)),credits-streamCost)
            tokens=tokens-streamCost
            stats.streams=stats.streams+1
        end
        g.spray(row.drops,event,count)
        if row.hasStream then g.shedDrops(row.drops,count,row.stream) end
        row.started,row.count=now,count
        row.nextUpdate=now+(row.hasStream and 1/60 or 1/30)
        tokens,activeDrops=tokens-count,activeDrops+count
        scheduleLanding(row,event,now)
        schedulePool(event,now)
        pose(row,event.origin,identity,1)
        updateSpray(row,now)
        row.mesh:SetHiddenInGame(false,false)
        row.active=true
        stats.sprays,stats.drops=stats.sprays+1,stats.drops+count
        return true
    end

    function stage.update(now)
        stage.traces=traceLimit
        if lastTime==now then return false end
        local elapsed=lastTime and now-lastTime or 0
        lastTime=now
        tokens=math.min(emission*0.22,tokens+elapsed*emission)
        warm()
        for _,row in ipairs(sprays) do
            if row.active and now>=row.nextUpdate then
                local earlyStream = row.hasStream and now-row.started < row.stream.life
                row.nextUpdate=math.max(now,row.nextUpdate+(earlyStream and 1/60 or 1/30))
                if not updateSpray(row,now) then
                    hide(row)
                    activeDrops=activeDrops-row.count
                end
            end
        end
        for _,row in ipairs(stains) do
            if row.active then
                if now>=row.expires then hide(row)
                elseif row.pool and now-row.started<3.9 and now>=row.lastUpdate then
                    local progress=math.min(1,(now-row.started)/3.8)
                    row.lastScale=row.size*(0.18+0.82*(1-(1-progress)^2))
                    row.lastUpdate=now+0.075
                    pose(row,row.point,row.rotation,row.lastScale)
                end
            end
        end
        for i=#landings,1,-1 do
            local l=landings[i]
            if now>=l.due and (stage.traces>=4 or now-l.due>0.09) then
                if stage.traces>=4 then mark(l.point,l.normal,l.direction,l.id,l.size,now,false) end
                table.remove(landings,i)
            end
        end
        for i=#pendingPools,1,-1 do
            local p=pendingPools[i]
            if now>p.expires or not valid(p.victim) or p.victim:IsActorBeingDestroyed() or p.victim.bHidden or p.victim:GetHealth()>0 then
                table.remove(pendingPools,i)
            elseif now>=p.due and stage.traces>=5 then
                local center=p.victim:K2_GetActorLocation()
                local mesh=p.victim.Mesh
                local chest=valid(mesh) and mesh:GetBoneIndex(r.chest)>=0 and mesh:GetSocketLocation(r.chest) or nil
                if g.finite(chest) then center=chest end
                local point,normal=trace(add(center,vector(0,0,24)),sub(center,vector(0,0,135)))
                if point then mark(point,normal,p.direction,p.id,config.BloodPoolSize*(p.officer and 1.15 or 0.72),now,true) end
                table.remove(pendingPools,i)
            end
        end
        return true
    end
    return stage
end

return Renderer
