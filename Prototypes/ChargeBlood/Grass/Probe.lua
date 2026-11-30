return function(e,done)
    local g=e.g
    local origin,ray={},{}
    assert(e.pc:DeprojectScreenPositionToWorld(1920*.49,1080*.81,origin,ray))
    local p,n,hit=e.landing.trace(origin,g.add(origin,g.scale(ray,10000)))
    assert(p)
    e.patch=p;e.normal=n
    e.log(("PATCH %.1f %.1f %.1f %s"):format(p.X,p.Y,p.Z,e.landing.receiver(hit)))
    local found={}
    for _,class in ipairs({"GrassInstancedStaticMeshComponent","HierarchicalInstancedStaticMeshComponent","InstancedStaticMeshComponent"}) do
        local comps=FindAllOf(class) or {}
        e.log("CLASS "..class.." count="..#comps)
        for _,c in ipairs(comps) do
            if c:IsValid() and c.StaticMesh:IsValid() and not found[c:GetAddress()] then
                local ids=c:GetInstancesOverlappingSphere(p,180,true)
                if #ids>0 then
                    found[c:GetAddress()]=true
                    e.log(("CANDIDATE %s %s count=%d decals=%s material=%s"):format(c:GetFullName(),c.StaticMesh:GetFullName(),#ids,tostring(c.bReceivesDecals),c:GetMaterial(0):GetFullName()))
                end
            end
        end
    end
    local brush=dofile(e.directory.."Blades.lua")(e,p,250)
    brush.clear()
    done()
end
