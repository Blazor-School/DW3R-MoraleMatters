return function(e,done)
    local g=e.g
    local v,add,sub,mul=g.vector,g.add,g.sub,g.scale
    local p,n=e.patch,e.normal
    local up=v(0,0,1)
    local dir=g.unit(sub(v(1,0,0),mul(n,n.X)),v(1,0,0))
    local side=g.cross(n,dir)
    local receivers=dofile(e.directory.."Receivers.lua")(p,240)
    local project=dofile(e.directory.."Projector.lua")(e)
    local function groundMesh()
        local data=g.stain(113,false)
        local size=.28+11/15
        for i,vertex in ipairs(data.vertices) do
            local probe=add(p,add(mul(dir,vertex.X*size),mul(side,vertex.Y*size)))
            local pt,norm=e.landing.trace(add(probe,mul(n,7)),sub(probe,mul(n,7)))
            assert(pt and g.dot(norm,n)>.65,"Test footprint crossed a ledge")
            data.vertices[i]=sub(add(pt,mul(norm,.55)),p);data.normals[i]=norm
        end
        local mesh=e.renderer.new(e.world,p,v(1,0,0),v(0,1,0),up,function() return {data},{} end)
        mesh.draw(0);return mesh
    end
    local rows={
        {"clean"},
        {"mesh","mesh"},
        {"decal","decal",24,26.35},
        {"large","decal",24,180},
        {"deep","decal",100,180},
        {"receive","decal",24,180,true},
        {"blades","decal",100,180,true},
        {"bright","decal",100,180,true,false,"bright"},
        {"nativeTufts","tufts"},
        {"overlap","overlap"},
        {"bare",nil,nil,nil,false,true},
        {"bareMesh","mesh",nil,nil,false,true},
        {"bareDecal","decal",24,26.35,false,true},
        {"bareLarge","decal",100,180,false,true},
        {"restored"}
    }
    local active
    local function reset()
        if active then active.clear();active=nil end
        receivers.restore()
    end
    local function later(ms,fn)
        ExecuteInGameThreadWithDelay(ms,function()
            local ok,msg=pcall(fn)
            if not ok then reset();e.log("FAILED controls "..tostring(msg));done() end
        end)
    end
    local function series(view,i)
        reset()
        local row=rows[i]
        if not row then
            if view=="close" then
                e.game:SetGamePaused(e.player,false);e.view(e.wide,add(e.at,v(0,0,-8)))
                later(450,function() e.game:SetGamePaused(e.player,true);series("wide",1) end)
            else e.log("RESTORED "..#receivers.rows.." vegetation components");done() end
            return
        end
        receivers.set(row[5]==true,not row[6])
        if row[2]=="mesh" then active=groundMesh()
        elseif row[2]=="decal" then active=project(p,n,dir,row[3],row[4],row[7] or "base")
        elseif row[2]=="tufts" or row[2]=="overlap" then
            local brush=dofile(e.directory.."Blades.lua")(e,p,250)
            local ground=project(p,n,dir,24,180,"base")
            active={clear=function() brush.clear();ground.clear() end}
            e.log("Diagnostic tuft count "..brush.spot(p,dir,92,113))
            brush.spot(add(p,mul(side,86)),dir,22,41)
            brush.spot(add(p,mul(dir,-120)),side,24,57)
            if row[2]=="overlap" then brush.spot(add(p,mul(dir,44)),side,78,325) end
        end
        later(430,function()
            e.sys:ExecuteConsoleCommand(e.player,"Shot",e.pc)
            e.log("SHOT "..view.."_"..row[1])
            later(470,function() series(view,i+1) end)
        end)
    end
    e.game:SetGamePaused(e.player,false)
    e.view(add(p,v(-140,-200,150)),add(p,v(0,0,12)))
    later(450,function() e.game:SetGamePaused(e.player,true);series("close",1) end)
end
