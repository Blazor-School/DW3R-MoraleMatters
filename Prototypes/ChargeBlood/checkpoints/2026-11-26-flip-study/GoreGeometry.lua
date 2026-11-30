local Geometry = {}

function Geometry.vector(x, y, z)
    return {X=x, Y=y, Z=z}
end
local vector = Geometry.vector

function Geometry.add(a,b)
    return vector(a.X+b.X,a.Y+b.Y,a.Z+b.Z)
end

function Geometry.sub(a,b)
    return vector(a.X-b.X,a.Y-b.Y,a.Z-b.Z)
end

function Geometry.scale(a,s)
    return vector(a.X*s,a.Y*s,a.Z*s)
end

function Geometry.dot(a,b)
    return a.X*b.X+a.Y*b.Y+a.Z*b.Z
end
local dot = Geometry.dot
local scale = Geometry.scale

function Geometry.cross(a,b)
    return vector(a.Y*b.Z-a.Z*b.Y,a.Z*b.X-a.X*b.Z,a.X*b.Y-a.Y*b.X)
end

function Geometry.unit(a, alternative)
    local n = dot(a,a)
    if n < 1e-8 or n ~= n or n == math.huge then return alternative end
    return scale(a,1/math.sqrt(n))
end

function Geometry.finite(v)
    if not v then return false end
    return math.abs(v.X)<1e7 and math.abs(v.Y)<1e7 and math.abs(v.Z)<1e7
end

function Geometry.random(seed)
    local state = seed%2147483646+1
    return function()
        state = state*48271%2147483647
        return state/2147483647
    end
end

