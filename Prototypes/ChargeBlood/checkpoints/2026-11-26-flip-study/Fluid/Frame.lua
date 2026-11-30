local Frame={}
local FPS=200

local function point(x,y,z) return {X=x,Y=y,Z=z} end
local function mesh() return {vertices={},normals={},triangles={}} end
local div=math.sqrt(3)
local directions={
    point(1,0,0),point(-1,0,0),point(0,1,0),point(0,-1,0),point(0,0,1),point(0,0,-1),
    point(1/div,1/div,1/div),point(-1/div,1/div,1/div),point(-1/div,-1/div,1/div),point(1/div,-1/div,1/div),
    point(1/div,1/div,-1/div),point(-1/div,1/div,-1/div),point(-1/div,-1/div,-1/div),point(1/div,-1/div,-1/div)
}
local faces={
    0,6,2, 2,6,4, 4,6,0, 2,7,1, 1,7,4, 4,7,2,
    1,8,3, 3,8,4, 4,8,1, 3,9,0, 0,9,4, 4,9,3,
    0,10,5, 5,10,2, 2,10,0, 2,11,5, 5,11,1, 1,11,2,
    1,12,5, 5,12,3, 3,12,1, 3,13,5, 5,13,0, 0,13,3
}

function Frame.new(directory,worldScale)
    local function read(age)
        local id=math.floor(age*FPS+0.5)+1
        local path=("%s%04d.flm"):format(directory,id)
        local file=assert(io.open(path,"rb"))
        local bytes=file:read("*a")
        file:close()
        local magic,vertices,triangles,drops,at=string.unpack("<c4I4I4I4",bytes)
        assert(magic=="FLM1" and #bytes==16+vertices*24+triangles*12+drops*16,"Invalid simulation frame: "..path)
        local surface,spray=mesh(),mesh()
        for i=1,vertices do
            local x,y,z,a,b,c
            x,y,z,a,b,c,at=string.unpack("<ffffff",bytes,at)
            surface.vertices[i]=point(x*worldScale,y*worldScale,z*worldScale)
            surface.normals[i]=point(a,b,c)
        end
        for i=1,triangles do
            local a,b,c
            a,b,c,at=string.unpack("<I4I4I4",bytes,at)
            assert(a<vertices and b<vertices and c<vertices,"Out-of-range fluid mesh index")
            local k=i*3
            surface.triangles[k-2],surface.triangles[k-1],surface.triangles[k]=a,b,c
        end
        for _=1,drops do
            local x,y,z,r
            x,y,z,r,at=string.unpack("<ffff",bytes,at)
            local k=#spray.vertices
            for i,n in ipairs(directions) do
                spray.vertices[k+i]=point((x+n.X*r)*worldScale,(y+n.Y*r)*worldScale,(z+n.Z*r)*worldScale)
                spray.normals[k+i]=n
            end
            local t=#spray.triangles
            for i,index in ipairs(faces) do spray.triangles[t+i]=k+index end
        end
        return {surface,spray},{sample=(id-1)/FPS,drops=drops,vertices=vertices,triangles=triangles}
    end
    return read
end

return Frame
