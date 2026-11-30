return function(directory,player,g,renderer)
    local world=player:GetWorld()
    local game=StaticFindObject("/Script/Engine.Default__GameplayStatics")
    local sys=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    local mathApi=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    local pc=game:GetPlayerController(player,0)
    local root=directory:match("^(.-)[/\\]Live[/\\]")
    local function log(s) print("[Continuous] "..s.."\n") end
    local v=g.vector
    local target=v(60603,-33731,717)
    local eye=v(60150,-34402,1145)
    local camera=world:SpawnActor(StaticFindObject("/Script/Engine.CameraActor"),eye,{Pitch=0,Yaw=0,Roll=0})
    local function view(pos,aim)
        camera:K2_SetActorLocationAndRotation(pos,mathApi:FindLookAtRotation(pos,aim),false,{},true)
        pc:SetViewTargetWithBlend(camera,0,0,0,false)
    end
    local subject=player:IsRiding() and player:GetRidedHorse() or player
    subject:K2_TeleportTo(g.add(target,v(-280,-180,35)),{Pitch=0,Yaw=32,Roll=0})
    view(eye,target)
    local landing=dofile(directory.."Landing.lua")(directory,world,g,renderer,sys,{})
    local function survey()
        local origin,ray={},{}
        assert(pc:DeprojectScreenPositionToWorld(.37*1920,.073*1080,origin,ray))
        local rock=assert(landing.trace(origin,g.add(origin,g.scale(ray,20000))))
        local base=v(rock.X-520,rock.Y-100,rock.Z)
        local ground=assert(landing.trace(g.add(base,v(0,0,800)),g.sub(base,v(0,0,1200))))
        base.Z=ground.Z
        local f=assert(io.open(root.."/terrain.tsv","w"))
        f:write("x_m\ty_m\tz_m\tnz\tsurface\tcomponent\n")
        local names={}
        for j=-50,50 do for i=-12,100 do
            local at=g.add(base,v(i*10,j*10,0))
            local p,n,hit=landing.trace(g.add(at,v(0,0,1100)),g.sub(at,v(0,0,1000)))
            if p then
                local name=landing.receiver(hit) or "unresolved"
                local surface=game:GetSurfaceType(hit)
                names[name]=true
                f:write(("%.2f\t%.2f\t%.4f\t%.4f\t%s\t%s\n"):format(i*.10,j*.10,(p.Z-base.Z)/100,n.Z,tostring(surface),name))
            end
        end end
        f:close()
        local a=assert(io.open(root.."/origin.txt","w"));a:write(base.X.." "..base.Y.." "..base.Z);a:close()
        for name in pairs(names) do log("SURFACE "..name) end
        log("SURVEY_DONE")
    end
    ExecuteInGameThreadWithDelay(900,function()
        game:SetGamePaused(player,true)
        local prior=io.open(root.."/origin.txt","r")
        if prior then prior:close();log("Using saved collision survey")
        else local ok,err=pcall(survey);if not ok then log("survey error "..tostring(err)) end end
        local last=""
        LoopInGameThreadWithDelay(250,function()
            local f=io.open(root.."/play.txt","r");if not f then return end
            local command=f:read("*l");f:close()
            if command==last then return end
            last=command
            local success,msg=pcall(function() dofile(directory.."LiquidPlayback.lua")(root,player,g,renderer,world,game,sys,pc,view,log) end)
            if not success then log("playback error "..tostring(msg)) end
        end)
    end)
end
