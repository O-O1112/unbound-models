import bpy as B, bmesh, sys, os, math, json
from math import sin,cos,pi,sqrt
from mathutils import Vector, Matrix, Quaternion
from pathlib import Path
out=Path(__file__).resolve().parent
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
B.ops.wm.read_factory_settings(use_empty=True)
C=B.context
S=C.scene
S.render.engine='CYCLES'
S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG'
S.cycles.samples=14
S.cycles.use_denoising=True
S.cycles.max_bounces=6
S.cycles.transparent_max_bounces=10
S.view_settings.view_transform='AgX'
S.view_settings.look='AgX - Medium High Contrast'
prefs=C.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type='OPTIX'
    prefs.get_devices_for_type('OPTIX')
    for device in prefs.devices: device.use=device.type=='OPTIX'
    if any(d.use for d in prefs.devices): S.cycles.device='GPU'
except Exception: pass
S.render.use_persistent_data=True
B.context.preferences.filepaths.save_version=0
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
model=args[0]
base=out
out=base/model
out.mkdir(exist_ok=True)
apex,suv,truck,bike=[model==n for n in ['ApexR','TerraX','AtlasD','Raven900']]
assert any([apex,suv,truck,bike])
pigment=(.82,.069,.012) if apex else (.23,.326,.186) if suv else (.027,.22,.53) if truck else (.67,.012,.021)
paint=mat('Enamel',pigment,.74,.235,.56)
black=mat('Graphite trim',(.014,.019,.024),.42,.29,.15)
rubber=mat('Rubber',(.012,.014,.017),0,.53)
chrome=mat('Machined alloy',(.53,.57,.62),.9,.21)
dark=mat('Smoked alloy',(.086,.094,.108),.82,.29)
red=mat('Garnet lens',(.5,.004,.009),.33,.2,.5)
led=mat('Ice LED',(.74,.92,1),.15,.23,0,5)
tail=mat('Ruby LED',(.94,.008,.012),0,.22,0,2.5)
gold=mat('Caliper copper',(.9,.19,.033),.42,.28)
leather=mat('Saddle leather',(.29,.094,.047),0,.46)
inside=mat('Cabin charcoal',(.025,.029,.033),.06,.52)
display=mat('Display',(.025,.36,.44),.15,.24,0,1)
glass=mat('Solar glass',(.08,.16,.19),.32,.095,.38)
g=glass.node_tree.nodes.get('Principled BSDF').inputs
g['Alpha'].default_value=.46
glass.diffuse_color=(.08,.16,.19,.46)
glass.surface_render_method='DITHERED'
glass.use_transparency_overlap=True
studio=mat('Stage',(.23,.254,.27),0,.38)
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
def curve(t,points):
    for (a,b),(c,d) in zip(points,points[1:]):
        if t<=c:return b+(d-b)*(t-a)/(c-a)
    return points[-1][1]

ivory=mat('Porcelain',(.75,.77,.74),.22,.33)
brass=mat('Satin bronze',(.412,.225,.078),.75,.31)
amber=mat('Amber',(.98,.29,.012),.14,.25,.45,1.2)
carbon=mat('Carbon',(.009,.012,.018),.27,.26,.16)
def part(name,p=(0,0,0),axis='',angle=0):
    global root
    root=None
    root=pivot(name,p)
    if axis:root['axis']='local '+axis
    if angle:root['open_degrees']=angle
    return root
def badge(text,p,size,m,rot=(pi/2,0,0)):
    if level==2:return
    data=B.data.curves.new('Badge','FONT')
    data.body=text;data.align_x='CENTER';data.align_y='CENTER'
    data.size=size;data.extrude=.001;data.materials.append(m)
    obj=link('Badge',data);obj.rotation_euler=rot;obj.location=p
def slab(name,rows,m):
    # Sections are Y, half width, bottom, top.
    bands=[]
    for y,w,b,t in rows:
        h=t-b
        bands.append([(x*w,y,b+q*h) for x,q in [(-.86,0),(-1,.18),(-1,.67),(-.83,.95),(0,1),(.83,.95),(1,.67),(1,.18),(.86,0),(-.86,0)]])
    grid(name,bands,m)
    for i in [0,-1]:
        geo(name,bands[i][:-1],[tuple(range(9)) if i else tuple(reversed(range(9)))],m)
