from pathlib import Path
from lupa.lua54 import LuaRuntime

root = Path(__file__).resolve().parents[1]
lua = LuaRuntime()
globals = lua.globals()
globals.root = root.as_posix()
lua.execute('local file = dofile; dofile = function(path) return file(root .. "/" .. path) end')
lua.execute(r'''
local geometry=dofile("Scripts/GoreGeometry.lua")
local Combat=dofile("Scripts/GoreCombat.lua")
local Renderer=dofile("Scripts/GoreEffects.lua")
local checks=0
local function check(v,description)
    assert(v,description)
    checks=checks+1
end

local cfg={BloodIntensity=1,NormalAttackIntensity=1,ChargeAttackIntensity=1.2,MusouIntensity=0.9,ProjectileIntensity=0.55,OfficerIntensity=1.15,
    EnableGroundSplatter=true,EnableWallSplatter=true,EnableBloodPools=true,BloodPoolSize=1,MaxActiveDecals=56,DecalLifetime=18,
    MaxEffectDistance=28,ParticleQuality=2,AffectAllies=true,AffectPlayer=true,DebugMode=false}

local expected={
    [0]="normal",[1]="charge",[4]="musou",[8]="musou",[256]="musou",
    [1024|1]="mounted",[536870912|1]="projectile",[1073741824|4]="projectile",
    [33554432]="elemental",[16]="elemental"
}
for flags,kind in pairs(expected) do check(Combat.kind(flags)==kind,"classify "..flags) end
check(Combat.kind(268435456)==nil,"exclude fixed-damage events")

local v=geometry.vector
local shape=geometry.dropMesh(22)
check(#shape.vertices==22*12 and #shape.triangles==22*60,"pooled mesh shape")
for _,j in ipairs(shape.triangles) do check(j>=0 and j<#shape.vertices,"triangle index") end
local launch={kind="normal",id=4,direction=v(1,0,0),force=1,size=1,lift=0}
local spray={}
geometry.spray(spray,launch,13)
check(geometry.update(shape,spray,13,22,0.04),"burst visible")
for _,p in ipairs(shape.vertices) do check(geometry.finite(p),"finite mesh vertex") end
local xy,motion=geometry.flight(spray[1],0.15)
local landing,down=geometry.flight(spray[1],0.6)
check(landing.X>xy.X and motion.X>down.X and down.Z<0 and landing.Z<xy.Z,"forward motion, drag and falling")
check(not geometry.update(shape,spray,13,22,0.6),"burst expires")
local same={}
geometry.spray(same,launch,13)
check(same[1].v.X==spray[1].v.X,"repeatable variation seed")
launch.id=9
geometry.spray(same,launch,13)
check(same[1].v.X~=spray[1].v.X,"different hit, different trajectory")

local detailed=geometry.dropMesh(22,true)
check(detailed.streamOffset==#shape.vertices,"stream shares the droplet section")
local stream={}
check(geometry.stream(stream,launch),"normal stream is available")
check(stream.count==1,"normal spray has one fork")
local function ringCenter(tube,ring)
    local start=detailed.streamOffset+(tube-1)*45+(ring-1)*5
    local center=v(0,0,0)
    for i=1,5 do center=geometry.add(center,detailed.vertices[start+i]) end
    return geometry.scale(center,0.2)
end
local function distance(a,b)
    local delta=geometry.sub(a,b)
    return math.sqrt(geometry.dot(delta,delta))
end
geometry.update(detailed,spray,13,22,stream.life*0.30,stream)
check(distance(ringCenter(1,9),ringCenter(2,1))<0.1,"first stream pieces meet before pinch")
check(ringCenter(2,9).X>ringCenter(1,1).X+6,"stream extends in the strike direction")
check(distance(ringCenter(3,9),ringCenter(2,5))>1,"branch diverges from the main stream")
for j=detailed.streamOffset+1,#detailed.vertices do
    check(geometry.finite(detailed.vertices[j]),"all animated stream vertices are finite")
end
for j=#shape.triangles+1,#detailed.triangles do
    local index=detailed.triangles[j]
    check(index>=detailed.streamOffset and index<#detailed.vertices,"all stream indices are in the pooled stream range")
end
geometry.update(detailed,spray,13,22,stream.life*0.80,stream)
check(distance(ringCenter(1,9),ringCenter(2,1))>1.5,"pinch produces a progressive gap")
check(distance(ringCenter(3,9),ringCenter(4,1))>1.5,"branch breaks independently")
geometry.spray(spray,launch,13)
local first=geometry.flight(spray[1],0.05)
geometry.shedDrops(spray,13,stream)
check(distance(first,geometry.flight(spray[1],0.05))==0,"surface trace keeps the original leading drop")
check(spray[13].delay>stream.feed and distance(spray[13].origin,v(0,0,0))>4,"a satellite separates from the stream in flight")
local shed,velocity=geometry.flight(spray[13],spray[13].delay)
check(distance(shed,spray[13].origin)<0.001 and geometry.dot(velocity,velocity)>20,"satellite inherits the strand position and velocity")
check(spray[13].radius<0.4 and spray[2].flatten~=spray[3].flatten,"small satellites and varied droplet silhouette")
geometry.update(detailed,spray,13,22,0.012,stream)
check(distance(ringCenter(1,1),v(0,0,0))<0.5,"initial stream remains connected to the origin")
local normalWidth, normalLife=stream.width, stream.life
local normalForce=stream.speed
launch.kind="charge"
check(geometry.stream(stream,launch) and stream.count==2,"Charge adds another branch")
check(stream.width>normalWidth and stream.life>normalLife and stream.speed>normalForce,"Charge is broader, longer and faster")
geometry.update(detailed,spray,13,22,stream.life*0.30,stream)
check(distance(ringCenter(5,1),ringCenter(5,9))>5,"second Charge branch is present")
local a,b,c=ringCenter(2,1),ringCenter(2,5),ringCenter(2,9)
local curvature=geometry.cross(geometry.sub(c,a),geometry.sub(b,a))
check(geometry.dot(curvature,curvature)>8,"charge silhouette bends away from the straight chord")
check(geometry.profiles.normal.count<geometry.profiles.charge.count and geometry.profiles.normal.life<geometry.profiles.charge.life,"normal impact uses fewer drops and expires sooner")

launch.kind="musou"
check(geometry.stream(stream,launch) and stream.count==2 and stream.width>normalWidth,"detailed Musou uses a larger structure")
launch.direction=v(0,0,1)
check(geometry.stream(stream,launch),"vertical strikes yield a usable basis")
geometry.update(detailed,spray,13,22,0.1,stream)
check(geometry.finite(ringCenter(2,9)) and ringCenter(2,9).Z>ringCenter(1,1).Z,"longitudinal geometry supports vertical strikes")
geometry.update(detailed,spray,13,22,0.6,stream)
for j=detailed.streamOffset+1,#detailed.vertices do
    check(geometry.dot(detailed.vertices[j],detailed.vertices[j])==0,"expired stream vertices are hidden")
end
launch.kind="projectile"
check(not geometry.stream(stream,launch),"projectile stays compact")

FName=function(s) return s end
LoadAsset=function() return {IsValid=function() return true end} end
local function noop() end
local function valid() return true end
local components, destroyed, traces=0,0,0
local owner={IsValid=valid,K2_DestroyActor=function() destroyed=destroyed+1 end}
owner.AddComponentByClass=function()
    components=components+1
    return {IsValid=valid,SetHiddenInGame=noop,SetCollisionEnabled=noop,SetCastShadow=noop,CreateMeshSection_LinearColor=noop,
        UpdateMeshSection_LinearColor=noop,SetMaterial=noop,GetNumSections=function() return 1 end,K2_SetWorldTransform=noop}
end
local world={SpawnActor=function() return owner end}
local lib={CreateDynamicMaterialInstance=function() return {IsValid=valid,SetVectorParameterValue=noop,SetScalarParameterValue=noop} end}
local plane=0
local system={LineTraceSingleForObjects=function(_,_,a,b,_,_,_,_,h)
    traces=traces+1
    if a.Z>plane and b.Z<plane then
        local t=(a.Z-plane)/(a.Z-b.Z)
        h.ImpactPoint=v(a.X+(b.X-a.X)*t,a.Y+(b.Y-a.Y)*t,plane)
        h.ImpactNormal=v(0,0,1)
        return true
    end
    return false
end}
local mathApi={Conv_RotatorToQuaternion=function() return {X=0,Y=0,Z=0,W=1} end,MakeRotFromZX=noop}
local r={system=system,math=mathApi,materialLib=lib}
local renderer=Renderer.new(r,geometry,world,cfg,noop)
for i=1,8 do renderer.update(i/60) end
check(components==10,"one root, one material holder and eight pooled spray components")
local total=0
for i=9,3600 do
    local time=i/60
    local start=traces
    renderer.update(time)
    for n=1,5 do
        local event={kind="musou",id=i*5+n,direction=v(1,0,0),origin=v(0,0,36),force=1,size=1,lift=0,density=1,distance=500}
        if renderer.emit(event,time) then total=total+1 end
    end
    check(traces-start<=7,"per-update trace limit")
end
check(total==renderer.stats.sprays and total>500 and total<3592*5,"sustains bounded Musou load")
check(renderer.stats.streams>0 and renderer.stats.streams<renderer.stats.sprays,"crowd load alternates streams and droplet-only effects")
check(renderer.stats.drops + 5*renderer.stats.streams <= 60*240 + 0.22*240,"streams and droplets share sustained emission credits")
check(renderer.stats.ground>0 and renderer.stats.wall==0,"trajectory reaches test floor")
check(components<=10+56 and renderer.stats.denied>0,"slot cap and backpressure")
renderer.clear()
check(destroyed==1,"effect-owner cleanup")
local function actor(address, class, x, side)
    return {
        bHidden=false, IsValid=valid, IsActorBeingDestroyed=function() return false end,
        GetAddress=function() return address end, WasRecentlyRendered=function() return true end,
        IsA=function(_,c) return c=="human" or c==class end,
        GetSide=function() return side end, IsLocallyControlled=function() return class=="player" end,
        IsNowAttackMotion=function() return false end, IsNowHitFly=function() return false end,
        IsNowHitDown=function() return false end, IsNowHitBack=function() return false end,
        K2_GetActorLocation=function() return v(x,0,0) end
    }
end
local living=actor(100,"human",400,1)
local officer=actor(200,"officer",550,1)
local player=actor(300,"player",200,0)
local manager={m_arpCharacterList={living,officer,player},GetAddress=function() return 999 end,
    BPGetPlayerCharacter=function(_,i) return i==0 and player or nil end}
local batches={
    {1,3,100,300,0,1,10,100,90,200,0,0,400,0,0,0,0,0},
    {1,3,100,300,0,1,10,100,90,200,0,0,400,0,0,0,0,0},
    {1,3,100,300,0,2,10,90,80,200,0,0,400,0,0,0,0,0},
    {2,3,200,300,4,3,10,10,0,200,0,0,550,0,0,0,0,0},
    {1,3,100,300,0,4,91,80,70,200,0,0,400,0,0,0,0,0},
    {1,3,100,300,0,5,10,70,60,200,0,0,-400,0,0,0,0,0}
}
local nextEvent=0
local camera={IsValid=valid,GetCameraLocation=function() return v(0,0,0) end,GetCameraRotation=noop}
local combat=Combat.new(geometry,{
    game={GetPlayerCameraManager=function() return camera end},math={GetForwardVector=function() return v(1,0,0) end},
    human="human",officer="officer",player="player"
},manager,cfg,function()
    nextEvent=nextEvent+1
    if batches[nextEvent] then return table.unpack(batches[nextEvent]) end
end)
combat.refreshPlayers()
combat.sampleCameras(0.1)
local selected=combat.collect(0.1)
check(#selected==3,"duplicate, stale, and behind-camera events are removed")
check(selected[1].kind=="musou" and selected[1].dead,"nearby officer knockout takes priority")
check(selected[2].id==1 and selected[3].id==2,"both damaging strikes on the same actor survive")
check(combat.contact(selected[2],0.1) and selected[2].origin.X==386 and selected[2].direction.X>0,"victim anchored contact proxy")


local sample=v(391,-12,39)
local weapon={IsValid=valid,DoesSocketExist=valid,GetSocketLocation=function() return sample end}
player.WeaponComponents={weapon}
player.IsNowAttackMotion=valid
combat.sampleCameras(0.12)
sample=v(401,-10,49)
combat.sampleCameras(0.14)
check(combat.contact(selected[2],0.14) and selected[2].contact=="weapon trail","recent weapon path supplies the origin")
check(selected[2].origin.Z>24 and selected[2].origin.Z<=46,"sweep controls height within the torso proxy")
local projectile={kind="projectile",target=v(400,0,0),source=v(200,0,0),victim=living}
check(not combat.contact(projectile,0.14),"missing projectile position is rejected safely")
print("Battlefield blood offline checks passed: "..checks)


''')
