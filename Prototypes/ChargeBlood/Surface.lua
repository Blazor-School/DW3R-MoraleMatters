local Surface = {}

local abs,cos,exp,floor,max,min,sin=math.abs,math.cos,math.exp,math.floor,math.max,math.min,math.sin
local tau=2*math.pi
local function saturate(x) return min(1,max(0,x)) end
local function smooth(a,b,x)
    local t=saturate((x-a)/(b-a))
    return t*t*(3-2*t)
end

local function hash(x,y,seed)
    local h=(x*374761393 ~ y*668265263 ~ seed*362437) & 0xFFFFFFFF
    h=((h ~ (h >> 13))*1274126177) & 0xFFFFFFFF
    return ((h ~ (h >> 16)) & 0xFFFF)/65535
end

local function noise(x,y,seed)
    local ix,iy=floor(x),floor(y)
    local u,v=x-ix,y-iy
    u=u*u*u*(u*(u*6-15)+10)
    v=v*v*v*(v*(v*6-15)+10)
    local a,b=hash(ix,iy,seed),hash(ix,iy+1,seed)
    a=a+(hash(ix+1,iy,seed)-a)*u
    b=b+(hash(ix+1,iy+1,seed)-b)*u
    return a+(b-a)*v
end

local function fieldNoise(u,w,seed)
    return 0.68*noise(6.7*u+1.27*w,2.66*w-3.1*u,seed)
        +0.24*noise(15*u-1.6*w,6.7*w+4.9*u,seed+721)
        +0.08*noise(33*u+6.1*w,12*w-8*u,seed+241)
end

local function mesh()
    return {vertices={}, normals={}, triangles={}}
end