def cockpit(x,y,z):
    box('Bucket',(x,y,z),(.486,.477,.127),inside,.059)
    box('Back',(x,y+.211,z+.267),(.5,.157,.588),inside,.072,(-.18,0,0))
    box('Pad',(x,y+.263,z+.594),(.266,.125,.159),inside,.057)
    if level<2:
        for s in [-1,1]:
            box('Piping',(x+s*.199,y+.154,z+.28),(.079,.111,.489),leather,.036,(-.18,0,0))
    if x<0:
        tube('Steering',[(x+.16*cos(t),y-.373-.049*sin(t),z+.341+.16*sin(t)) for t in lin(0,2*pi,[36,20,10][level])[:-1]],.019,black,closed=True)
        cylinder('Column',(x,y-.48,z+.34),.061,.23,black,'Y')
        for a in (0,pi,1.5*pi):tube('Strut',[(x,y-.373,z+.341),(x+.16*cos(a),y-.373-.049*sin(a),z+.341+.16*sin(a))],.018,dark)
def wheel(x,y,r,w,name):
    global root
    s=1 if x>=0 else -1
    z=r+.002
    part(name,(x,y,z),'X')
    n=[64,32,16][level]
    h=w/2
    def ring(profile,m):
        grid('Turned surface',[[(x+s*h*a,y+r*b*cos(t),z+r*b*sin(t)) for a,b in profile] for t in lin(0,2*pi,n)],m,s<0)
    q=.735 if apex else .665 if bike else .568
    ring([(1,q), (1,.814),(.954,.922),(.76,.978),(.55,.997),(0,1),(-.55,.997),(-.76,.978),(-.954,.922),(-1,.814),(-1,q),(1,q)],rubber)
    ring([(1,q),(.99,q-.036),(-.99,q-.036),(-1,q),(1,q)],chrome if not suv else brass)
    if hi:
        for a in lin(0,2*pi,46)[:-1]:
            for d in [-1,1]:
                if bike:
                    tube('Tread',[(x+d*h*t,y+r*b*cos(a+.058*t),z+r*b*sin(a+.058*t)) for t,b in [(.1,1),(.54,.996),(.76,.977),(.925,.929)]],.002,rubber,4)
                else:
                    box('Tread',(x+d*w*.275,y+r*.986*cos(a),z+r*.986*sin(a)),(w*.413,.012 if suv else .006,.029 if suv else .01),rubber,.001,(a,0,d*.395))
        for k in (.69,.79):
            if k>q:ring([(.999,k),(1.012,k+.005),(.999,k+.012)],rubber)
    if not bike:cylinder('Drum',(x,y,z),r*(q-.03),w*.8,dark)
    count=5 if apex else 6 if suv else 8
    for a in lin(0,2*pi,count)[:-1]:
        for d in ([-1,1] if apex or bike else [1]):
            a1=a+d*.245
            u=r*.117*cos(a);v=r*.117*sin(a)
            U=r*(q-.026)*cos(a1);V=r*(q-.026)*sin(a1)
            center=(x+(0 if bike else s*h*.91),y+(u+U)/2,z+(v+V)/2)
            rot=(math.atan2(V-v,U-u),0,0)
            box('Blade',center,(.034,math.hypot(U-u,V-v)+.019,.021 if bike or apex else .065),brass if suv or bike else dark if apex else chrome,.006,rot)
            if apex and level<2:box('Blade trim',(center[0]+s*.017,center[1],center[2]),(.003,math.hypot(U-u,V-v),.009),chrome,.001,rot)
        if hi and not bike:cylinder('Lug',(x+s*h*1.076,y+.048*cos(a),z+.048*sin(a)),.01,.008,chrome,seg=6)
    cylinder('Axle',(x,y,z),r*.169,w*1.076,dark,bev=.006)
    if level<2:
        for sign in ([-1,1] if bike else [s]):
            dx=x+sign*h*(.62 if bike else .831)
            cylinder('Disc',(dx,y,z),r*.46,.009,chrome,bev=.002)
            if hi:
                for t in lin(0,2*pi,24)[:-1]:
                    cylinder('Vent',(dx+sign*.005,y+.392*r*cos(t),z+.392*r*sin(t)),.006,.002,black,seg=6)
        old=root
        root=next(o for o in col.objects if o.type=='EMPTY' and o.name.startswith('FrontFork')) if bike and y<0 else chassis
        box('Brake',(dx+sign*.008,y+r*.35,z),(.022,.061,.145),gold,.01)
        root=old
