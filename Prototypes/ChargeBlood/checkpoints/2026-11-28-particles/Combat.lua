-- Record a native damaging melee Charge with an isolated spectator camera.
return function(directory,player,g,renderer,fluid)
    local function valid(o) return o and o:IsValid() end
    local function log(s) print("[ChargeParticleCombat] "..s.."\n") end
    local game=StaticFindObject("/Script/Engine.Default__GameplayStatics")
    local mathApi=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    local system=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    local manager=FindFirstOf("CharacterManager")
    local controller=game:GetPlayerController(player,0)
    local oldView=controller:GetViewTarget()
    local world=player:GetWorld()
    local root=directory:match("^(.-)[/\\]ue4ss[/\\]")
    local api=assert(package.loadlib(root.."/MoraleMatters.asi","MoraleMatters_Query"))
    local combat=dofile(directory.."GoreCombat.lua")
    local resources={game=game,math=mathApi,chest=FName("SK_Spine02"),
        human=StaticFindObject("/Script/Refine.AppCharacterHuman"),
        officer=StaticFindObject("/Script/Refine.AppCharacterBushouBase"),
        player=StaticFindObject("/Script/Refine.AppCharacterPlayer")}
    local observer=combat.new(g,resources,manager,{},nil)
    local origin,x,y,z=g.vector(0,0,0),g.vector(1,0,0),g.vector(0,1,0),g.vector(0,0,1)
    local frames={}
    local phase="prepare"
    local oldPause=game:IsGamePaused(player)
    local spectator,focus,impact,shown,started
    local lastShot=-math.huge
    local function restoreCamera()
        if valid(oldView) and valid(controller) then controller:SetViewTargetWithBlend(oldView,0,0,0,false) end
        if valid(spectator) then spectator:K2_DestroyActor() end
    end
    local function finish(message)
        phase="done"
        api(23,0)
        for _,frame in pairs(frames) do frame.clear() end
        frames={}
        if not oldPause and game:IsGamePaused(player) then game:SetGamePaused(player,false) end
        if message=="completed continuous burst" then ExecuteInGameThreadWithDelay(1050,restoreCamera) else restoreCamera() end
        log(message)
    end
    local function protect(fn)
        local ok,err=pcall(fn)
        if not ok then finish("failed "..tostring(err)) end
    end
    local function frameFight(at,direction,now)
        local lateral=g.unit(g.cross(direction,z),y)
        local aim=g.add(at,g.scale(direction,55))
        local eye=g.add(at,g.add(g.scale(lateral,470),g.add(g.scale(direction,-100),g.vector(0,0,195))))
        local rotation=mathApi:FindLookAtRotation(eye,aim)
        if valid(spectator) then spectator:K2_SetActorLocationAndRotation(eye,rotation,false,{},true)
        else spectator=world:SpawnActor(StaticFindObject("/Script/Engine.CameraActor"),eye,rotation) end
        assert(valid(spectator),"The spectator camera could not be created")
        controller:SetViewTargetWithBlend(spectator,0,0,0,false)
        focus,lastShot=at,now
    end
    local function stageObserver(now)
        local here=player:K2_GetActorLocation()
        local nearest,best=nil,math.huge
        local enemies=manager.m_arpSortedUnitizedEnemyList
        for i=1,#enemies do
            local enemy=enemies[i]
            if valid(enemy) and enemy:IsA(resources.human) and enemy:GetSide()~=player:GetSide() and not enemy:IsDead() then
                local d=g.sub(enemy:K2_GetActorLocation(),here)
                if g.dot(d,d)<best then nearest,best=enemy,g.dot(d,d) end
            end
        end
        if not nearest then return end
        local at=nearest:K2_GetActorLocation()
        local dir=g.unit(g.vector(at.X-here.X,at.Y-here.Y,0),x)
        local point=g.add(at,g.add(g.scale(dir,-550),g.vector(0,0,16)))
        local yaw={Pitch=0,Yaw=math.deg(math.atan(dir.Y,dir.X)),Roll=0}
        local horse=player:GetRidedHorse()
        local subject=player:IsRiding() and valid(horse) and horse or player
        if best>700^2 then subject:K2_TeleportTo(point,yaw) end
        frameFight(g.add(at,g.vector(0,0,30)),dir,now)
    end
    local function prepare(i)
        if i>24 then
            if not oldPause then game:SetGamePaused(player,false) end
            api(23,1)
            phase="observe"
            started=game:GetTimeSeconds(player)
            stageObserver(started)
            log("armed spectator")
            return
        end
        local frame=renderer.new(world,origin,x,y,z,fluid)
        frames[i]=frame
        frame.visible(false)
        frame.draw(i/60)
        collectgarbage("collect")
        ExecuteInGameThreadWithDelay(30,function() protect(function() prepare(i+1) end) end)
    end
    local function tick()
        local now=game:GetTimeSeconds(player)
        if phase=="play" then
            local age=now-impact
            if age>.4 then finish("completed continuous burst");return end
            local sample=math.min(24,math.floor(age*60+.5))
            if shown~=sample then
                frames[shown].visible(false)
                frames[sample].visible(true)
                shown=sample
                log(("shown %d at %.4f frame %d"):format(sample,age,system:GetFrameCount()))
            end
            return
        end
        if now-started>60 then finish("no confirmed nearby Charge in 60 seconds");return end
        local list=manager.m_arpCharacterList
        for i=1,64 do
            local v,a,va,aa,flags,id,age,before,after,sx,sy,sz,px,py,pz=api(24,manager:GetAddress())
            if not v then return end
            local victim,attacker=list[v],list[a]
            if valid(victim) and valid(attacker) and victim:GetAddress()==va and attacker:GetAddress()==aa
                and victim:IsA(resources.human) and attacker:IsA(resources.human) and not victim.bHidden
                and age<=90 and before>after then
                local event={kind=combat.kind(flags),victim=victim,attackerAddress=aa,source=g.vector(sx,sy,sz),target=g.vector(px,py,pz)}
                if (event.kind=="normal" or event.kind=="charge") and observer.contact(event,now) then
                    local d=focus and g.sub(event.origin,focus)
                    local near=d and g.dot(d,d)<255^2
                    if event.kind=="charge" and (near or now-started>6) then
                        if not near then frameFight(event.origin,event.direction,now) end
                        local rotation=mathApi:MakeRotFromXZ(event.direction,z)
                        for _,frame in pairs(frames) do frame.place(event.origin,rotation) end
                        phase,impact="play",now-age*.001
                        shown=math.min(24,math.floor(age*.06+.5))
                        frames[shown].visible(true)
                        log(("confirmed id=%d flags=%d HP %.3f -> %.3f age=%dms source=%s %s frame=%d firstPose=%d sameShot=%s"):format(
                            id,flags,before,after,age,aa==player:GetAddress() and "player" or "AI",event.contact,system:GetFrameCount(),shown,tostring(near)))
                        return
                    elseif not near and now-lastShot>1.3 then
                        frameFight(event.origin,event.direction,now)
                    end
                end
            end
        end
    end
    game:SetGamePaused(player,true)
    log("preparing 25 solved poses")
    protect(function() prepare(0) end)
    LoopInGameThreadWithDelay(5,function()
        if phase=="observe" or phase=="play" then protect(tick) end
    end)
end
