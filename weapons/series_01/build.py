import bpy as B, bmesh, math, sys, json
from pathlib import Path
from mathutils import Vector, Matrix
from math import cos,sin,pi
import numpy as np

C=B.context
base=Path(__file__).resolve().parent
names=['VX-9','Sentinel45','Kestrel7','ARX-56','Vanguard12','Spectre80','Talon','Ranger','Ironwood','Breaker']
labels=['VX-9','SENTINEL 45','KESTREL 7','ARX-56','VANGUARD 12','SPECTRE 80','TALON','RANGER','IRONWOOD','BREAKER']
colors=[(.052,.31,.333),(.481,.235,.069),(.918,.313,.034),(.397,.274,.141),(.48,.132,.034),(.162,.27,.174),(.698,.106,.023),(.34,.226,.091),(.069,.194,.235),(.644,.028,.019)]
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
draft='draft' in args
B.context.preferences.filepaths.save_version=0
def setup():
    global S,root,col
    B.ops.wm.read_factory_settings(use_empty=True)
    root=None
    S=C.scene
    S.render.engine='CYCLES'
    S.render.resolution_percentage=100
    S.render.image_settings.file_format='PNG'
    S.cycles.samples=4 if draft else 12
    S.cycles.use_denoising=True
    S.cycles.max_bounces=4
    S.view_settings.view_transform='AgX'
    S.view_settings.look='AgX - Medium High Contrast'
    prefs=C.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type='OPTIX'
        prefs.get_devices_for_type('OPTIX')
        for dev in prefs.devices: dev.use=dev.type=='OPTIX'
        if any(d.use for d in prefs.devices):S.cycles.device='GPU'
    except Exception:pass
    S.render.use_persistent_data=True
def mat(name,col,metal=0,rough=.36,coat=0,emit=0):
    m=B.data.materials.new(name)
    m.use_nodes=True
    n=m.node_tree.nodes.get('Principled BSDF').inputs
    n['Base Color'].default_value=(*col,1)
    n['Metallic'].default_value=metal
    n['Roughness'].default_value=rough
    n['Coat Weight'].default_value=coat
    n['Coat Roughness'].default_value=.095
    if emit:
        n['Emission Color'].default_value=(*col,1)
        n['Emission Strength'].default_value=emit
    m.diffuse_color=(*col,1)
    return m

def collection(name):
    col=B.data.collections.new(name)
    S.collection.children.link(col)
    return col
def link(name,data):
    obj=B.data.objects.new(name,data)
    col.objects.link(obj)
    if root: obj.parent=root
    return obj
def pivot(name,position):
    obj=link(name,None)
    obj.location=position
    obj.empty_display_size=.095
    return obj
def finish(o,m,bev=0,smooth=False):
    o.data.materials.append(m)
    if smooth:
        for f in o.data.polygons:f.use_smooth=True
    if bev and level<2:
        b=o.modifiers.new('Radius','BEVEL')
        b.width=bev;b.segments=3 if hi else 1
        b.harden_normals=True
    return o
def geo(name,v,f,m,bev=0,smooth=False):
    data=B.data.meshes.new(name)
    data.from_pydata(v,[],f);data.update()
    return finish(link(name,data),m,bev,smooth)
def grid(name,rows,m,flip=False,smooth=True):
    count=len(rows[0])
    quads=[]
    for i in range(len(rows)-1):
        for j in range(count-1):
            a=i*count+j
            face=(a,a+1,a+1+count,a+count)
            quads.append(face[::-1] if flip else face)
    return geo(name,[p for row in rows for p in row],quads,m,0,smooth)