def cars():
    global chassis,wheels,hulls,center,front,distance,root
    chassis=part('Frame')
    A=1.37 if apex else 1.47
    L=2.205 if apex else 2.418
    R=.349 if apex else .411
    track=.837 if apex else .842
    rad=R+(.038 if apex else .068)
    n=[16,8,4][level]
    floor=.126 if apex else .312
    center=.619 if apex else .914
    front=(-5.43,-5.87,2.48) if apex else (-5.64,-6.66,3.02)
    distance=7.87 if apex else 8.51
    wheels=[(s*track,y,R,.265 if apex else .29,('L' if s<0 else 'R')+('_Front' if y<0 else '_Rear')+'_Wheel') for s in [-1,1] for y in [-A,A]]
    hulls=[((0,0,center*.776),(1.899,2*L,center*1.08)),((0,.44 if apex else .65,center*1.59),(1.43 if apex else 1.6,1.677 if apex else 3.05,center*.635))]
    def width(y):
        if apex:return curve(y,[(-L,.785),(-2.028,.914),(-1.711,.995),(-1.385,1.013),(-1,.956),(-.22,.906),(.66,.95),(1.316,1.046),(1.88,1.022),(L,.956)])
        return curve(y,[(-L,.915),(-2.18,.975),(-1.45,.99),(0,.971),(1.49,.999),(2.21,.985),(L,.931)])
    def belt(y):
        if apex:return curve(y,[(-L,.472),(-2.015,.60),(-1.756,.763),(-1.413,.836),(-1.164,.832),(-.925,.802),(.35,.822),(1.29,.956),(L,.88)])
        return 1.218+.048*y/L-.05*max(0,-y-2)
    def low(y):
        d=abs(abs(y)-A)
        return floor if d>rad else R+sqrt(max(0,rad*rad-d*d))
    def deck(y,u):
        z=belt(y)
        if apex and y<-.94:z-=.138*max(0,1-abs(y+1.4)/.86)*(1-u*u)
        return (.918*width(y)*u,y,z+.034*(1-u*u))
    def side(y,s):
        b=belt(y);l=low(y);w=width(y)
        return [(s*w*f,y,l+(b-l)*t) for f,t in [(.929,0),(.945,.07),(.96,.12),(.967,.43),(.998,.757),(1,.819),(.983,.941),(.918,1)]]
    ys=lin(-L,L,n*4)
    for y in [-A,A]:
        ys.extend(y+(rad-.00001)*cos(t) for t in lin(0,pi,2*n))
        ys.extend([y-rad-.001,y+rad+.001])
    def sub(a,b):return sorted(set([a,b]+[t for t in ys if a<t<b]))
    box('Base',(0,0,floor+.042),(1.489,2*L-.128,.106),black,.037)
    box('Floor',(0,0,floor+.09),(1.68,1.94,.095),inside,.04)
    a,b,c,d=(-.928,-.094,.696,1.61) if apex else (-.956,-.421,1.902,2.285)
    roofW=.646 if apex else .805
    roofH=1.193 if apex else 1.808
    def top(y,u):
        return (u*roofW,y,roofH+.049*(1-u*u)+.028*sin(pi*(y-b)/(c-b)))
    us=lin(-1,1,n*2)
    grid('Canopy',[[top(t,u) for u in us] for t in lin(b,c,n)],carbon)
    for i,(p,q) in enumerate([(a,b),(d,c)]):
        grid('Glazing',[[Vector(deck(p,u)).lerp(Vector(top(q,u)),h) for u in us] for h in lin(0,1,n)],glass,i==1)
        tube('Seal',[deck(p,u) for u in us],.013,black)
        tube('Seal',[top(q,u) for u in us],.018,black)
    for start,end in [(-L,a),(d,L)]:
        if start<0:
            part('Hood',(0,a,belt(a)),'X',-49)
        elif apex:
            part('EngineCover',(0,d,belt(d)),'X',48)
        grid('Deck',[[deck(t,u) for u in us] for t in sub(start,end)],paint)
        for s in [-1,1]:tube('Seam',[deck(t,s) for t in sub(start,end)],.004,rubber)
        root=chassis
        if start<0 or apex:
            grid('Bay',[[Vector(deck(t,u))-Vector((0,0,.106*(1-u*u))) for u in us] for t in sub(start,end)],black)
            for k in lin(-.35,.35,7):
                t=(start+end)*.5
                box('Ribs',(k,t,deck(t,k)[2]-.085),(.041,.23,.022),dark,.009)
    def upper(y,s):
        if y<b:return Vector(deck(a,s)).lerp(Vector(top(b,s)),(y-a)/(b-a))
        if y>c:return Vector(top(c,s)).lerp(Vector(deck(d,s)),(y-c)/(d-c))
        return Vector(top(y,s))
    for s in [-1,1]:
        root=chassis
        for y in [-A,A]:
            arc=[(s*(width(t)*(.948 if apex else .985)),t,low(t)) for t in sub(y-rad-.001,y+rad+.001)]
            tube('Flare',arc,.012 if apex else .049,paint if apex else black)
            grid('Liner',[arc,[(s*.642,t,z) for x,t,z in arc]],rubber)
        box('Sill',(s*.901,0,floor+.004),(.14,1.936,.069),carbon,.023)
        if suv:
            box('Step',(s*.988,0,.284),(.144,1.974,.06),dark,.023)
            tube('Rack',[(s*.688,-.342,1.845),(s*.688,-.19,1.954),(s*.688,1.71,1.954),(s*.688,1.887,1.844)],.028,dark)
            for y in [.023,1.49]:
                if s<0:box('Roof bar',(0,y,1.968),(1.5,.081,.046),black,.017)
        else:
            root=next(o for o in col.objects if o.type=='EMPTY' and o.name.startswith('EngineCover'))
            box('Wing mount',(s*.529,1.99,.98),(.04,.152,.203),black,.012,(.19,0,0))
            box('Wing tip',(s*.965,2,1.076),(.022,.304,.12),carbon,.01,(.16,0,0))
            if s<0:box('Wing',(0,2,1.081),(1.935,.247,.048),carbon,.019,(.16,0,0))
            root=chassis
            geo('Side intake',[(s*.945,.678,.304),(s*1.016,1.009,.703),(s*.961,.651,.647)],[(0,1,2)],black)
            tube('Intake fin',[(s*.961,.651,.647),(s*1.016,1.009,.703),(s*.945,.678,.304)],.018,carbon)
        breaks=[-L,a,.637,d,L] if apex else [-L,a,.198,1.246,d,L]
        for i,(p,q) in enumerate(zip(breaks,breaks[1:])):
            door=i==1 or (suv and i==2)
            root=chassis
            if door:
                part(('Left' if s<0 else 'Right')+('_Front' if i==1 else '_Rear')+'_Door',(s*.875,p,belt(p)-.19),'Z',-s*58)
                t=q-.174
                box('Pull',(s*width(t),t,belt(t)-.123),(.038,.167,.036),black,.013)
                tube('Shut line',side(p,s),.004,black)
                tube('Shut line',side(q,s),.004,black)
                grid('Lining',[[(s*.833,t,low(t)),(s*.815,t,belt(t)),deck(t,s)] for t in sub(p,q)],inside)
                if i==1:
                    tube('Mirror',[(s*.859,-.728,belt(-.728)),(s*1.034,-.622,belt(-.728)+.1)],.022,carbon)
                    box('Mirror cap',(s*1.065,-.641,belt(-.728)+.129),(.235,.131,.097 if apex else .156),carbon,.044)
                    box('Glass',(s*1.065,-.573,belt(-.728)+.129),(.19,.009,.074 if apex else .112),chrome,.003)
            grid('Bodywork',[side(t,s) for t in sub(p,q)],paint,s>0)
            if p>=a and q<=d:
                path=sorted(set(lin(p,q,n)+[v for v in (b,c) if p<v<q]))
                grid('Window',[[deck(t,s),upper(t,s)] for t in path],glass if door or suv else paint,s>0)
                tube('Header',[upper(t,s) for t in path],.028 if apex else .039,carbon)
                tube('Belt trim',[deck(t,s) for t in path],.013,black)
                if q<d:tube('Pillar',[deck(q,s),upper(q,s)],.032,black)
        root=chassis
        if suv:
            tube('D pillar',[top(c,s),deck(d,s)],.071,paint)
        cockpit(s*.448,.076,.355 if apex else .659)
    if suv:box('Bench',(0,1.176,.754),(1.55,.547,.45),inside,.116)
    box('Dash',(0,-.64,belt(-.64)-.136),(1.647,.402,.233),inside,.079)
    box('Console',(0,-.434,belt(-.64)-.068),(.319,.049,.173),black,.02)
    for sign in [-1,1]:
        y=L*sign
        verts=side(y,-1)+[deck(y,u) for u in us[1:-1]]+side(y,1)[::-1]
        geo('End',verts,[tuple(range(len(verts)))],paint)
        if apex:
            box('Diffuser',(0,y,.142),(1.79 if sign>0 else 1.569,.198,.061),carbon,.028)
            if sign<0:
                box('Grill',(0,y-.017,.278),(1.029,.077,.211),carbon,.037)
                for h in lin(.204,.352,7):box('Fin',(0,y-.058,h),(.977,.01,.009),dark)
                for s in [-1,1]:
                    box('Duct',(s*.638,y-.017,.277),(.213,.076,.205),black,.032,(0,s*.239,0))
                    for k in [0,.037]:
                        tube('LED',[(s*.463,y-.036,.418+k),(s*.743,y-.043,.457+k),(s*.859,-2.021,.585+k),(s*.907,-1.919,.638+k)],.011,led)
                    tube('Lip',[(s*.454,y-.073,.156),(s*.538,y-.064,.371),(s*.755,y-.038,.393)],.014,paint)
                badge('A P E X',(0,y-.01,.427),.062,chrome)
            else:
                box('Tail panel',(0,y+.017,.686),(1.835,.071,.242),carbon,.057)
                for s in [-1,1]:
                    for z in [.682,.746]:tube('Blade',[(s*.194,y+.061,z),(s*.802,y+.061,z),(s*.873,y+.061,z-.038)],.014,tail)
                    cylinder('Tailpipe',(s*.709,y+.036,.306),.09,.158,chrome,'Y')
                    cylinder('Tip',(s*.709,y+.116,.306),.077,.007,black,'Y')
                for t in lin(-.527,.527,7):box('Strake',(t,y,.205),(.017,.24,.156),black,.005)
                badge('A P E X   R',(0,y+.017,.468),.086,chrome,(pi/2,0,pi))
        else:
            box('Bumper',(0,y,.439),(1.848,.212,.298),black,.075)
            box('Skid plate',(0,y+sign*.109,.375),(1.139,.058,.136),dark,.021)
            if sign<0:
                box('Grille',(0,y-.025,.856),(1.768,.102,.461),black,.056)
                for t in lin(-.538,.538,15):box('Vertical vane',(t,y-.087,.846),(.031,.039,.365),dark,.01)
                box('Cross bar',(0,y-.113,.867),(1.141,.039,.143),black,.018)
                badge('T E R R A',(0,y-.135,.867),.091,ivory)
                for s in [-1,1]:
                    cylinder('Headlamp',(s*.711,y-.073,.875),.143,.073,dark,'Y')
                    tube('Halo',[(s*.711+.111*cos(t),y-.116,.875+.111*sin(t)) for t in lin(0,2*pi,n*3)[:-1]],.016,led,closed=True)
                    box('Fog',(s*.709,y-.105,.486),(.194,.036,.061),amber,.015)
            else:
                for s in [-1,1]:
                    box('Tail',(s*.791,y+.03,.946),(.137,.098,.447),red,.037)
                    for h in [.811,.93,1.049]:box('Signal',(s*.791,y+.083,h),(.102,.016,.047),tail,.006)
                badge('T E R R A   X',(0,y+.014,.936),.096,chrome,(pi/2,0,pi))
    for w in wheels:wheel(*w)