local function triangle(data,a,b,c)
    local t=data.triangles
    t[#t+1],t[#t+2],t[#t+3]=a,b,c
end

local function vertex(data,p,n)
    local index=#data.vertices
    data.vertices[index+1],data.normals[index+1]=p,n
    return index
end

function Surface.new(g,seed)
    local v,add,sub,scale,cross,unit=g.vector,g.add,g.sub,g.scale,g.cross,g.unit
    local rand=g.random(seed)
    local lobeDefinitions={
        {roll=1.17,width=44,reach=1,shift=0.04,delay=0},
        {roll=0.24,width=34,reach=0.91,shift=-0.36,delay=0.012},
        {roll=-0.80,width=28,reach=0.81,shift=0.37,delay=0.021}
    }
    local lobes,filaments,drops,fragments={},{},{},{}
    for i,sheet in ipairs(lobeDefinitions) do
        local holes={}
        sheet.holes=holes
        sheet.id=seed+i*89
        sheet.phase=rand()*tau
        sheet.twist=0.40+rand()*0.31
        sheet.breakup=0.174+rand()*0.025-i*0.009
        for j=1,34 do
            local outer=j%3==0
            local front=j<=16
            local sign=rand()<0.5 and -1 or 1
            holes[j]={u=front and 0.53+rand()*0.51 or 0.19+rand()*0.60,
                v=outer and sign*(0.57+rand()*0.39) or -0.72+rand()*1.44,
                rx=0.034+rand()^1.54*0.153,ry=0.053+rand()^1.55*0.34,
                born=(front and 0.016 or 0.040)+rand()*0.046,
                shear=(rand()-0.5)*0.75,id=sheet.id+j*13}
        end
        lobes[i]=sheet
    end

    local function frame(sheet,age)
        local t=max(0,age-sheet.delay)
        local loose=max(0,t-0.026)
        return {
            age=t,head=(1-exp(-4.1*t))*2050/4.1*sheet.reach,
            rear=(1-exp(-3.8*loose))*1230/3.8*sheet.reach,
            fan=(1-exp(-12.5*t))*sheet.width,
            fall=490*t*t, lift=13*(1-exp(-8*t)),
            late=smooth(0.077,sheet.breakup,t)
        }
    end

    -- Smooth aperiodic deformation replaces the old crossed periodic carriers.
    -- The same moving coordinate field drives the shape, normals and splitting.
    local function point(s,f,u,w)
        local n=fieldNoise(u,w,s.id)
        local spread=(0.11+0.89*max(0,u)^0.70)
        local span=f.fan*spread
        local bend=noise(2.8*u+0.5*f.age,1.45*w,s.id+62)-0.5
        local twist=s.roll+s.twist*u+0.37*bend
        local fan=w*span*(0.95+0.16*bend)
        local fold=span*(0.23*bend+0.23*(n-0.5))
        local x=f.rear+(f.head-f.rear)*u+span*(0.08*(n-0.5)+0.11*w*w*bend)
        local y=fan*cos(twist)-fold*sin(twist)+s.shift*f.fan*u+9*bend*u
        local z=fan*sin(twist)+fold*cos(twist)+f.lift*u-f.fall*(0.28+0.72*u)
        return v(x,y,z)
    end

    local function opening(s,h,f)
        local growth=smooth(h.born,h.born+0.064,f.age)
        local size=growth*(1+0.78*f.late)
        return {u=h.u,w=h.v,x=h.rx*size,y=h.ry*size,id=h.id,shear=h.shear}
    end

    local function prepareHoles(sheet,f)
        local holes={}
        for _,h in ipairs(sheet.holes) do
            if f.age>h.born then holes[#holes+1]=opening(sheet,h,f) end
        end
        return holes
    end

    local function field(s,f,holes,u,w)
        local width=0.91+0.36*(fieldNoise(u+2.1,w*0.32,s.id)-0.48)
        local front=0.98+0.36*(fieldNoise(0.21*w,w*1.33,s.id+481)-0.47)
        local value=min((width-abs(w))*0.45,front-u,u+0.002)
        for _,h in ipairs(holes) do
            local dw=(w-h.w)/h.y
            local du=(u-h.u)/h.x-h.shear*dw
            if abs(du)<1.52 and abs(dw)<1.52 then
                local edge=0.79+0.63*fieldNoise(du*0.41,dw*0.83,h.id)
                value=min(value,(du*du+dw*dw-edge)*0.056)
            end
        end
        local neck=fieldNoise(u*1.8,w*1.18,s.id+932)
        local strain=0.15+f.late*1.64+(0.08+0.24*f.late)*u
        return min(value,(neck-strain+0.50)*0.15)
    end

    local function sheetSurface(data,film,rim,s,age,stats)
        local f=frame(s,age)
        if f.age<0.006 or f.late==1 then return end
        local uSteps,wSteps=86,52
        local du,dw=1.15/uSteps,2.30/wSteps
        local holes=prepareHoles(s,f)
        stats.openings=stats.openings+#holes
        local nodes={}
        for i=0,uSteps do
            local u=i*du
            for j=0,wSteps do
                local w=-1.15+j*dw
                local uOffset=(i>0 and i<uSteps) and (hash(i,j,s.id)-0.5)*du*0.48 or 0
                local wOffset=(j>0 and j<wSteps) and (hash(j,i,s.id+7)-0.5)*dw*0.48 or 0
                local x,y=u+uOffset,w+wOffset
                nodes[#nodes+1]={u=x,w=y,dist=field(s,f,holes,x,y)}
            end
        end
        local function place(n,destination)
            if not n.a then
                local u,w=n.u,n.w
                local p=point(s,f,u,w)
                local e=0.008
                local a=sub(point(s,f,u+e,w),point(s,f,u-e,w))
                local b=sub(point(s,f,u,w+e),point(s,f,u,w-e))
                local normal=unit(cross(a,b),v(0,0,1))
                local pool=fieldNoise(u*1.11,w*0.76,s.id+125)
                local root=(1-smooth(0.09,0.76,u))*0.137
                local edge=1-smooth(0,0.018,n.dist)
                local half=(0.021+root*pool+0.076*pool^2*edge)*(1-0.60*f.late)
                local d=scale(normal,half)
                n.a,n.b,n.normal=add(p,d),sub(p,d),normal
                stats.maxThickness=max(stats.maxThickness,half*2)
            end
            n.indices=n.indices or {}
            local index=n.indices[destination]
            if not index then
                index={vertex(destination,n.a,n.normal),vertex(destination,n.b,scale(n.normal,-1))}
                n.indices[destination]=index
            end
            return index
        end

        local function face(a,b,c)
            local u,w=(a.u+b.u+c.u)/3,(a.w+b.w+c.w)/3
            local depth=(1-u)*0.55+fieldNoise(u,w,s.id+125)*0.42
            local target=depth>0.56 and data or film
            local i,j,k=place(a,target),place(b,target),place(c,target)
            triangle(target,i[1],k[1],j[1])
            triangle(target,i[2],j[2],k[2])
            local area=sub(a.a,b.a)
            local normal=cross(area,sub(c.a,b.a))
            stats.sheetArea=stats.sheetArea+math.sqrt(g.dot(normal,normal))*0.5
        end

        local function intersection(a,b)
            local t=a.dist/(a.dist-b.dist)
            return {u=a.u+(b.u-a.u)*t,w=a.w+(b.w-a.w)*t,dist=0}
        end

        local function clipped(a,b,c)
            if a.dist<0 and b.dist<0 and c.dist<0 then return end
            if a.dist>=0 and b.dist>=0 and c.dist>=0 then
                face(a,b,c)
                return
            end
            local out,edges={},{}
            local previous=c
            for _,nextNode in ipairs({a,b,c}) do
                if (previous.dist>=0)~=(nextNode.dist>=0) then
                    local edge=intersection(previous,nextNode)
                    out[#out+1],edges[#edges+1]=edge,edge
                end
                if nextNode.dist>=0 then out[#out+1]=nextNode end
                previous=nextNode
            end
            for j=2,#out-1 do face(out[1],out[j],out[j+1]) end
            if #edges==2 then
                local p,q=edges[1],edges[2]
                local normal=unit(cross(sub(q.a,p.a),sub(p.b,p.a)),v(0,0,1))
                local k=vertex(rim,p.a,normal)
                vertex(rim,q.a,normal)
                vertex(rim,q.b,normal)
                vertex(rim,p.b,normal)
                triangle(rim,k,k+1,k+2)
                triangle(rim,k,k+2,k+3)
                triangle(rim,k,k+2,k+1)
                triangle(rim,k,k+3,k+2)
                stats.rimSegments=stats.rimSegments+1
            end
        end

        for i=0,uSteps-1 do
            for j=0,wSteps-1 do
                local k=i*(wSteps+1)+j+1
                local a,b,c,d=nodes[k],nodes[k+wSteps+1],nodes[k+wSteps+2],nodes[k+1]
                if hash(i,j,s.id+33)<0.5 then clipped(a,b,c);clipped(a,c,d)
                else clipped(a,b,d);clipped(b,c,d) end
            end
        end
    end

    for i=1,43 do
        local sheet=lobes[(i-1)%#lobes+1]
        local sign=rand()<0.49 and -1 or 1
        local root,tip=rand(),rand()
        local long=i<=15
        filaments[i]={sheet=sheet,from=long and 0.13+root*0.25 or 0.20+root*0.58,
            to=long and 1.08+tip*0.32 or 0.84+tip*0.37,
            side=sign*(0.36+rand()*0.72),flare=sign*(0.14+rand()*0.69),
            roll=rand()*tau, width=0.049+rand()^2.24*0.44,
            start=0.009+rand()*0.068,split=0.065+rand()*0.083,endAt=0.153+rand()*0.165}
    end

    local function wirePoint(wire,f,s)
        local begin=wire.from
        local finish=max(begin+0.16,wire.to)
        local w=wire.side+wire.flare*s^1.65+0.31*(noise(s*4.4,wire.roll,wire.sheet.id)-0.5)*s
        local p=point(wire.sheet,f,begin+(finish-begin)*s,w)
        p.Z=p.Z+sin(wire.roll+9*s)*s*(3+f.fan*0.21)
        return p
    end

    local function tube(data,getPoint,from,to,radius,phase)
        local rings,sides=22,8
        local start=#data.vertices
        local step=(to-from)/(rings-1)
        for i=0,rings-1 do
            local u=from+i*step
            local p=getPoint(u)
            local axis=unit(sub(getPoint(u+0.001),p),v(1,0,0))
            local lateral=unit(cross(v(0,0,1),axis),v(0,1,0))
            local normal=cross(axis,lateral)
            local t=i/(rings-1)
            local taper=(0.18+0.82*sin(math.pi*t)^0.68)*(0.73+0.17*cos(11*u+phase)+0.10*sin(33*u))
            for j=0,sides-1 do
                local angle=tau*j/sides
                local n=add(scale(lateral,cos(angle)),scale(normal,sin(angle)))
                vertex(data,add(p,scale(n,radius*taper)),n)
                if i>0 then
                    local a=start+(i-1)*sides+j
                    local b=start+(i-1)*sides+(j+1)%sides
                    triangle(data,a,a+sides,b)
                    triangle(data,b,a+sides,b+sides)
                end
            end
        end
    end

    local function strands(data,age,stats)
        for _,wire in ipairs(filaments) do
            if age>=wire.start and age<wire.endAt then
                local f=frame(wire.sheet,age)
                local grow=smooth(wire.start,wire.start+0.043,age)
                local pinch=smooth(wire.split,wire.split+0.059,age)
                local fade=1-smooth(wire.endAt-0.08,wire.endAt,age)
                local from=0.26*pinch
                local to=max(from+0.002,grow-0.12*pinch)
                local function sample(u) return wirePoint(wire,f,u) end
                local cut=from+(to-from)*(0.57+0.09*cos(wire.roll))
                local gap=min((to-from)*0.21,0.13*pinch)
                tube(data,sample,from,cut-gap,wire.width*fade*(1-0.82*pinch),wire.roll)
                tube(data,sample,cut+gap,to,wire.width*fade*(1-0.42*pinch),wire.roll)
                if pinch<0.25 and to-from>0.20 then
                    local function branch(u)
                        local p=sample(u)
                        local t=smooth(cut,to,u)
                        p.Z=p.Z+(cos(wire.roll)*7+5*sin(u*10+wire.roll))*t
                        p.Y=p.Y+sin(wire.roll)*9*t
                        return p
                    end
                    tube(data,branch,cut,to,wire.width*fade*0.50*(1-4*pinch),wire.roll)
                end
                stats.filaments=stats.filaments+1
            end
        end
    end

    local function takeoff(sheet,h,birth,angle,jitter)
        local f=frame(sheet,birth)
        local o=opening(sheet,h,f)
        local w=o.w+sin(angle)*o.y
        local u=o.u+(cos(angle)+o.shear*sin(angle))*o.x
        local place=point(sheet,f,u,w)
        local lead=point(sheet,frame(sheet,birth+0.002),u,w)
        return place,add(scale(sub(lead,place),500),jitter)
    end

    for i=1,41 do
        local sheet=lobes[(i-1)%#lobes+1]
        local h=sheet.holes[1+(i*7)%#sheet.holes]
        local birth=h.born+sheet.delay+0.039+rand()*0.043
        local origin,velocity=takeoff(sheet,h,birth,rand()*tau,v(70+rand()*190,(rand()-0.5)*120,(rand()-0.5)*95))
        fragments[i]={birth=birth,origin=origin,velocity=velocity,length=2.8+rand()^1.4*11,
            width=0.22+rand()^1.7*1.4,phase=rand()*tau,life=0.068+rand()*0.101,id=seed+i*95}
    end

    local function looseFragments(data,age,stats)
        for _,piece in ipairs(fragments) do
            local t=age-piece.birth
            if t>=0 and t<piece.life then
                local fade=1-smooth(piece.life*0.48,piece.life,t)
                local reveal=smooth(0,0.013,t)
                local center=add(add(piece.origin,scale(piece.velocity,(1-exp(-3.2*t))/3.2)),v(0,0,-490*t*t))
                local function shape(u)
                    local w=(noise(u*4.8+piece.phase,5*t,piece.id)-0.5)*piece.width*5
                    return add(center,v((u-0.5)*piece.length*(1+t*3)*fade,w,w*cos(piece.phase+10*t)))
                end
                tube(data,shape,0,1,piece.width*0.37*fade*reveal,piece.phase)
                stats.fragments=stats.fragments+1
            end
        end
    end

    -- Droplets detach from expanding hole boundaries and the leading filaments.
    for i=1,684 do
        local sheet=lobes[(i-1)%#lobes+1]
        local h=sheet.holes[1+(i*11)%#sheet.holes]
        local wire=filaments[(i-1)%#filaments+1]
        local birth=sheet.delay+h.born+0.012+rand()^1.15*0.099
        local location,velocity
        local jitter=v(80+rand()*375,(rand()-0.5)*285,(rand()-0.5)*224)
        if i%4==0 then
            birth=wire.start+0.018+rand()*0.088
            local tip=0.72+rand()*0.28
            location=wirePoint(wire,frame(wire.sheet,birth),tip)
            local lead=wirePoint(wire,frame(wire.sheet,birth+0.002),tip)
            velocity=add(scale(sub(lead,location),500),jitter)
        else
            location,velocity=takeoff(sheet,h,birth,rand()*tau,jitter)
        end
        drops[i]={birth=birth,p=location,velocity=velocity,decay=2.0+3.9*rand(),
            size=0.085+0.70*rand()^2.95,squash=0.49+0.50*rand(),life=0.125+rand()*0.285,roll=rand()*tau}
    end

    local function satellites(data,age,stats)
        for _,drop in ipairs(drops) do
            local t=age-drop.birth
            if t>=0 and t<drop.life then
                local decay=exp(-drop.decay*t)
                local center=add(add(drop.p,scale(drop.velocity,(1-decay)/drop.decay)),v(0,0,-490*t*t))
                local axis=unit(add(scale(drop.velocity,decay),v(0,0,-980*t)),v(1,0,0))
                local lateral=unit(cross(v(0,0,1),axis),v(0,1,0))
                local normal=cross(axis,lateral)
                local radius=drop.size*(1-0.78*smooth(drop.life*0.63,drop.life,t))
                local length=radius*(1+2.2*exp(-14*t))
                local start=#data.vertices
                local rings,sides=5,8
                for i=0,rings-1 do
                    local phi=math.pi*i/(rings-1)
                    for j=0,sides-1 do
                        local theta=tau*j/sides+drop.roll+7*t
                        local a,b,c=cos(phi),sin(phi)*cos(theta),sin(phi)*sin(theta)
                        local skew=1+0.19*sin(theta*3+drop.roll)
                        local n=unit(add(add(scale(axis,a),scale(lateral,b)),scale(normal,c)),normal)
                        local p=add(add(add(center,scale(axis,a*length)),scale(lateral,b*radius*skew)),scale(normal,c*radius*drop.squash))
                        vertex(data,p,n)
                        if i>0 then
                            local k=start+(i-1)*sides+j
                            local m=start+(i-1)*sides+(j+1)%sides
                            triangle(data,k,m,k+sides)
                            triangle(data,m,m+sides,k+sides)
                        end
                    end
                end
                stats.drops=stats.drops+1
            end
        end
    end

    return function(age)
        local skin,rim,particles,film=mesh(),mesh(),mesh(),mesh()
        local stats={openings=0,rimSegments=0,filaments=0,drops=0,fragments=0,sheetArea=0,maxThickness=0}
        for _,s in ipairs(lobes) do sheetSurface(skin,film,rim,s,age,stats) end
        strands(rim,age,stats)
        looseFragments(film,age,stats)
        satellites(particles,age,stats)
        return {skin,rim,particles,film},stats
    end
end

return Surface
