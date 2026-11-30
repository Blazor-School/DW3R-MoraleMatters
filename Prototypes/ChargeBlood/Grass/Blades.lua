-- Retain each tuft's native masked mesh, normals and wind material. Move only
-- selected source instances out of sight while their tinted counterparts show.
return function(e,center,radius)
    local g=e.g
    local sources=dofile(e.directory.."Receivers.lua")(center,radius).rows
    local identity={X=0,Y=0,Z=0,W=1}
    local unit=g.vector(1,1,1)
    local transform={Translation=g.vector(0,0,0),Rotation=identity,Scale3D=unit}
    local actor=e.world:SpawnActor(StaticFindObject("/Script/Engine.Actor"),center,{Pitch=0,Yaw=0,Roll=0})
    actor:AddComponentByClass(StaticFindObject("/Script/Engine.SceneComponent"),false,transform,false)
    local cls=StaticFindObject("/Script/Engine.InstancedStaticMeshComponent")
    local groups,sites={},{}
    local function copy(t)
        return {Translation=g.vector(t.Translation.X,t.Translation.Y,t.Translation.Z),
            Scale3D=g.vector(t.Scale3D.X,t.Scale3D.Y,t.Scale3D.Z),
            Rotation={X=t.Rotation.X,Y=t.Rotation.Y,Z=t.Rotation.Z,W=t.Rotation.W}}
    end
    local function group(source,level)
        local key=source:GetAddress()..":"..level
        if groups[key] then return groups[key] end
        local c=actor:AddComponentByClass(cls,false,transform,false)
        assert(c:SetStaticMesh(source.StaticMesh))
        c:SetCollisionEnabled(0);c:SetReceivesDecals(false)
        for slot=0,source:GetNumMaterials()-1 do
            local mat=c:CreateDynamicMaterialInstance(slot,source:GetMaterial(slot))
            local tint=level==1 and {R=2.9,G=.023,B=.048,A=1} or {R=.88,G=.009,B=.022,A=1}
            mat:SetVectorParameterValue(FName("MW_BaseColorCorrection"),tint)
            mat:SetVectorParameterValue(FName("MW_SubSurfaceColor"),tint)
            mat:SetScalarParameterValue(FName("MW_SubSurfaceMultiplier"),.12)
            mat:SetScalarParameterValue(FName("MW_RoughnessMultiplier"),.72)
        end
        groups[key]=c
        return c
    end
    for _,r in ipairs(sources) do
        local count=r.c:GetInstanceCount()
        e.log("Scanning "..count.." instances on "..r.c:GetFullName())
        for id=0,count-1 do
            local t={}
            if r.c:GetInstanceTransform(id,t,true) then
                local d=g.sub(t.Translation,center)
                if g.dot(d,d)<radius*radius then
                    local original=copy(t)
                    local hidden=copy(t);hidden.Translation.Z=hidden.Translation.Z-1200
                    sites[#sites+1]={source=r.c,id=id,t=original,hidden=hidden,level=0}
                end
            end
        end
    end
    e.log("Indexed "..#sites.." native tufts")
    local nearest,dist=nil,math.huge
    for _,s in ipairs(sites) do
        local diff=g.sub(s.t.Translation,center)
        if g.dot(diff,diff)<dist then nearest=s;dist=g.dot(diff,diff) end
    end
    if nearest then
        local t=nearest.t.Translation
        e.log(("Nearest returned tuft %.1f %.1f %.1f (%.1f cm)"):format(t.X,t.Y,t.Z,math.sqrt(dist)))
    end
    local function showSite(s,on)
        assert(s.source:UpdateInstanceTransform(s.id,on and s.hidden or s.t,true,true,true),"Source tuft transform refused")
    end
    local function stain(s,level)
        if level==s.level then return end
        if s.clone then s.clone:UpdateInstanceTransform(s.cloneId,s.hidden,true,true,true)
        else showSite(s,true) end
        s.clone=group(s.source,level);s.cloneId=s.clone:AddInstance(s.t,true);s.level=level
    end
    local function spot(p,dir,size,seed)
        local side=g.cross(g.vector(0,0,1),dir)
        local phase=(seed%997)*.037
        local count=0
        for _,s in ipairs(sites) do
            local d=g.sub(s.t.Translation,p)
            if math.abs(d.Z)<95 and math.abs(d.X)<size*1.7 and math.abs(d.Y)<size*1.7 then
                local a,b=g.dot(d,dir)/size,g.dot(d,side)/(size*.65)
                local angle=math.atan(b,a)
                local edge=.88+.18*math.sin(3*angle+phase)+.12*math.cos(5*angle-phase)
                if a*a+b*b<edge*edge then
                    stain(s,math.min(2,s.level+1));count=count+1
                end
            end
        end
        return count
    end
    local function visible(on)
        for _,s in ipairs(sites) do if s.level>0 then showSite(s,on) end end
        for _,c in pairs(groups) do c:SetVisibility(on,false) end
    end
    return {spot=spot,visible=visible,clear=function() visible(false);actor:K2_DestroyActor() end}
end