if truck or bike:
    path=base/('atlas.py' if truck else 'raven.py')
    exec(compile(path.read_text(encoding='utf8'),str(path),'exec'))
else:design=cars
def build(k):
    global col,root,level,hi
    level=k;hi=k==0;root=None
    col=collection(model+' | LOD'+str(k))
    design()
    # Model in vehicle coordinates, then shift each mesh into its joint frame.
    for o in col.objects:
        if o.parent:o.location-=o.parent.location
    C.view_layer.update()
    B.ops.object.select_all(action='DESELECT')
    parts=[o for o in col.objects if o.type=='EMPTY']
    for o in col.objects:
        if o.type!='EMPTY':o.select_set(True);C.view_layer.objects.active=o
    B.ops.object.convert(target='MESH')
    B.ops.object.select_all(action='DESELECT')
    for node in parts:
        children=list(node.children)
        for child in children: child.select_set(True)
        C.view_layer.objects.active=children[0]
        if len(children)>1:B.ops.object.join()
        obj=C.object
        obj.name=node.name.split('.')[0]+'_LOD'+str(k)
        B.ops.object.transform_apply(location=True,rotation=True,scale=True)
        obj.select_set(False)
    if bike:
        fork=next(o for o in parts if o.name.startswith('FrontFork'))
        rim=next(o for o in parts if o.name.startswith('Front_Wheel'))
        rim.parent=fork
        rim.location-=fork.location
        C.view_layer.update()
    return col

