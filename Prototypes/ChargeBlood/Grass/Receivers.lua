return function(center,radius)
    local rows={}
    for _,c in ipairs(FindAllOf("FoliageInstancedStaticMeshComponent") or {}) do
        if c:IsValid() and c.StaticMesh:IsValid() and c.StaticMesh:GetFullName():find("/Plants/Grass/",1,true)
                and #c:GetInstancesOverlappingSphere(center,radius,true)>0 then
            rows[#rows+1]={c=c,receive=c.bReceivesDecals,visible=c:IsVisible()}
        end
    end
    assert(#rows>0,"No grass components at test location")
    local function set(receive,visible)
        for _,r in ipairs(rows) do
            r.c:SetReceivesDecals(receive)
            r.c:SetVisibility(visible,false)
        end
    end
    local function restore()
        for _,r in ipairs(rows) do
            r.c:SetReceivesDecals(r.receive)
            r.c:SetVisibility(r.visible,false)
            assert(r.c.bReceivesDecals==r.receive and r.c:IsVisible()==r.visible)
        end
    end
    return {rows=rows,set=set,restore=restore}
end