def box(name,pos,size,m,bev=0,rot=(0,0,0)):
    x,y,z=[d*.5 for d in size]
    obj=geo(name,[(i*x,j*y,k*z) for k in (-1,1) for j in (-1,1) for i in (-1,1)],
        [(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(0,4,6,2),(3,2,6,7)],m,bev)
    obj.location=pos;obj.rotation_euler=rot
    return obj
def cylinder(name,pos,r,depth,m,axis='X',seg=0,bev=0):
    bm=bmesh.new()
    bmesh.ops.create_cone(bm,cap_ends=True,segments=seg or [48,24,12][level],radius1=r,radius2=r,depth=depth)
    mesh=B.data.meshes.new(name);bm.to_mesh(mesh);bm.free()
    o=link(name,mesh);o.location=pos
    o.rotation_euler={'X':(0,pi/2,0),'Y':(pi/2,0,0),'Z':(0,0,0)}[axis]
    for f in mesh.polygons:f.use_smooth=len(f.vertices)==4
    return finish(o,m,bev)
def tube(name,points,r,m,res=0,closed=False):
    pts=[Vector(p) for p in points]
    n=res or [8,5,3][level]
    rows=[]
    prev=None
    for i,p in enumerate(pts):
        tangent=(pts[(i+1)%len(pts) if closed else min(i+1,len(pts)-1)]-pts[i-1 if closed or i else 0]).normalized()
        if prev is None: prev=tangent.orthogonal().normalized()
        u=tangent.cross(prev).normalized()
        prev=u.cross(tangent).normalized()
        rows.append([p+r*(prev*cos(a)+u*sin(a)) for a in lin(0,2*pi,n)])
    if closed:rows.append(rows[0])
    else:
        for row,reverse in [(rows[0],True),(rows[-1],False)]:
            geo(name+' end',row[:-1],[tuple(reversed(range(n))) if reverse else tuple(range(n))],m)
    return grid(name,rows,m)
def lin(a,b,n):
    return [a+(b-a)*i/n for i in range(n+1)]

def texture(m,baseColor,kind):
    N=512
    rng=np.random.default_rng(700+idx)
    y,x=np.mgrid[0:N,0:N]/N
    fine=rng.standard_normal((N,N))
    wave=np.sin(2*pi*(x*2+y))+np.cos(2*pi*(3*y-x))
    if kind=='wood':
        rings=(y*55+1.21*wave+.38*np.sin(x*pi*10+2*wave))*2*pi
        pat=.76+.17*np.sin(rings)+.062*np.sin(rings*3)+.063*fine+.086*wave
    elif kind=='grip':
        pat=.7+.25*np.maximum(np.cos(2*pi*44*(x+y)),np.cos(2*pi*44*(x-y)))+.05*fine
    else:
        pat=.87+.054*fine+.035*wave+.029*rng.standard_normal((N,1))
        for k in range(175):
            u,v=rng.integers(0,N,2)
            t=np.arange(rng.integers(4,54))
            pat[(v+(t*rng.normal(0,.21)).astype(int))%N,(u+t)%N]+=rng.uniform(.25,1.58)
    def embed(label,arr,normal=False):
        im=B.data.images.new(m.name+label,width=N,height=N,alpha=False)
        im.colorspace_settings.name='Non-Color' if normal else 'sRGB'
        rgba=np.ones((N,N,4),np.float32)
        rgba[:,:,:3]=np.clip(arr,0,1)
        im.pixels.foreach_set(rgba.ravel());im.update();im.pack()
        tex=m.node_tree.nodes.new('ShaderNodeTexImage')
        tex.location=(-680,-340 if normal else 340);tex.image=im
        return tex.outputs['Color']
    shade=np.array(baseColor)[None,None,:]*pat[:,:,None]
    if kind=='metal':shade+=np.maximum(0,pat[:,:,None]-1.15)*.22
    nt=m.node_tree
    shader=nt.nodes.get('Principled BSDF')
    nt.links.new(embed('_base',np.power(np.maximum(shade,0),1/2.2)),shader.inputs['Base Color'])
    dy,dx=np.gradient(pat)
    norm=np.stack([-dx,-dy,np.ones_like(dx)],axis=-1)
    norm/=np.linalg.norm(norm,axis=-1,keepdims=True)
    bump=nt.nodes.new('ShaderNodeNormalMap');bump.location=(-355,-220)
    bump.inputs['Strength'].default_value=.42 if kind=='grip' else .25
    nt.links.new(embed('_normal',norm*.5+.5,True),bump.inputs['Color'])
    nt.links.new(bump.outputs['Normal'],shader.inputs['Normal'])
def materials():
    global steel,ink,ash,edge,trim,grip,wood,white,signal,glass,brass,alt,stage
    steel=mat('Ion steel',(.112,.14,.18),.834,.29)
    ink=mat('Obsidian',(.009,.014,.021),.36,.36)
    ash=mat('Slate',(.047,.058,.077),.48,.381)
    edge=mat('Satin alloy',(.475,.531,.62),.92,.252)
    trim=mat('Enamel',colors[idx],.55,.313,.25)
    grip=mat('Elastomer',(.023,.026,.032),.03,.612)
    wood=mat('Walnut',(.433,.147,.047),.026,.37,.18)
    white=mat('Bone',(.825,.802,.658),.279,.28)
    signal=mat('Marker',(.118,.851,.69),.075,.236,0,2)
    glass=mat('Optical',(.018,.179,.226),.64,.088,.789)
    brass=mat('Brass',(.64,.35,.102),.799,.266)
    alt=mat('Arctic',(.735,.756,.723),.488,.269,.42)
    stage=mat('Slate studio',(.047,.066,.091),.07,.58)
    for m,kind in [(steel,'metal'),(trim,'metal'),(grip,'grip'),(edge,'metal'),(wood,'wood')]:
        texture(m,tuple(m.diffuse_color[:3]),kind)
def group(name,p=(0,0,0),move=''):
    global root
    root=None
    root=pivot(name,p)
    root['part_id']=name
    if move:root['preview']=move
    return root
def block(pos,dim,m,b=1.4,rot=0):
    return box('Surface',pos,dim,m,b,(0,rot,0))
def rod(pos,r,length,m,axis='X',b=.5):
    return cylinder('Turned',pos,r,length,m,axis,bev=b)
def profile(path,w,m,b=1.6,y=0):
    # Extruded concept silhouette in the side plane.
    n=len(path)
    if sum(x*z2-z*x2 for (x,z),(x2,z2) in zip(path,path[1:]+path[:1]))<0:path=path[::-1]
    v=[(x,y+t*w/2,z) for t in (-1,1) for x,z in path]
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    faces.extend((j,i,i+n,j+n) for i in range(n) for j in [(i+1)%n])
    return geo('Silhouette',v,faces,m,b)
def mark(msg,x,y,z,size,m):
    if not hi:return
    data=B.data.curves.new('Type','FONT');data.body=msg;data.align_x='CENTER';data.align_y='CENTER';data.size=size;data.extrude=.09
    data.materials.append(m)
    o=link('Inscription',data);o.location=(x,y,z);o.rotation_euler=(pi/2,0,0 if y<0 else pi)
def pin(x,y,z,r=2.9):
    if level>1:return
    rod((x,0,z),r,2*y,steel,'Y',.46)
    if hi:
        for s in [-1,1]:
            cylinder('Recess',(x,s*y,z),r*.51,.34,ink,'Y',seg=6)
def inset(x,z,y,dx,dz,m,rot=0):
    for s in [-1,1]:block((x,s*y,z),(dx,1.15,dz),m,min(1,dz*.24),rot)
def band(x,z,w,h,m):
    block((x,0,z),(w,h,h),m,2)
def rail(a,b,z,w):
    block(((a+b)*.5,0,z),(b-a,w*.85,6),ink,1)
    if level<2:
        for x in lin(a+4,b-4,max(2,int((b-a)/12))):
            block((x,0,z+4),(6,w,4),steel,.64)
def muzzle(x,z,r):
    rod((x+8,0,z),r+2,18,steel)
    rod((x-1,0,z),r,2,ink)
    rod((x-2.1,0,z),r*.69,.8,ash)
    rod((x-2.55,0,z),r*.56,.42,ink)
def ring(x,z,r,m):
    tube('Ring',[(x,r*cos(t),z+r*sin(t)) for t in lin(0,2*pi,[36,18,9][level])[:-1]],1.4,m,closed=True)
def cosmetic(p,dim):
    group('Style',p,'swap')
    if idx>=8:rod(p,dim[1]*.57,dim[0],trim)
    else:block(p,dim,trim,min(dim)*.18)
    if hi:
        for t in [-1,1]:
            x,y,z=p
            rod((x+t*dim[0]*.276,0,z),min(2.4,dim[2]*.184,dim[0]*.16),dim[1]+.28,brass,'Y',.22)
def hand(x,z,h,angle,w=31):
    path=[(x-21,z),(x+22,z),(x+22+angle,z-h+9),(x+16+angle,z-h),(x-21+angle,z-h)]
    profile(path,w,grip,4)
    if idx==1:
        for s in [-1,1]:
            profile([(x-15,z-4),(x+17,z-4),(x+angle+16,z-h+12),(x+angle-14,z-h+6)],3,wood,1.3,s*17)
            rod((x+11,s*19,z-39),9,1.5,brass,'Y')
            rod((x+11,s*20,z-39),6,1,ink,'Y')
            mark('S',x+11,s*20.6,z-39,10,brass)
    elif level<2:
        for t in lin(.174,.887,11):
            inset(x+angle*t,z-h*t,w*.49,32,2.9,ash,-.14)
    pin(x+angle*.81,w*.54,z-h*.8)
def guard(x,z,w,h):
    tube('Loop',[(x-w/2,0,z),(x-w/2+4,0,z-h+5),(x-w/2+11,0,z-h),(x+w/2,0,z-h),(x+w/2,0,z)],3.15,ash)
    tube('Lever',[(x+1,0,z),(x+6,0,z-h*.42),(x,0,z-h*.692)],2.4,steel)
def pistol():
    global root
    big=idx==1
    L=221 if big else 177
    back=44
    start=back-L
    group('Chassis',(0,0,-43))
    block(((start+47)/2,0,1),(37-start,28,4),ink,.6)
    profile([(start+6,0),(42,0),(48,-8),(31,-14),(23,-22),(-19,-19),(-33,-13),(start+17,-13)],31,ash if big else ink,2.1)
    hand(0,-11,98 if big else 88,22 if big else 16,34 if big else 31)
    guard(-43,-10,51,33)
    pin(6,17,-8);pin(-14,17,-7)
    inset(14,-18,17,26,6,steel,-.09)
    if level<2:rail(start+24,-79,-15,23)
    group('Heel',(17,0,-91),'slide')
    block((21 if big else 16,0,-111 if big else -101),(51,37,12),ink,3)
    block((21 if big else 16,0,-116 if big else -106),(49,36,4),trim,1.3)
    group('Slide',(0,0,11),'slide')
    h=37 if big else 28
    outline=[(start,2),(start,21),(start+26,h),(37,h),(44,h-8),(44,2)] if big else [(start,2),(start,h-7),(start+7,h),(37,h),(44,h-8),(44,2)]
    profile(outline,34 if big else 32,edge if big else steel,3)
    if big:
        profile([(start+12,h-2),(-66,h-1),(-52,h+6),(17,h+6),(29,h-1),(start+23,h-9)],26,steel,1.5)
        inset(-102,17,17,68,8,ash)
        inset(-102,17,17.65,54,2,brass)
    else:
        inset(-73,17,16,41,5,ink)
    for s in [-1,1]:
        mark(labels[idx],-31,s*(17.32 if big else 16.34),h*.542,7.2,ink if big else white)
    if level<2:
        for x in lin(8,35,7):inset(x,h*.516,17 if big else 16,2.1,h*.671,ink,.27)
        for x in lin(start+14,start+33,4):inset(x,h*.5,17 if big else 16,2,h*.585,ink,.27)
    muzzle(start-3,h*.45 if big else h*.554,10 if big else 8)
    for s in [-1,1]:
        block((31,9*s,h+(8 if big else 3)),(13,6,9),ink,1)
        rod((38,9*s,h+(9 if big else 4)),1.35,1,signal)
    block((start+13,0,h+3),(10,5,6),ink,.7)
    rod((start+18,0,h+4),1.3,1,signal)
    cosmetic((start*.683,0,-6),(52 if big else 43,32.3,8))
def longprop():
    compact,field,pump,scope=[idx==j for j in range(2,6)]
    left=[-264,-532,-633,-792][idx-2]
    front=[-197,-409,-427,-442][idx-2]
    body=group('Body',(0,0,-37))
    main=ink if compact else trim if field else steel
    profile([(-147,-16),(-151,39),(-138,52),(47,52),(68,33),(60,-6),(24,-16),(-42,-16),(-61,-33),(-123,-34)],48,main,5)
    block((-45,0,42),(214,51,15),steel,3)
    inset(-68,13,24,122,19,ash)
    for s in [-1,1]:
        mark(labels[idx],-76,s*24.78,14,12,white)
    for x,z in [(-133,32),(-12,-4),(42,22),(-115,-21)]:pin(x,26,z,4)
    inset(14,14,25,31,9,steel,-.18)
    guard(-27,-13,59,43)
    if not pump:hand(19,-10,115,31,39)
    if compact:
        block((97,0,23),(84,37,36),ink,6)
        for z in [1,36]:rod((152,0,z),7,184,steel)
        profile([(208,54),(247,54),(262,-66),(231,-66),(225,2),(204,11)],37,grip,6)
        pin(226,20,31,5)
        block((-171,0,13),(57,54,66),steel,6)
        for x in [-187,-175,-163]:inset(x,14,27,5,31,ink,.195)
        block((-62,0,50),(211,27,8),ink,2)
        rail(-189,49,55,28)
    elif pump:
        profile([(46,34),(88,31),(139,4),(312,9),(328,-108),(272,-111),(129,-47),(74,-25),(53,-25),(19,-49),(11,-19)],44,wood,9)
        block((326,0,-52),(21,49,126),grip,6,-.119)
        inset(215,-24,22,112,11,brass,.092)
        pin(115,23,-12,4);pin(282,23,-64,4)
        rod((-298,0,-11),14,326,steel)
        rod((-466,0,-11),17,23,ink)
        block((-455,0,10),(24,32,55),steel,5)
        block((-593,0,47),(12,6,9),brass,2)
    else:
        end=364 if scope else 295
        rod((138,0,26),18,177,steel)
        for x in [76,88,100]:rod((x,0,26),21,6,ink)
        profile([(124,46),(end-18,46),(end,29),(end,-88),(end-37,-88),(end-62,-35),(117,4)],48,trim if scope else ash,6)
        block((end,0,-24),(19,54,134),grip,5)
        profile([(134,29),(154,59),(end-24,59),(end-12,29)],52,grip,4)
        inset(end-71,10,24,80,16,ink)
        pin(end-25,27,-34,5);pin(155,27,17,5)
        tube('Sling loop',[(end-41,0,-62),(end-56,0,-71),(end-73,0,-45),(end-63,0,-33)],4,steel)
        profile([(front,-13),(front,36),(front+16,49),(-148,49),(-128,22),(-151,-22),(front+22,-22)],55,main if field else trim,6)
        for x in lin(front+27,-174,9 if scope else 7):
            inset(x,23,27.5,17,12,ink,-.224)
            if hi:inset(x,22,28.1,10,3,steel,-.224)
        rail(front+4,44,52,31)
        if scope:
            for s in [-1,1]:
                tube('Folded strut',[(-397,19*s,-8),(-404,31*s,-48),(-567,31*s,-33)],8,steel)
                block((-565,s*31,-33),(27,24,21),grip,3)
    rod(((left-128)*.5,0,24),16 if pump else 12,-128-left,steel)
    muzzle(left,24,17 if pump else 15)
    if not pump:
        rod((left+29,0,24),16,33,ink)
        for x in [left+24,left+34]:rod((x,0,24),16.6,4,ash)
    if scope:
        rod((-504,0,24),17,117,ash)
        for x in lin(-558,-468,7):rod((x,0,24),18,4,ink)
    if not pump:
        group('Magazine',(-88,0,-31),'slide')
        if compact:
            block((-94,0,-105),(43,32,152),ash,4,.047)
            block((-98,0,-181),(52,38,14),ink,2)
            inset(-94,-101,16,8,102,ink,.047)
        elif scope:
            block((-92,0,-70),(82,41,85),steel,5)
            block((-92,0,-113),(88,46,13),ink,2)
            for x in [-113,-92,-71]:inset(x,-74,20.5,8,56,ink)
        else:
            profile([(-129,-24),(-60,-24),(-65,-88),(-82,-151),(-102,-184),(-161,-154),(-139,-93)],39,grip,5)
            block((-133,0,-169),(76,45,17),ink,.3,.46)
            for x in [-113,-92,-72]:
                for s in [-1,1]:tube('Rib',[(x,s*20,-49),(x-7,s*20,-93),(x-25,s*20,-147)],2,ash)
        group('Optic',(-48,0,60),'swap')
        if scope:
            for x in [-87,24]:
                block((x,0,78),(33,34,39),ink,3)
                rod((x,0,105),27,24,ink)
                pin(x,22,75,4)
            rod((-34,0,105),19,296,steel)
            for x,r,w in [(-169,34,76),(-126,27,29),(76,26,58),(117,29,29)]:
                rod((x,0,105),r,w,ink)
            for x in [-201,-194,-152,73,79,85,91,105]:rod((x,0,105),35 if x<0 else 29,3,ash)
            for x,r in [(-208,28),(132,24)]:
                rod((x,0,105),r,2,glass);ring(x,105,r,brass)
            rod((-35,0,130),18,35,ink,'Z')
            rod((-35,0,105),17,68,ash,'Y')
            if hi:
                for a in lin(0,2*pi,25)[:-1]:rod((-35+18*cos(a),18*sin(a),139),1.23,13,steel,'Z')
        else:
            block((-45,0,67),(72,42,19),ash,3)
            rod((-54,0,91),24,53,ink)
            for x in [-82,-26]:
                rod((x,0,91),18,2,glass);ring(x,91,20,brass)
            rod((-46,0,92),11,57,steel,'Y')
    else:
        group('Forepiece',(-313,0,-12),'slide')
        block((-318,0,-9),(197,53,44),wood,11)
        if level<2:
            for x in lin(-399,-235,15):inset(x,-9,26,5,32,ink,-.11)
        for x in [-416,-221]:block((x,0,-9),(9,52,39),ink,3)
    cosmetic((-161 if compact else -98 if pump else -265,0,-14 if not pump else -24),(53 if compact else 71 if pump else 106,59 if not pump else 55,12))
def tool():
    if idx in [6,7]:
        field=idx==7
        group('Blade',(0,0,0))
        blade= [(-197,5),(-144,25),(-72,23),(-31,19),(0,19),(0,-17),(-42,-18),(-67,-24),(-121,-24),(-163,-15)] if field else [(-184,1),(-113,23),(-83,18),(-19,18),(-11,12),(0,12),(0,-17),(-137,-22)]
        profile(blade,6,edge if field else steel,.69)
        lower=[(-196,5),(-154,-5),(-116,-13),(-71,-12),(-42,-7),(-34,-17),(-66,-24),(-121,-24),(-163,-15)] if field else [(-184,1),(-131,-10),(-35,-7),(-29,-18),(-137,-22)]
        for s in [-1,1]:
            profile(lower,.36,steel if field else edge,.12,s*3.09)
            mark(labels[idx],-56,s*3.4,6,7,ink if field else white)
            if not field:
                profile([(-153,5),(-113,19),(-75,12),(-119,12)],.37,ink,.15,3.12*s)
                for x in lin(-106,-88,4):block((x,s*3.2,3),(2.6,.64,9),ink,.28,.298)
        if level<2:
            for x in lin(-62,-32,8):block((x,0,21 if field else 18),(2,6.52,2.2),ink,.34)
        group('Handle',(60,0,0))
        block((1,0,1),(12,21,56 if field else 67),brass if field else ink,3.2,.055)
        path=[(6,17),(40,14),(88,18),(132,13),(143,4),(138,-16),(118,-21),(103,-14),(34,-14),(21,-18),(6,-17)]
        profile(path,18,steel,3)
        for s in [-1,1]:
            profile([(11,14),(53,12),(86,15),(128,11),(134,2),(124,-15),(93,-11),(34,-11),(11,-15)],6,wood if field else grip,2.7,s*11)
        for x in (22,111):pin(x,14.7,0,4)
        rod((129,0,0),4.7,27,ink,'Y')
        if not field:
            for t in lin(37,87,11):inset(t,1,14,2.1,21,ash,.38)
        else:
            tube('Lanyard',[(131,12,0),(154,6,-10),(173,5,-23),(182,6,-16),(171,8,-4),(138,9,1)],2.15,grip)
        cosmetic((9,0,0),(7,30,34))
    elif idx==8:
        group('Timber',(276,0,0))
        rings=[(-484,23),(-481,30),(-475,34),(-463,35),(-292,35),(-151,32),(-94,29),(-41,24),(16,19),(86,15),(151,13),(322,13),(329,17),(334,23),(342,23),(349,19)]
        n=[64,28,10][level]
        pts=[[(x,r*cos(a),r*sin(a)) for a in lin(0,2*pi,n)] for x,r in rings]
        grid('Maple',pts,wood)
        for i in (0,-1):
            geo('End',pts[i][:-1],[tuple(reversed(range(n))) if i==0 else tuple(range(n))],wood)
        for x,r,m,w in [(-445,35.6,trim,18),(-423,35.7,white,4),(-407,35.7,ink,11),(-293,35.6,trim,13),(-312,35.6,brass,3)]:
            rod((x,0,0),r,w,m)
        for s in [-1,1]:
            block((-226,s*33.7,0),(108,3,23),ink,1.3)
            mark('I R O N W O O D',-226,s*35.4,0,12.3,white)
        group('Wrap',(221,0,0),'swap')
        rod((221,0,0),15,201,grip)
        if level<2:
            tube('Spiral',[(119+201*t/(32*pi),15*cos(t),15*sin(t)) for t in lin(0,32*pi,410 if hi else 168)],1.17,ash)
        for x in [119,323]:rod((x,0,0),17,11,ink)
        cosmetic((135,0,0),(16,33,33))
    else:
        group('Hook',(0,0,0))
        path=[(-380,-66),(-383,-29),(-377,-7),(-363,9),(-339,15),(-308,7),(-276,0),(228,0),(265,-6),(307,-28)]
        tube('Enamel',[(x,0,z) for x,z in path],13.3,trim,8)
        profile([(-397,-48),(-370,-49),(-362,-78),(-351,-101),(-358,-109),(-378,-94),(-393,-71)],28,steel,3.4)
        profile([(288,-6),(325,-27),(367,-73),(361,-80),(316,-54),(285,-30)],26,steel,3)
        for x in [-243,-227,212]:rod((x,0,0),14,7,ink)
        group('Wrap',(89,0,0),'swap')
        rod((89,0,0),17.5,192,grip)
        if level<2:
            for x in lin(2,177,23):rod((x,0,0),18.1,3.5,ash)
        for x in [-7,185]:rod((x,0,0),20,9,ink)
        for s in [-1,1]:
            block((-132,s*13,0),(103,3.4,18),ink,1.3)
            mark('B R E A K E R',-132,s*14.84,0,12,white)
        cosmetic((197,0,0),(12,31,31))
def build(k):
    global level,hi,col,root
    level=k;hi=k==0;root=None
    col=collection(name+' | LOD'+str(k))
    if idx<2:pistol()
    elif idx<6:longprop()
    else:tool()
    for obj in col.objects:
        if obj.parent:obj.location-=obj.parent.location
    C.view_layer.update()
    B.ops.object.select_all(action='DESELECT')
    parts=[o for o in col.objects if o.type=='EMPTY']
    for obj in col.objects:
        if obj.type!='EMPTY':obj.select_set(True);C.view_layer.objects.active=obj
    B.ops.object.convert(target='MESH')
    B.ops.object.select_all(action='DESELECT')
    for p in parts:
        children=list(p.children)
        for child in children:child.select_set(True)
        C.view_layer.objects.active=children[0]
        if len(children)>1:B.ops.object.join()
        obj=C.object
        obj.name=p['part_id']+'_LOD'+str(k)
        B.ops.object.transform_apply(location=True,rotation=True,scale=True)
        obj.select_set(False)
        mesh=obj.data
        while mesh.uv_layers:mesh.uv_layers.remove(mesh.uv_layers[0])
        uv=mesh.uv_layers.new(name='Surface')
        for f in mesh.polygons:
            a=max(range(3),key=lambda i:abs(f.normal[i]))
            for j in f.loop_indices:
                v=mesh.vertices[mesh.loops[j].vertex_index].co
                uv.data[j].uv=(v[1 if a==0 else 0]/141,v[1 if a==2 else 2]/141)
        mesh.transform(Matrix.Scale(.001,4))
        mesh.update()
        p.location*=.001;p.empty_display_size=.014
    C.view_layer.update()
    return col
def variant(source):
    global col,root
    col=collection('Arctic | alternate')
    orig=next(p for p in source.objects if p.type=='EMPTY' and p['part_id']=='Style')
    root=None;node=group('Arctic',orig.location.copy(),'swap')
    mesh=orig.children[0].data.copy()
    o=link('Arctic trim',mesh)
    node.empty_display_size=.014
    for i,m in enumerate(mesh.materials):
        if m==trim:mesh.materials[i]=alt
    C.view_layer.update()
    return col
def export(group,tag):
    B.ops.object.select_all(action='DESELECT')
    for o in group.objects:o.select_set(True)
    for obj in group.objects:
        if obj.type=='MESH':
            mod=obj.modifiers.new('GLB faces','TRIANGULATE')
            mod.min_vertices=5
    B.ops.export_scene.gltf(filepath=str(out/(name+'_'+tag+'.glb')),export_format='GLB',use_selection=True,export_extras=True,export_yup=True,export_tangents=True,export_apply=True)
    for obj in group.objects:
        if obj.type=='MESH':obj.modifiers.remove(obj.modifiers[-1])
    B.ops.object.select_all(action='DESELECT')
def studio(main):
    global cam,col,root,focus,size,bounds
    col=collection('Studio');root=None
    S.world=B.data.worlds.new('Studio');S.world.use_nodes=True
    bg=S.world.node_tree.nodes.get('Background').inputs
    bg[0].default_value=(.322,.378,.46,1);bg[1].default_value=.42
    cam=link('Camera',B.data.cameras.new('Camera'));S.camera=cam
    cam.data.type='ORTHO';cam.data.clip_start=.0005;cam.data.clip_end=100
    bounds=[o.matrix_world@Vector(p) for o in main.objects if o.type=='MESH' for p in o.bound_box]
    lo=Vector([min(p[i] for p in bounds) for i in range(3)])
    high=Vector([max(p[i] for p in bounds) for i in range(3)])
    focus=(lo+high)*.5;size=max(high-lo)
    box('Backdrop',(focus.x,focus.y,lo.z-size*.125),(size*40,size*40,size*.05),stage)
    for pos,w,h,power,color in [((-.64,-.81,1.22),1.24,.32,18,(.92,.951,1)),((.28,.53,.77),1.41,.126,32,(.755,.887,1)),((.97,-.361,.323),.59,.24,8,(1,.695,.466)),((-.84,.1,.23),.28,.42,8,(.745,.842,1))]:
        light=B.data.lights.new('Strip','AREA');light.shape='RECTANGLE';light.size=w*size;light.size_y=h*size;light.energy=power*size*size;light.color=color
        o=link('Strip',light);o.location=focus+Vector(pos)*size
        o.rotation_euler=(focus-o.location).to_track_quat('-Z','Y').to_euler()
def frame(direction,W,H):
    q=(-Vector(direction)).to_track_quat('-Z','Y')
    points=[q.inverted()@(p-focus) for p in bounds]
    x,y=[(min(p[i] for p in points)+max(p[i] for p in points))*.5 for i in [0,1]]
    cam.location=focus+q@Vector((x,y,size*2))
    cam.rotation_euler=q.to_euler()
    cam.data.ortho_scale=max(max(abs(p.x-x) for p in points),max(abs(p.y-y) for p in points)*W/H)*2.28
    S.render.resolution_x=W;S.render.resolution_y=H
def render(tag,direction,W,H):
    frame(direction,W,H)
    S.render.filepath=str(out/(tag+'.png'))
    B.ops.render.render(write_still=True)
def generate(i):
    global idx,name,out
    idx=i;name=names[i];out=base/name;out.mkdir(exist_ok=True)
    setup();materials()
    main=build(0)
    if not draft:
        export(main,'LOD0')
        other=variant(main);export(other,'Arctic')
        other.hide_viewport=True;other.hide_render=True
        for k in [1,2]:
            groupLOD=build(k)
            export(groupLOD,'LOD'+str(k))
            groupLOD.hide_viewport=True;groupLOD.hide_render=True
    studio(main)
    hero=(-.61,-1,.36) if idx<6 else (-.37,-1,.47) if idx<8 else (-.42,-1,.49)
    ratio=820 if idx<2 else 680
    if draft:
        render('Draft',hero,800,512 if idx<2 else 422)
        return
    frame(hero,1440,ratio)
    for area in C.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
            area.spaces.active.overlay.show_overlays=False
            area.spaces.active.shading.color_type='MATERIAL'
            area.spaces.active.clip_start=.0005
    B.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')))
    render('Hero',hero,1440,ratio)
    render('Side',(0,-1,.001),1280,768 if idx<2 else 536)
    for p in main.objects:
        if p.type=='EMPTY' and p['part_id']=='Style':
            for child in p.children:child.hide_render=True
    other.hide_render=False
    render('Arctic',(1.43,-.625,.68),1200,800)
for i,key in enumerate(names):
    if key in args or 'all' in args:generate(i)