def saveglb(group,name):
    B.ops.object.select_all(action='DESELECT')
    for o in group.objects:
        o.select_set(True)
        if o.get('axis')=='local Z':o['axis']='local Y'
    B.ops.export_scene.gltf(filepath=str(out/(name+'.glb')),export_format='GLB',use_selection=True,export_extras=True,export_yup=True)
    for o in group.objects:
        if o.get('axis')=='local Y':o['axis']='local Z'
    B.ops.object.select_all(action='DESELECT')

def render(name,eye,focus,lens,w=1440,h=900):
    cam.location=eye;cam.rotation_euler=(Vector(focus)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=lens
    S.render.resolution_x=w;S.render.resolution_y=h
    S.render.filepath=str(out/(name+'.png'))
    B.ops.render.render(write_still=True)
def showroom():
    global col,cam,root
    root=None
    col=collection('Studio')
    S.world=B.data.worlds.new('Gallery')
    S.world.use_nodes=True
    S.world.node_tree.nodes.get('Background').inputs[0].default_value=(.34,.38,.45,1)
    S.world.node_tree.nodes.get('Background').inputs[1].default_value=.52
    cam=link('Camera',B.data.cameras.new('Camera'));S.camera=cam
    box('Floor',(0,0,-.054),(1600,1600,.1),studio)
    for pos,w,h,energy,color in [
        ((-4,-3,5),5,2,510,(.88,.95,1)),((3,1,4),5,1,830,(1,.91,.76)),
        ((0,0,6),6,3,510,(1,1,1)),((-2,5,2.7),4,1,405,(.81,.91,1)),
        ((1,-5,2),3,1.2,215,(1,.96,.91))]:
        lamp=B.data.lights.new('Softbox','AREA');lamp.shape='RECTANGLE'
        lamp.size=w;lamp.size_y=h;lamp.energy=energy;lamp.color=color
        o=link('Softbox',lamp);o.location=pos
        o.rotation_euler=(Vector((0,0,.65))-Vector(pos)).to_track_quat('-Z','Y').to_euler()
root=None

main=build(0)
if 'draft' not in args:
    saveglb(main,model+'_LOD0')
    for k in [1,2]:
        group=build(k)
        saveglb(group,model+'_LOD'+str(k))
        group.hide_viewport=True;group.hide_render=True
    root=None
    col=collection('Collision')
    for p,size in hulls:box('COL_Hull',p,size,rubber)
    for x,y,r,w,name in wheels:cylinder('COL_'+name,(x,y,r+.002),r,w,rubber,seg=16)
    saveglb(col,model+'_Collision')
    col.hide_viewport=True;col.hide_render=True
showroom()
focus=(0,0,center)
cam.location=front
cam.rotation_euler=(Vector(focus)-Vector(front)).to_track_quat('-Z','Y').to_euler()
cam.data.lens=52
S.render.resolution_x=1280;S.render.resolution_y=800
for area in C.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.region_3d.view_perspective='CAMERA'
        area.spaces.active.overlay.show_overlays=False
        area.spaces.active.shading.color_type='MATERIAL'
if 'draft' in args:
    S.cycles.samples=4
    render('Draft',front,focus,52,768,480)
else:
    B.ops.wm.save_as_mainfile(filepath=str(out/(model+'.blend')))
    render('Front',front,focus,52,1280,800)
    render('Rear',(-front[0],-front[1],front[2]*.855),focus,52,1280,800)
    render('Profile',(-distance,0,center*1.5),focus,50,1280,720)
    if not bike:
        for o in main.objects:
            if 'open_degrees' in o:o.rotation_euler[2 if 'Door' in o.name else 0]=math.radians(o['open_degrees'])
        render('Open',(-distance*.784,distance*.83,distance*.536),focus,47,1280,800)
    else:
        render('Engine',(-1.374,.531,.7),(0,0,.475),49,1280,800)
