local Surface = {}

local abs,cos,exp,max,min,sin=math.abs,math.cos,math.exp,math.max,math.min,math.sin
local tau=2*math.pi
local function saturate(x) return min(1,max(0,x)) end
local function smooth(a,b,x)
    local t=saturate((x-a)/(b-a))
    return t*t*(3-2*t)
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
    local lobes,filaments,drops={},{},{}
    for i,sheet in ipairs(lobeDefinitions) do
        local holes={}
        sheet.holes=holes
        sheet.phase=rand()*tau
        sheet.twist=0.48+rand()*0.33
        sheet.breakup=0.246+rand()*0.026-i*0.009
        for j=1,29 do
            holes[j]={u=0.16+rand()*0.88,v=-0.92+rand()*1.84,
                rx=0.034+rand()^1.24*0.131,ry=0.048+rand()^1.43*0.31,
                born=0.024+rand()*0.119,phase=rand()*tau}
        end
        lobes[i]=sheet
    end

    local function frame(sheet,age)
        local t=max(0,age-sheet.delay)
        local loose=max(0,t-0.032)
        return {
            age=t,head=(1-exp(-3.3*t))*1735/3.3*sheet.reach,
            rear=(1-exp(-3.3*loose))*940/3.3*sheet.reach,
            fan=(1-exp(-12.5*t))*sheet.width,
            fall=490*t*t, lift=13*(1-exp(-8*t)),
            late=smooth(0.145,sheet.breakup,t)
        }
    end

    -- Material coordinates follow the liquid. Each lobe twists around the strike axis,
    -- and high and low frequency waves stretch with the expanding sheet.
    local function point(s,f,u,w)
        local phase=s.phase
        local span=f.fan*(0.13+0.87*max(0,u)^0.62)
        local twist=s.roll+s.twist*u+0.30*sin(4.8*u-9*f.age+phase)
        local fan=w*span*(0.92+0.12*sin(18*u+5*w+phase))
        local fold=span*(0.142*sin(8*u+4*w+phase)+0.074*sin(24*u-10*w+phase)+0.031*sin(69*u+13*w))
        local x=f.rear+(f.head-f.rear)*u+span*(0.076*sin(16*u+5*w)+0.18*w*w*sin(5*w+phase))
        local y=fan*cos(twist)-fold*sin(twist)+s.shift*f.fan*u+7*sin(6*u+phase)*u
        local z=fan*sin(twist)+fold*cos(twist)+f.lift*u-f.fall*(0.29+0.71*u)
        return v(x,y,z)
    end

    local function prepareHoles(sheet,f)
        local holes={}
        for _,h in ipairs(sheet.holes) do
            local growth=smooth(h.born,h.born+0.075,f.age)
            if growth>0 then
                local size=growth*(1+0.56*f.late)
                holes[#holes+1]={u=h.u,w=h.v,x=h.rx*size,y=h.ry*size,phase=h.phase}
            end
        end
        return holes
    end

    local function field(s,f,holes,u,w)
        local phase=s.phase
        local front=0.98+0.083*sin(8.8*w+phase)+0.056*cos(20*w-2*phase)+0.017*sin(39*w+phase)
        local width=0.92+0.115*sin(12*u+phase)+0.077*cos(31*u+phase)
        local value=min((width-abs(w))*0.48,front-u,u+0.002)
        for _,h in ipairs(holes) do
            local du,dw=(u-h.u)/h.x,(w-h.w)/h.y
            if abs(du)<1.42 and abs(dw)<1.42 then
                local warp=1+0.17*sin(5.1*du+3.2*dw+h.phase)+0.09*cos(6*dw-h.phase)
                value=min(value,(du*du+dw*dw-warp)*0.086)
            end
        end
        -- The thinnest material survives as irregular bridges before the sheet tears.
        local neck=sin(24*u+4*w+phase)+0.61*cos(15*w-37*u)+0.33*sin(48*u-22*w)
        return min(value,(1.50-2.72*f.late+neck)*0.071)
    end

    local function sheetSurface(data,rim,s,age,stats)
        local f=frame(s,age)
        if f.age<0.006 or f.age>=s.breakup then return end
        local uSteps,wSteps=68,44
        local du,dw=1.15/uSteps,2.30/wSteps
        local holes=prepareHoles(s,f)
        stats.openings=stats.openings+#holes
        local nodes={}
        for i=0,uSteps do
            local u=i*du
            for j=0,wSteps do
                local w=-1.15+j*dw
                nodes[#nodes+1]={u=u,w=w,dist=field(s,f,holes,u,w)}
            end
        end
        local function place(n)
            if n.top then return end
            local u,w=n.u,n.w
            local p=point(s,f,u,w)
            local a=sub(point(s,f,u+0.001,w),p)
            local b=sub(point(s,f,u,w+0.001),p)
            local normal=unit(cross(a,b),v(0,0,1))
            local interior=saturate(n.dist*19)
            local thickness=((0.09+0.45*(1-min(1,u)))*interior+0.18)*(1-0.76*f.late)
            local d=scale(normal,thickness)
            n.a,n.b=add(p,d),sub(p,d)
            n.top=vertex(data,n.a,normal)
            n.bottom=vertex(data,n.b,scale(normal,-1))
        end

        local function intersection(a,b)
            local t=a.dist/(a.dist-b.dist)
            return {u=a.u+(b.u-a.u)*t,w=a.w+(b.w-a.w)*t,dist=0}
        end

        local function clipped(a,b,c)
            if a.dist<0 and b.dist<0 and c.dist<0 then return end
            if a.dist>=0 and b.dist>=0 and c.dist>=0 then
                place(a);place(b);place(c)
                triangle(data,a.top,c.top,b.top)
                triangle(data,a.bottom,b.bottom,c.bottom)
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
            for _,node in ipairs(out) do place(node) end
            for j=2,#out-1 do
                local p,q,r=out[1],out[j],out[j+1]
                triangle(data,p.top,r.top,q.top)
                triangle(data,p.bottom,q.bottom,r.bottom)
            end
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
                if (i+j)%2==0 then clipped(a,b,c);clipped(a,c,d)
                else clipped(a,b,d);clipped(b,c,d) end
            end
        end
    end

    for i=1,27 do
        local sheet=lobes[(i-1)%#lobes+1]
        local sign=rand()<0.49 and -1 or 1
        local root,tip=rand(),rand()
        local long=i<=9
        filaments[i]={sheet=sheet,from=long and 0.13+root*0.25 or 0.20+root*0.58,
            to=long and 1.08+tip*0.32 or 0.84+tip*0.37,
            side=sign*(0.36+rand()*0.72),flare=sign*(0.14+rand()*0.69),
            roll=rand()*tau, width=0.10+rand()^1.7*0.58,
            start=0.015+rand()*0.089,split=0.105+rand()*0.10,endAt=0.18+rand()*0.16}
    end

    local function wirePoint(wire,f,s)
        local begin=wire.from
        local finish=max(begin+0.16,wire.to)
        local w=wire.side+wire.flare*s^1.65+0.15*sin(wire.roll+s*11)*s
        local p=point(wire.sheet,f,begin+(finish-begin)*s,w)
        p.Z=p.Z+sin(wire.roll+9*s)*s*(3+f.fan*0.21)
        return p
    end

    local function tube(data,getPoint,from,to,radius,phase)
        local rings,sides=17,7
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
                local from=0.18*pinch
                local to=max(from+0.002,grow-0.17*pinch)
                local function sample(u) return wirePoint(wire,f,u) end
                if pinch>0.03 and pinch<0.86 and to-from>0.25 then
                    local cut=from+(to-from)*(0.59+0.08*cos(wire.roll))
                    local gap=0.09*pinch
                    tube(data,sample,from,cut-gap,wire.width*fade,wire.roll)
                    tube(data,sample,cut+gap,to,wire.width*0.63*fade,wire.roll)
                else
                    tube(data,sample,from,to,wire.width*fade*(1-0.63*pinch),wire.roll)
                end
                stats.filaments=stats.filaments+1
            end
        end
    end

    -- Satellites start on the sheet or at a thread tip, then follow their own
    -- ballistic trajectory. The small-scale size distribution keeps the sheet legible.
    for i=1,238 do
        local sheet=lobes[(i-1)%#lobes+1]
        local wire=filaments[(i-1)%#filaments+1]
        local birth=0.014+rand()^0.8*0.228
        local u,w=0.30+rand()*0.83,(rand()*2-1)*(0.71+0.52*rand())
        local location,lead
        if i%3==0 then
            location=wirePoint(wire,frame(wire.sheet,birth),0.84)
            lead=wirePoint(wire,frame(wire.sheet,birth+0.003),0.84)
        else
            location=point(sheet,frame(sheet,birth),u,w)
            lead=point(sheet,frame(sheet,birth+0.003),u,w)
        end
        local velocity=add(scale(sub(lead,location),1/0.003),v(130+rand()*280,(rand()-0.5)*225,(rand()-0.5)*178))
        drops[i]={birth=birth,p=location,velocity=velocity,decay=1.7+2.7*rand(),
            size=0.13+0.94*rand()^3.4,squash=0.58+0.42*rand(),life=0.16+rand()*0.28,roll=rand()*tau}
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
        local skin,rim,particles=mesh(),mesh(),mesh()
        local stats={openings=0,rimSegments=0,filaments=0,drops=0}
        for _,s in ipairs(lobes) do sheetSurface(skin,rim,s,age,stats) end
        strands(rim,age,stats)
        satellites(particles,age,stats)
        return {skin,rim,particles},stats
    end
end

return Surface
