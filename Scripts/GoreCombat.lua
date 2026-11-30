local Combat={}
local function valid(o) return o and o:IsValid() end

-- Reflection values from Refine.EAttackFlag on DW3R 1.1.0.
local charge=1
local musou=4|8|256
local mounted=1024|134217728
local projectile=536870912|1073741824
local elemental=33554432|67108864|16
local fixedDamage=268435456

function Combat.kind(flags)
    if flags&projectile~=0 then return "projectile" end
    if flags&fixedDamage~=0 then return nil end
    if flags&musou~=0 then return "musou" end
    if flags&mounted~=0 then return "mounted" end
    if flags&elemental~=0 then return "elemental" end
    if flags&charge~=0 then return "charge" end
    return "normal"
end

local intensities={normal="NormalAttackIntensity",charge="ChargeAttackIntensity",musou="MusouIntensity",
    projectile="ProjectileIntensity",mounted="NormalAttackIntensity",elemental="ChargeAttackIntensity"}

function Combat.new(g,r,manager,config,native)
    local events={}
    local localPlayers,views,swings={}, {}, {}
    local add,sub,scale,dot,unit=g.add,g.sub,g.scale,g.dot,g.unit
    local vector=g.vector
    local expected=manager:GetAddress()
    local lists=manager.m_arpCharacterList
    local combat={views=views}
    local greatestId=0

    local function sampleWeapons(player,time)
        local items=player.WeaponComponents
        if not items then return end
        local address=player:GetAddress()
        local history=swings[address] or {}
        swings[address]=history
        for i=1,math.min(2,#items) do
            local component=items[i]
            if valid(component) and component:DoesSocketExist(component.TrailVfxSocket) then
                local point=component:GetSocketLocation(component.TrailVfxSocket)
                local record=history[i]
                if g.finite(point) then
                    if record and record.current and time>record.time then
                        local d=sub(point,record.current)
                        if dot(d,d)>0.8 then
                            record.previous,record.current,record.time=record.current,point,time
                        end
                    else
                        history[i]={current=point,time=time}
                    end
                end
            else
                history[i]=nil
            end
        end
    end

    function combat.refreshPlayers()
        for i=1,2 do
            local candidate=manager:BPGetPlayerCharacter(i-1)
            if valid(candidate) and candidate:IsLocallyControlled() then localPlayers[i]=candidate else localPlayers[i]=nil end
        end
    end

    function combat.sampleCameras(now)
        for i=1,2 do
            local player=localPlayers[i]
            local camera=valid(player) and r.game:GetPlayerCameraManager(player,i-1)
            if valid(camera) then
                local view=views[i] or {}
                views[i]=view
                view.eye=camera:GetCameraLocation()
                view.forward=r.math:GetForwardVector(camera:GetCameraRotation())
                view.player=player:K2_GetActorLocation()
                view.side=player:GetSide()
                if not view.nextSample or now>=view.nextSample then
                    view.nextSample=now+0.015
                    if player:IsNowAttackMotion() then sampleWeapons(player,now) else swings[player:GetAddress()]=nil end
                end
            else
                views[i]=nil
            end
        end
    end

    local function proximity(target)
        local cameraDistance, playerDistance, visible = math.huge,math.huge,false
        for i=1,2 do
            local view=views[i]
            if view then
                local fromCamera=sub(target,view.eye)
                local d=dot(fromCamera,fromCamera)
                local facing=dot(fromCamera,view.forward)
                if facing>0 and (d<300^2 or facing*facing>d*0.36) then visible=true;cameraDistance=math.min(cameraDistance,d) end
                local fromPlayer=sub(target,view.player)
                playerDistance=math.min(playerDistance,dot(fromPlayer,fromPlayer))
            end
        end
        return math.sqrt(cameraDistance),math.sqrt(playerDistance),visible
    end

    local function weaponPass(address,chest,now)
        local tracks=swings[address]
        if not tracks then return end
        local best,bestMotion,bestDist=nil,nil,58^2
        for _,track in pairs(tracks) do
            local a,b=track.previous,track.current
            if a and b and now-track.time<0.08 then
                local motion=sub(b,a)
                local len=dot(motion,motion)
                if len>=4 and len<=180^2 then
                    local t=math.max(0,math.min(1,dot(sub(chest,a),motion)/len))
                    local near=add(a,scale(motion,t))
                    local gap=sub(near,chest)
                    local d=dot(gap,gap)
                    if d<bestDist then best,bestMotion,bestDist=near,unit(motion,nil),d end
                end
            end
        end
        return best,bestMotion
    end

    local function contact(event,now)
        local victim=event.victim
        local target,source=event.target,event.source
        local away=sub(target,source)
        local radial=unit(vector(away.X,away.Y,0),vector(1,0,0))
        local chest=add(target,vector(0,0,24))
        local mesh=victim.Mesh
        if valid(mesh) and mesh:GetBoneIndex(r.chest)>=0 then
            local p=mesh:GetSocketLocation(r.chest)
            if g.finite(p) then
                local d=sub(p,target)
                if dot(d,d)<120^2 then chest=p end
            end
        end
        local approach=scale(radial,-1)
        local direction=radial
        local offset
        if event.kind=="projectile" then
            if not g.finite(event.projectile) then return false end
            local gap=sub(event.projectile,chest)
            if dot(gap,gap)>135^2 then return false end
            direction=unit(sub(event.projectile,source),radial)
            approach=unit(gap,approach)
            event.contact="projectile proxy"
        else
            local actual,motion=weaponPass(event.attackerAddress,chest,now)
            if actual then
                local delta=sub(actual,chest)
                local side=vector(delta.X,delta.Y,0)
                offset=scale(unit(side,approach),math.max(6,math.min(16,math.sqrt(dot(side,side)))))
                offset.Z=math.max(-22,math.min(22,delta.Z))
                direction=unit(add(scale(motion,0.74),scale(radial,0.55)),radial)
                event.contact="weapon trail"
            else
                event.contact="victim proxy"
            end
        end
        event.origin=add(chest,offset or scale(approach,14))
        event.direction=direction
        return true
    end

    local function ally(victim)
        for i=1,2 do
            if views[i] and victim:GetSide()==views[i].side then return true end
        end
        return false
    end

    function combat.collect(now)
        for i=#events,1,-1 do events[i]=nil end
        for _=1,64 do
            local v,a,va,aa,flags,id,age,before,after,sx,sy,sz,x,y,z,px,py,pz=native(2,expected)
            if not v then break end
            local kind=Combat.kind(flags)
            local new=id>greatestId
            greatestId=math.max(greatestId,id)
            if kind and age<=90 and new then
                local target=vector(x,y,z)
                local source=vector(sx,sy,sz)
                if g.finite(target) and g.finite(source) then
                    local dist,playerDist,visible=proximity(target)
                    local maxDistance=config.MaxEffectDistance*100
                    if visible and dist<=maxDistance and playerDist<=maxDistance*1.3 then
                        local victim,attacker=lists[v],lists[a]
                        if valid(victim) and valid(attacker) and victim:GetAddress()==va and attacker:GetAddress()==aa
                            and victim:IsA(r.human) and not victim:IsActorBeingDestroyed() and not victim.bHidden
                            and victim:WasRecentlyRendered(0.24)
                            and (config.AffectPlayer or not victim:IsA(r.player))
                            and (config.AffectAllies or not ally(victim)) then
                            local officer=victim:IsA(r.officer) or victim:IsA(r.player)
                            local dead=after<=0
                            local intensity=config.BloodIntensity*config[intensities[kind]]*(officer and config.OfficerIntensity or 1)
                            if intensity>0 then
                                local elementalAttack=flags&elemental~=0
                                local power=math.min(1,(before-after)/35)
                                local density=intensity*math.max(0.32,1-0.77*(dist/maxDistance))*(elementalAttack and 0.69 or 1)
                                local size=math.min(1.48,math.sqrt(intensity))*(0.91+0.14*power)
                                if dist>maxDistance*0.68 then density=density*0.8 end
                                local event={victim=victim,address=va,attackerAddress=aa,id=id,flags=flags,age=age,kind=kind,source=source,target=target,
                                    projectile=vector(px,py,pz),damage=before-after,distance=dist,officer=officer,dead=dead,density=density,size=size,
                                    force=0.83+0.32*power,lift=0,score=dist+0.31*playerDist-(officer and 125 or 0)-(dead and 110 or 0)}
                                if kind=="charge" then
                                    if victim:IsNowHitFly() then event.lift,event.force=110,event.force*0.89
                                    elseif victim:IsNowHitDown() then event.lift=-82
                                    elseif victim:IsNowHitBack() then event.force=event.force*1.15 end
                                end
                                events[#events+1]=event
                            end
                        end
                    end
                end
            end
        end
        table.sort(events,function(a,b)
            if a.score==b.score then return a.id<b.id end
            return a.score<b.score
        end)
        return events
    end

    combat.contact=contact
    return combat
end

return Combat