-- Rounded ends and two offset rings. Per-drop skew, roll and flattening
-- vary the silhouette without changing the pooled index buffer.
local shape = {
    {0.91,0,0}, {0.28,0.94,0}, {0.31,0.28,0.91}, {0.23,-0.82,0.43},
    {0.27,-0.63,-0.65}, {0.22,0.35,-0.88},
    {-0.43,0.70,0.05}, {-0.38,0.26,0.70}, {-0.35,-0.66,0.35},
    {-0.34,-0.42,-0.59}, {-0.40,0.18,-0.64}, {-0.87,0,0}
}
local function tri(mesh,a,b,c)
    local t = mesh.triangles
    t[#t+1],t[#t+2],t[#t+3] = a,b,c
end

local function makeMesh()
    return {vertices={},normals={},triangles={}}
end

local function vertex(mesh, point, normal)
    local i=#mesh.vertices
    mesh.vertices[i+1],mesh.normals[i+1] = point,normal
    return i
end

local ringCount, ringSides, tubeCount, webCount = 9, 5, 5, 4
local tubeVertices = ringCount*ringSides
local ringOffsets = {}
for i=1,ringSides do
    local theta = 2*math.pi*(i-1)/ringSides
    ringOffsets[i] = {math.cos(theta),math.sin(theta)}
end

local function addStreamTopology(mesh)
    mesh.streamOffset = #mesh.vertices
    for _=1,tubeCount do
        local base = #mesh.vertices
        for _=1,tubeVertices do vertex(mesh,vector(0,0,0),vector(0,0,1)) end
        for ring=0,ringCount-2 do
            for side=0,ringSides-1 do
                local a = base+ring*ringSides+side
                local b = base+ring*ringSides+(side+1)%ringSides
                tri(mesh,a,a+ringSides,b)
                tri(mesh,b,a+ringSides,b+ringSides)
            end
        end
    end
    for _=1,webCount do
        local base = #mesh.vertices
        for _=1,6 do vertex(mesh,vector(0,0,0),vector(0,0,1)) end
        for i=0,2,2 do
            local a = base+i
            tri(mesh,a,a+1,a+2)
            tri(mesh,a+1,a+3,a+2)
            tri(mesh,a,a+2,a+1)
            tri(mesh,a+1,a+2,a+3)
        end
    end
end

function Geometry.dropMesh(capacity, detailed)
    local mesh = makeMesh()
    for i=1,capacity do
        local k=#mesh.vertices
        for _, _ in ipairs(shape) do vertex(mesh,vector(0,0,0),vector(0,0,1)) end
        for n=1,5 do
            local j=n%5+1
            tri(mesh,k,k+j,k+n)
            tri(mesh,k+n,k+j,k+n+5)
            tri(mesh,k+j,k+j+5,k+n+5)
            tri(mesh,k+11,k+n+5,k+j+5)
        end
    end
    if detailed then addStreamTopology(mesh) end
    return mesh
end

local profiles = {
    normal={speed=330, spread=0.30, lift=66, life=0.205, count=9, size=0.76},
    charge={speed=560, spread=0.52, lift=112, life=0.34, count=17, size=1.02},
    musou={speed=465, spread=0.39, lift=99, life=0.28, count=11, size=0.91},
    mounted={speed=505, spread=0.39, lift=56, life=0.31, count=14, size=1.05},
    projectile={speed=280, spread=0.16, lift=55, life=0.24, count=7, size=0.78},
    elemental={speed=430, spread=0.4, lift=130, life=0.28, count=9, size=1.06}
}
Geometry.profiles = profiles
local add, cross, unit = Geometry.add, Geometry.cross, Geometry.unit
local up, east = vector(0,0,1), vector(1,0,0)
local north = vector(0,1,0)
local function clamp01(x) return math.max(0,math.min(1,x)) end

function Geometry.spray(pool, event, count)
    local random = Geometry.random(event.id*271+23)
    local p = profiles[event.kind]
    local right = unit(cross(up,event.direction),vector(0,1,0))
    for i=1,count do
        local d = pool[i] or {}
        pool[i] = d
        local side = (random()+random()-1)*p.spread
        local power = i==1 and 0.82+random()*0.30 or 0.32+random()*0.69
        local forward = p.speed * power * event.force
        local flow = add(event.direction,scale(right,side))
        d.v = add(scale(flow,forward),vector(0,0,p.lift*(random()*1.55-0.4)+event.lift))
        d.radius = (0.26+0.64*random()^1.7)*p.size*event.size
        d.drift = 2.9+random()*2.5
        d.delay = i==1 and 0 or random()*0.041
        d.life = p.life*(0.68+random()*0.5)
        d.origin = scale(right,(random()-0.5)*3)
        d.flatten = 0.58+0.43*random()
        d.skew = (random()-0.5)*0.56
        d.roll = random()*2*math.pi
        d.stretch = 0.38+random()*0.68
        d.cut = nil
    end
end

function Geometry.flight(drop,t)
    t = math.max(0,t-drop.delay)
    local decay = math.exp(-drop.drift*t)
    local travel = (1-decay)/drop.drift
    local point = add(add(drop.origin,scale(drop.v,travel)),vector(0,0,-490*t*t))
    local velocity = add(scale(drop.v,decay),vector(0,0,-980*t))
    return point,velocity
end

-- Speed, width, connected lifetime, spread and branch count.
local streamProfiles = {
    normal   ={0.79,0.86,0.106,0.47,1},
    mounted  ={0.96,1.4,0.153,0.70,1},
    charge   ={1.21,2.25,0.207,1.02,2},
    musou    ={1.14,1.64,0.176,0.87,2},
    elemental={0.88,1.26,0.132,0.72,1}
}

function Geometry.stream(state, event)
    local profile = streamProfiles[event.kind]
    if not profile then return false end
    local random = Geometry.random(event.id*1063+1543)
    local p = profiles[event.kind]
    state.forward = event.direction
    local right = unit(cross(up,event.direction),north)
    local lift = cross(event.direction,right)
    local roll = (random()-0.5)*1.35
    state.side = add(scale(right,math.cos(roll)),scale(lift,math.sin(roll)))
    state.vertical = cross(event.direction,state.side)
    state.speed = p.speed*profile[1]*event.force
    state.lift = (p.lift*0.74+event.lift)*event.force
    state.life = profile[3]*(0.93+0.14*random())
    state.feed = state.life*(0.24+0.07*random())
    state.width = profile[2]*event.size*(0.86+0.22*random())
    state.bend = (random()<0.5 and -1 or 1)*(0.10+0.15*random())
    state.rise = (random()-0.40)*0.48
    state.phase = random()*2*math.pi
    state.count = profile[5]
    state.breakAt = 0.55+random()*0.13
    local sign = random()<0.5 and -1 or 1
    for i=1,state.count do
        local branch = state[i] or {}
        state[i] = branch
        branch.root = i==1 and 0.18+random()*0.13 or 0.38+random()*0.12
        branch.reach = 0.76+random()*0.22
        branch.side = sign*profile[4]*(0.35+random()*0.25)
        branch.height = profile[4]*(0.12+random()*0.24)*(i==1 and 1 or -1)
        branch.phase = random()*2*math.pi
        branch.breakAt = 0.54+random()*0.19
        sign = -sign
    end
    return true
end

local function streamFrame(s,age)
    local elapsed = math.max(0.002,age)
    local rearAge = math.max(0,elapsed-s.feed)
    return {
        reach=(1-math.exp(-3.4*elapsed))*s.speed/3.4,
        rear=(1-math.exp(-3.4*rearAge))*s.speed*0.82/3.4,
        lift=s.lift*(1-math.exp(-3.4*elapsed))/3.4,
        gravity=490*elapsed*elapsed,
        progress=elapsed/s.life
    }
end

local function streamPoint(s, branch, reach, frame)
    local u = branch and (branch.root+(branch.reach-branch.root)*reach) or reach
    local breadth = frame.reach-frame.rear*0.72
    local twist = s.phase+u*7.2+frame.progress*1.5
    local lateral = u*(s.bend*u+0.14*math.sin(twist)+0.035*math.sin(2.2*twist))
    local elevation = u*(s.rise*u+0.09*math.cos(twist*1.35))
    if branch then
        local spread = reach*(1.48-0.48*reach)
        local curl = math.sin(branch.phase+reach*8.8+frame.progress)*reach
        lateral = lateral+branch.side*spread+curl*0.095
        elevation = elevation+branch.height*spread+0.079*curl
    end
    local along = frame.rear+(frame.reach-frame.rear)*u
    local x,y = breadth*lateral,breadth*elevation
    return vector(s.forward.X*along+s.side.X*x+s.vertical.X*y,
        s.forward.Y*along+s.side.Y*x+s.vertical.Y*y,
        s.forward.Z*along+s.side.Z*x+s.vertical.Z*y+frame.lift*u-frame.gravity*(0.2+0.8*u))
end

local function pinchAt(progress, start, endAt)
    return clamp01((progress-start)/(endAt-start))
end

local function detachedRange(split, pinch)
    local from = split+0.16*pinch
    return from,math.max(from+0.015,1+0.06*pinch-0.22*pinch^2)
end

local function fragmentPoint(s,branch,age)
    local frame = streamFrame(s,age)
    local split = branch and branch.breakAt or s.breakAt
    local pinch = pinchAt(frame.progress,branch and 0.34 or 0.42,0.93)
    local from,to = detachedRange(split,pinch)
    return streamPoint(s,branch,from+(to-from)*0.87,frame)
end

-- The new drops start on the retreating strand and inherit its velocity.
-- The first ballistic drop remains the one used by the surface trace.
function Geometry.shedDrops(drops,count,s)
    for i=1,math.min(s.count+1,count-2) do
        local branch = i>1 and s[i-1] or nil
        local delay = s.life*(0.64+0.083*(i-1))
        local start = fragmentPoint(s,branch,delay)
        local ahead = fragmentPoint(s,branch,delay+0.004)
        local drop = drops[count-i+1]
        drop.origin = start
        drop.v = scale(Geometry.sub(ahead,start),250)
        drop.delay = delay
        drop.radius = math.min(drop.radius,s.width*(0.17+0.03*i))
        drop.life = (0.09+0.075*drop.stretch)*(s.count==1 and 0.82 or 1.0)
        drop.stretch = drop.stretch*0.7
    end
end

local function resetStream(mesh)
    for i=mesh.streamOffset+1,#mesh.vertices do
        local v = mesh.vertices[i]
        v.X,v.Y,v.Z = 0,0,0
    end
end

local function writeTube(mesh,index,s,branch,from,to,frame,width,startTaper,endTaper)
    local base = mesh.streamOffset+(index-1)*tubeVertices
    local phase = branch and branch.phase or s.phase
    local center = streamPoint(s,branch,from,frame)
    local step = (to-from)/(ringCount-1)
    for ring=0,ringCount-1 do
        local f = ring/(ringCount-1)
        local u = from+step*ring
        local nextPoint = streamPoint(s,branch,u+step,frame)
        local axis = unit(Geometry.sub(nextPoint,center),s.forward)
        local side = unit(cross(s.vertical,axis),s.side)
        local vertical = cross(axis,side)
        local wobble = phase+u*21+frame.progress*2.1
        local taper = math.min(1,startTaper+f*3.1,endTaper+(1-f)*2.4)
        local radius = width*taper*(1-0.47*u)*(0.76+0.27*math.sin(wobble)+0.17*math.cos(u*34+phase))
        for j,offset in ipairs(ringOffsets) do
            local radial = radius*(1+0.24*offset[1]*math.cos(wobble*0.56))
            local y,z = offset[1],offset[2]
            local k = base+ring*ringSides+j
            local v,n = mesh.vertices[k],mesh.normals[k]
            v.X,v.Y,v.Z = center.X+(side.X*y+vertical.X*z*0.77)*radial,
                center.Y+(side.Y*y+vertical.Y*z*0.77)*radial,center.Z+(side.Z*y+vertical.Z*z*0.77)*radial
            n.X,n.Y,n.Z = side.X*y+vertical.X*z,side.Y*y+vertical.Y*z,side.Z*y+vertical.Z*z
        end
        center = nextPoint
    end
end

-- The separated bands leave open gaps. A wider band peels back first,
-- then the fine connection gives way as its strand starts to pinch.
local function writeWeb(mesh,index,s,branch,frame,near,far,thinAt)
    local shrink = pinchAt(frame.progress,thinAt,thinAt+0.28)
    if shrink==1 then return end
    local base = mesh.streamOffset+tubeCount*tubeVertices+(index-1)*6
    local center = (near+far)*0.5
    local halfSpan = (far-near)*0.5*(1-shrink)
    for i=0,2 do
        local t = center+(i-1)*halfSpan
        local tubeU = branch.root+(branch.reach-branch.root)*t
        local a = streamPoint(s,nil,tubeU,frame)
        local b = streamPoint(s,branch,t,frame)
        if i==1 then
            b = add(b,scale(Geometry.sub(a,b),shrink*0.16))
        else
            local edge = i==0 and 0.22 or 0.30
            a = add(a,scale(Geometry.sub(b,a),edge+shrink*0.28))
        end
        local k = base+i*2
        local v1,v2 = mesh.vertices[k+1],mesh.vertices[k+2]
        local n1,n2 = mesh.normals[k+1],mesh.normals[k+2]
        local n = s.vertical
        v1.X,v1.Y,v1.Z = a.X,a.Y,a.Z
        v2.X,v2.Y,v2.Z = b.X,b.Y,b.Z
        n1.X,n1.Y,n1.Z = n.X,n.Y,n.Z
        n2.X,n2.Y,n2.Z = n.X,n.Y,n.Z
    end
end

local function writeSplit(mesh,first,s,branch,frame,width,start)
    local split = branch and branch.breakAt or s.breakAt
    local pinch = pinchAt(frame.progress,start,0.93)
    local from,to = detachedRange(split,pinch)
    writeTube(mesh,first,s,branch,0,split-0.11*pinch,frame,width,0.77,1-0.97*pinch)
    writeTube(mesh,first+1,s,branch,from,to,frame,width,1-0.94*pinch,0.19)
end

local function updateStream(mesh, s, age)
    if not s or age>=s.life then
        if mesh.streamVisible then resetStream(mesh); mesh.streamVisible=false end
        return false
    end
    resetStream(mesh)
    mesh.streamVisible=true
    local frame = streamFrame(s,age)
    local p = frame.progress
    local width = s.width*(0.42+0.58*clamp01(p*9))*(1-p^1.75)
    writeSplit(mesh,1,s,nil,frame,width,0.42)
    writeSplit(mesh,3,s,s[1],frame,width*0.52,0.34)
    writeWeb(mesh,1,s,s[1],frame,0.04,0.22,0.27)
    if s.count==2 then
        local branch = s[2]
        local peel = pinchAt(p,0.43,0.87)
        writeTube(mesh,5,s,branch,0.28*peel,1-0.19*peel,frame,width*0.41,0.76-0.70*peel,0.18)
        writeWeb(mesh,2,s,s[1],frame,0.29,0.40,0.21)
        writeWeb(mesh,3,s,branch,frame,0.05,0.25,0.31)
        writeWeb(mesh,4,s,branch,frame,0.32,0.44,0.23)
    end
    return true
end

function Geometry.update(mesh, drops, count, capacity, age, stream)
    local visible = false
    for i=1,capacity do
        local d = drops[i]
        local t = d and age-d.delay
        local active = i<=count and age+0.003>=d.delay and age<(d.cut or 1) and t<d.life
        local k=(i-1)*#shape
        if active then
            visible = true
            local p, vel = Geometry.flight(d,age)
            local axis = unit(vel,east)
            local right = unit(cross(up,axis),north)
            local lift = cross(axis,right)
            local angle = d.roll+t*5
            local side = add(scale(right,math.cos(angle)),scale(lift,math.sin(angle)))
            local vertical = cross(axis,side)
            local width = d.radius*(1-0.81*pinchAt(t/d.life,0.65,1))
            local length = width+d.stretch*math.min(1.0,math.sqrt(dot(vel,vel))*0.0032)*math.exp(-12*math.max(t,0))
            for j,s in ipairs(shape) do
                local x = s[1]*length
                local y = (s[2]+s[1]*d.skew)*width
                local z = s[3]*width*d.flatten
                local v,n = mesh.vertices[k+j],mesh.normals[k+j]
                v.X,v.Y,v.Z = p.X+axis.X*x+side.X*y+vertical.X*z,
                    p.Y+axis.Y*x+side.Y*y+vertical.Y*z,p.Z+axis.Z*x+side.Z*y+vertical.Z*z
                n.X,n.Y,n.Z = axis.X*s[1]+side.X*s[2]+vertical.X*s[3],axis.Y*s[1]+side.Y*s[2]+vertical.Y*s[3],
                    axis.Z*s[1]+side.Z*s[2]+vertical.Z*s[3]
            end
        else
            for j=1,#shape do
                local v=mesh.vertices[k+j]
                v.X,v.Y,v.Z=0,0,0
            end
        end
    end
    if mesh.streamOffset then visible = updateStream(mesh,stream,age) or visible end
    return visible
end

local function blot(mesh, random, x, y, rx, ry, segments, scatter)
    local upNormal = vector(0,0,1)
    local k = vertex(mesh,vector(x,y,0),upNormal)
    local phase = random()*2*math.pi
    for i=0,segments-1 do
        local angle = i*2*math.pi/segments
        local edge = 0.79+random()*0.24+scatter*(math.sin(3*angle+phase)+0.45*math.cos(5*angle-phase))
        vertex(mesh,vector(x+math.cos(angle)*rx*edge,y+math.sin(angle)*ry*edge,0),upNormal)
        tri(mesh,k,k+1+(i+1)%segments,k+1+i)
    end
end

function Geometry.stain(seed, pool)
    local random = Geometry.random(seed)
    local mesh = makeMesh()
    if pool then
        blot(mesh, random, 0, 0, 27, 18, 24, 0.13)
        blot(mesh, random, 12,-9,14,9,14,0.17)
        blot(mesh, random,-15,9,11,7,12,0.18)
    else
        blot(mesh, random, 0, 0, 12, 7, 20, 0.28)
    end
    for i=1,(pool and 5 or 8) do
        local a,d = random()*2*math.pi, 7+random()*(pool and 23 or 14)
        local r = 0.55+random()*(pool and 2.6 or 2.0)
        blot(mesh,random,math.cos(a)*d,math.sin(a)*d*0.67,r*(1+random()),r,8,0.13)
    end
    return mesh
end

return Geometry
