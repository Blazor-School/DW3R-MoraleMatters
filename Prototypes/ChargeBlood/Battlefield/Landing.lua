-- Solved marker paths followed by a drag/gravity tail and world-static collision.
return function(directory,world,g,renderer,system,tracks,useDecal)
    local v,add,sub,mul,dot=g.vector,g.add,g.sub,g.scale,g.dot
    local clear={R=0,G=0,B=0,A=0}
    local owner=world:SpawnActor(StaticFindObject("/Script/Engine.Actor"),v(0,0,0),{Pitch=0,Yaw=0,Roll=0})
    local project=useDecal and dofile(directory.."Decal.lua")(directory,owner,g)
    local due,marks={},{}
    local count,firstExpiry=0,true
    local receivers={}
    local volumeClass=StaticFindObject("/Script/Engine.Volume")
    local function trace(a,b)
        local ignored={}
        while true do
            local hit={}
            if not system:LineTraceSingleForObjects(owner,a,b,{0},true,ignored,0,hit,true,clear,clear,0) then return end
            local component=hit.Component:get()
            local actor=component and component:IsValid() and component:GetOwner()
            if actor and actor:IsValid() and actor:IsA(volumeClass) then
                for _,previous in ipairs(ignored) do if previous:GetAddress()==actor:GetAddress() then return end end
                ignored[#ignored+1]=actor
            else
                local p,n=hit.ImpactPoint,hit.ImpactNormal
                if g.finite(p) and g.finite(n) then return v(p.X,p.Y,p.Z),v(n.X,n.Y,n.Z),hit end
                return
            end
        end
    end
    local function receiver(result)
        local ok,name=pcall(function() return result.Component:get():GetFullName() end)
        if not ok then ok,name=pcall(function() return result.Component:GetFullName() end) end
        return ok and name or nil
    end
    local function schedule(pulse,origin,forward,side,up,start,id,life,eventId,onlyReceiver)
        for i,path in ipairs(tracks[pulse]) do
            local previous
            for k,p in ipairs(path) do
                local current=add(origin,add(mul(forward,p[1]),add(mul(side,p[2]),mul(up,p[3]))))
                if previous then
                    local at,n,result=trace(previous,current)
                    if at then
                        local name=receiver(result)
                        if onlyReceiver and name~=onlyReceiver then break end
                        if name and not receivers[name] then
                            receivers[name]=true
                            print(("[Battlefield] RECEIVER %s normalZ=%.2f\n"):format(name,n.Z))
                        end
                        local d=sub(current,previous)
                        local t=math.max(0,math.min(1,dot(sub(at,previous),d)/math.max(.001,dot(d,d))))
                        due[#due+1]={at=at,n=n,dir=d,seed=id*999+i*37,life=life,eventId=eventId,time=start+(k-2+t)*.05}
                        break
                    end
                end
                previous=current
            end
        end
    end
    local function paint(hit)
        if project then
            marks[#marks+1]={mesh=project(hit),eventId=hit.eventId,expiry=hit.time+hit.life}
            count=count+1
            return
        end
        local n,at=hit.n,hit.at
        local u=g.unit(sub(hit.dir,mul(n,dot(hit.dir,n))),g.unit(g.cross(n,v(0,1,0)),v(1,0,0)))
        local w=g.cross(n,u)
        local data=g.stain(hit.seed,false)
        local size=.28+(hit.seed%17)/15
        -- Reproject every vertex to the receiver. Drop triangles crossing a ledge.
        local accepted={}
        for i,p in ipairs(data.vertices) do
            local probe=add(at,add(mul(u,p.X*size),mul(w,p.Y*size)))
            local point,normal=trace(add(probe,mul(n,7)),sub(probe,mul(n,7)))
            if point and dot(normal,n)>.65 then
                data.vertices[i]=sub(add(point,mul(normal,.55)),at)
                data.normals[i]=normal
                accepted[i]=true
            else data.vertices[i]=v(0,0,0) end
        end
        local faces={}
        for j=1,#data.triangles,3 do
            local a,b,c=data.triangles[j],data.triangles[j+1],data.triangles[j+2]
            if accepted[a+1] and accepted[b+1] and accepted[c+1] then
                faces[#faces+1]=a;faces[#faces+1]=b;faces[#faces+1]=c
            end
        end
        if #faces==0 then return end
        data.triangles=faces
        local mesh=renderer.new(world,at,v(1,0,0),v(0,1,0),v(0,0,1),function() return {data},{} end)
        mesh.draw(0)
        marks[#marks+1]={mesh=mesh,eventId=hit.eventId,at=at,expiry=hit.time+hit.life,life=hit.life}
        count=count+1
    end
    local function tick(now)
        for i=#due,1,-1 do
            if now>=due[i].time then paint(table.remove(due,i)) end
        end
        for i=#marks,1,-1 do
            if now>=marks[i].expiry then
                local m=table.remove(marks,i)
                if firstExpiry and m.life then
                    print(("[Battlefield] EXPIRED id=%d after=%.3f intended=%.3f\n"):format(m.eventId,m.life+now-m.expiry,m.life))
                    firstExpiry=false
                end
                m.mesh.clear()
            end
        end
    end
    return {schedule=schedule,tick=tick,trace=trace,receiver=receiver,marks=marks,visible=function(shown)
        for _,mark in ipairs(marks) do mark.mesh.visible(shown) end
    end,stats=function() return #marks,count end,fromHit=function(id)
        local result=0
        for _,mark in ipairs(marks) do if mark.eventId==id then result=result+1 end end
        return result
    end,clear=function()
        for _,m in ipairs(marks) do m.mesh.clear() end
        owner:K2_DestroyActor()
    end}
end
