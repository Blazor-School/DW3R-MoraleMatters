return function(root,player,g,renderer,world,game,sys,pc,view,log)
    local script=debug.getinfo(1,"S").source:gsub("^@","")
    local directory=script:match("^(.*[/\\])")
    local read=dofile(directory.."Frame.lua")
    local v,add=g.vector,g.add
    local east,north,up=v(1,0,0),v(0,1,0),v(0,0,1)
    local zero={Pitch=0,Yaw=0,Roll=0}
    local f=assert(io.open(root.."/origin.txt","r"))
    local x,y,z=f:read("*n","*n","*n");f:close()
    local surveyed=v(x,y,z)
    local base=v(60603,-33731,1717)
    local request=assert(io.open(root.."/play.txt","r"))
    local command=request:read("*l");request:close()
    if command:find("contact%-check") then
        local landing=dofile(directory.."Landing.lua")(directory,world,g,renderer,sys,{})
        local reader=read.new(root.."/GameMeshes/uneven-blood/",1)
        local function conform(age)
            local sections,stats=reader(age)
            local data=sections[1];local valid={};local changes={};local large=0
            local depthFile=assert(io.open(root.."/GameMeshes/uneven-blood/0002.depth","rb"))
            local depths=depthFile:read("*a");depthFile:close()
            for i,p in ipairs(data.vertices) do
                local start=add(surveyed,v(p.X,p.Y,1100))
                local hit,n=landing.trace(start,add(surveyed,v(p.X,p.Y,-1000)))
                local film=string.unpack("<f",depths,4*i-3)
                if hit then
                    local diff=hit.Z-surveyed.Z+film-p.Z
                    changes[#changes+1]=math.abs(diff)
                    valid[i]=math.abs(diff)<=12 and n.Z>.12
                    if valid[i] then p.Z=hit.Z-surveyed.Z+film;data.normals[i]=n else large=large+1 end
                end
            end
            local keep={}
            for i=1,#data.triangles,3 do
                local a,b,c=data.triangles[i],data.triangles[i+1],data.triangles[i+2]
                if valid[a+1] and valid[b+1] and valid[c+1] then
                    keep[#keep+1]=a;keep[#keep+1]=b;keep[#keep+1]=c
                end
            end
            table.sort(changes)
            log(("CONFORM raw=%d kept=%d rejectedVertices=%d deltaCm median=%.4f p95=%.4f max=%.4f"):format(#data.triangles/3,#keep/3,large,changes[math.floor(#changes*.5)],changes[math.floor(#changes*.95)],changes[#changes]))
            data.triangles=keep
            return sections,stats
        end
        game:SetGamePaused(player,false)
        view(add(surveyed,v(-270,-540,435)),add(surveyed,v(260,0,65)))
        ExecuteInGameThreadWithDelay(750,function()
            game:SetGamePaused(player,true)
            local active=renderer.new(world,surveyed,east,north,up,conform)
            local ok,msg=pcall(function() active.draw(.005) end)
            if not ok then log("CONFORM_FAILED "..tostring(msg));return end
            ExecuteInGameThreadWithDelay(700,function()
                sys:ExecuteConsoleCommand(player,"Shot",pc);log("SHOT terrain-conformed")
                ExecuteInGameThreadWithDelay(4500,function()
                    sys:ExecuteConsoleCommand(player,"Shot",pc);log("SHOT terrain-persistent");log("HOLD_UNTIL_RESET")
                end)
            end)
        end)
        return
    end
    local rows={
        {"flat-blood","flat-clean",0},
        {"flat-blood","flat-0150",1},
        {"flat-blood","flat-0700",2},
        {"flat-blood","flat-settled",3},
        {"flat-blood","flat-detail",3,true},
        {"uneven-blood","terrain-clean",0},
        {"uneven-blood","terrain-impact",1},
        {"uneven-blood","terrain-late",2},
    }
    local cube=world:SpawnActor(StaticFindObject("/Script/Engine.StaticMeshActor"),add(base,v(400,0,-6)),zero)
    local component=cube.StaticMeshComponent
    component:SetMobility(2)
    local slabMesh=LoadAsset("/Engine/BasicShapes/Cube.Cube")
    component:SetStaticMesh(slabMesh)
    cube:SetActorScale3D(v(12,11,.12))
    local active
    local function later(ms,fn)
        ExecuteInGameThreadWithDelay(ms,function()
            local ok,why=pcall(fn)
            if not ok then log("PLAY_FAILED "..tostring(why)) end
        end)
    end
    local function stage(i)
        if active then active.clear();active=nil end
        if i>#rows then
            cube:K2_DestroyActor()
            log("PLAY_DONE")
            return
        end
        local row=rows[i]
        local uneven=row[1]=="uneven-blood"
        local at=uneven and surveyed or base
        cube:SetActorHiddenInGame(uneven)
        local camera=uneven and v(-270,-540,435) or v(135,-660,525)
        local aim=uneven and v(260,0,65) or v(300,0,16)
        if row[4] then camera=v(95,-218,187);aim=v(190,-10,0) end
        game:SetGamePaused(player,false);view(add(at,camera),add(at,aim))
        later(750,function()
            game:SetGamePaused(player,true)
            if row[3]>0 then
                local fetch=read.new(root.."/GameMeshes/"..row[1].."/",1)
                active=renderer.new(world,at,east,north,up,fetch)
                local info=active.draw((row[3]-1)/200)
                log(("DRAW %s %d vertices %d triangles %d drop groups"):format(row[2],info.vertices,info.triangles,info.drops))
            end
            later(750,function()
                sys:ExecuteConsoleCommand(player,"Shot",pc)
                log("SHOT "..row[2])
                later(650,function() stage(i+1) end)
            end)
        end)
    end
    stage(1)
end
