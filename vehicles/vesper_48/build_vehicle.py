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
S.cycles.samples=20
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
paint=mat('Fjord petrol metallic',(.018,.205,.238),.74,.235,.56)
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
def width(y):
    return curve(y,[(-2.36,.817),(-2.23,.898),(-1.97,.937),(-1.46,.955),(-.89,.923),(.1,.907),(.9,.932),(1.43,.961),(1.95,.95),(2.23,.91),(2.36,.845)])
def belt(y):
    return curve(y,[(-2.36,.762),(-2.18,.816),(-1.72,.887),(-1.08,.941),(-.93,.959),(.4,.998),(1.45,1.054),(1.93,1.065),(2.29,1.042),(2.36,1.015)])
def deck(y,t):
    return (t*width(y)*.915,y,belt(y)+.056*(1-t*t)+.012*sin(pi*abs(t))**6)
def lower(y):
    d=abs(abs(y)-1.425)
    return .351+sqrt(max(0,.398**2-d*d)) if d<=.398 else .159
def side(y,s):
    z=belt(y);x=width(y);l=lower(y)
    h=z-l
    return [(s*x*f,y,l+q*h) for f,q in [(.944,0),(.954,.08),(.96,.24),(.983,.53),(.998,.7),(1,.77),(.996,.81),(.997,.85),(.986,.92),(.953,.976),(.915,1)]]
def wheel(s,y):
    global root
    root=None
    x=s*.82;z=.351
    root=pivot(('Left' if s<0 else 'Right')+('_Front' if y<0 else '_Rear')+'_Wheel',(x,y,z))
    root['axis']='local X'
    n=[72,36,16][level]
    def ring(name,profile,m):
        return grid(name,[[(x+s*w,y+r*cos(a),z+r*sin(a)) for w,r in profile] for a in lin(0,2*pi,n)],m,s>0)
    ring('Tire',[(.076,.239),(.107,.247),(.119,.29),(.12,.314),(.11,.336),(.092,.35),(-.092,.35),(-.11,.337),(-.12,.308),(-.11,.242),(.076,.239)],rubber)
    if hi:
        for offset in [-.065,-.022,.022,.065]:
            ring('Tread channel',[(offset-.004,.351),(offset+.004,.351)],black)
        for a in lin(0,2*pi,54)[:-1]:
            for sign in [-1,1]:
                box('Shoulder tread',(x+sign*.066,y+.349*cos(a),z+.349*sin(a)),(.069,.004,.008),rubber,0,(a,0,sign*.37))
        for r in [.257,.307,.32]:
            ring('Sidewall',[(.12,r-.002),(.122,r),(.12,r+.002)],rubber)
    cylinder('Barrel',(x,y,z),.249,.19,dark)
    ring('Rim',[(.095,.226),(.114,.237),(.115,.246),(.109,.25),(.077,.249)],chrome)
    if level<2:
        cylinder('Brake rotor',(x+s*.097,y,z),.197,.009,chrome,bev=.002)
        hub=root
        root=next(o for o in col.objects if o.type=='EMPTY' and o.name.startswith('Body'))
        box('Caliper',(x+s*.102,y+.149,z),(.022,.073,.193),gold,.014)
        root=hub
        if hi:
            for a in lin(0,2*pi,32)[:-1]:
                cylinder('Drill',(x+s*.102,y+.174*cos(a),z+.174*sin(a)),.005,.002,black,seg=7)
    for a in lin(0,2*pi,5)[:-1]:
        for sign in [-1,1]:
            pts=[(.044,a+sign*.15),(.126,a+sign*.125),(.227,a+sign*.29)]
            for j,((r,b),(R,c)) in enumerate(zip(pts,pts[1:])):
                u,v=r*cos(b),r*sin(b);U,V=R*cos(c),R*sin(c)
                rot=(math.atan2(V-v,U-u),0,0)
                box('Split spoke',(x+s*.116,y+(u+U)/2,z+(v+V)/2),(.022,math.hypot(V-v,U-u)+.015,.029),dark,.004,rot)
                if level<2:box('Cut face',(x+s*.128,y+(u+U)/2,z+(v+V)/2),(.003,math.hypot(V-v,U-u)+.01,.012),chrome,.001,rot)
        if hi:cylinder('Bolt',(x+s*.133,y+.038*cos(a),z+.038*sin(a)),.007,.008,chrome,seg=6)
    cylinder('Hub',(x+s*.115,y,z),.059,.033,dark,bev=.004)
    cylinder('Center cap',(x+s*.134,y,z),.026,.006,chrome,bev=.002)
    root=None
def shell():
    global root
    root=pivot('Body',(0,0,0));body=root
    n=[12,6,3][level]
    ys=lin(-2.36,2.36,n*4)+[-2.36,-2.23,-1.97,-1.46,-.89,.1,.9,1.43,1.95,2.23,2.36,-1.028,-.95,.23,1.218,1.69]
    for y in (-1.425,1.425):
        ys.extend(y+.39799*cos(a) for a in lin(0,pi,n*2))
        ys.extend([y-.399,y+.399])
    def span(a,b):
        return sorted(set([a,b]+[t for t in ys if a<t<b]))
    box('Undertray',(0,0,.184),(1.42,4.49,.089),black,.032)
    box('Footwell',(0,.03,.33),(1.63,2.039,.18),inside,.04)
    for a,b in [(-2.36,-1.026),(1.024,2.36)]:
        box('Core',(0,(a+b)/2,.45),(1.34,b-a-.032,.47),black,.054)
    for s in [-1,1]:
        for y in [-1.425,1.425]:
            path=[(s*width(t)*.951,t,lower(t)) for t in span(y-.399,y+.399)]
            tube('Rolled wheel arch',path,.012,paint)
            grid('Wheel well',[path,[(s*.65,t,h) for _,t,h in path]],rubber)
        box('Rocker',(s*.872,0,.181),(.087,2.045,.1),black,.03)
        tube('Sill',[(s*.918,-1,.175),(s*.925,.82,.17),(s*.931,1,.19)],.011,chrome)
        doors=[]
        for i,(a,b) in enumerate([(-2.36,-.95),(-.95,.23),(.23,1.218),(1.218,2.36)]):
            if i in (1,2):
                root=None
                root=pivot(('Left' if s<0 else 'Right')+('_Front' if i==1 else '_Rear')+'_Door',(s*.868,a,.77))
                root['axis']='local Z';root['open_degrees']=-s*62
                doors.append(root)
            else:root=body
            grid('Pressed panel',[side(t,s) for t in span(a,b)],paint,s>0)
            if i:
                tube('Panel gap',side(a,s),.0045,rubber)
            if i in (1,2):
                t=b-.177
                box('Handle pocket',(s*width(t),t,belt(t)-.116),(.014,.185,.038),black,.006)
                box('Flush handle',(s*(width(t)+.009),t,belt(t)-.112),(.014,.149,.022),chrome,.006)
                grid('Door card',[[(s*.819,u,max(.29,lower(u))),(s*.806,u,belt(u)-.03),(s*.915*width(u),u,belt(u))] for u in span(a,b)],inside,s<0)
                box('Armrest',(s*.779,(a+b)/2,.715),(.079,.61,.07),leather,.026)
                if level<2:
                    box('Latch',(s*.807,a+.287,.857),(.042,.167,.058),black,.014)
                    box('Lever',(s*.787,a+.287,.861),(.019,.129,.02),chrome,.006)
                    cylinder('Speaker',(s*.811,a+.218,.497),.094,.036,black)
                    cylinder('Speaker cone',(s*.79,a+.218,.497),.069,.01,dark)
                if i==1:
                    tube('Mirror arm',[(s*.85,-.757,.99),(s*.976,-.726,1.05)],.027,black)
                    box('Mirror shell',(s*1.027,-.737,1.083),(.255,.132,.111),paint,.051,(0,0,-s*.19))
                    box('Mirror',(s*1.031,-.675,1.083),(.212,.015,.077),chrome,.006,(0,0,-s*.19))
                    tube('Repeater',[(s*.945,-.827,1.069),(s*1.107,-.79,1.069)],.005,led)
        root=body
        def top(y):
            return curve(y,[(-1.01,.955),(-.358,1.364),(-.18,1.409),(.29,1.425),(.77,1.409),(1.02,1.374),(1.658,1.061)])
        def wpt(y,h):
            return (s*(.915*width(y)*(1-h)+curve(y,[(-1.01,.839),(-.358,.67),(.77,.677),(1.02,.68),(1.658,.865)])*h),y,belt(y)+(top(y)-belt(y))*h)
        ts=sorted(set(lin(-1.01,1.658,n*3)+[-.358,-.18,.23,.29,.77,1.02,1.218]))
        for i,(a,b) in enumerate([(-1.01,-.95),(-.95,.23),(.23,1.218),(1.218,1.658)]):
            root=doors[i-1] if i in (1,2) else body
            sub=[a]+[t for t in ts if a<t<b]+[b]
            grid('Side glazing',[[wpt(t,h) for h in [0,1]] for t in sub],glass if i in (1,2) else paint,s>0)
            for h in [0,1]:
                tube('Window seal',[wpt(t,h) for t in sub],.018,black)
                if level<2:tube('Brightwork',[(x+s*.015,y,z+.006) for x,y,z in [wpt(t,h) for t in sub]],.006,chrome)
            if i in (1,2):
                for t in [a,b]:
                    tube('Pillar',[wpt(t,0),wpt(t,1)],.032 if t==.23 else .019,black)
                if i==2:
                    tube('Quarter light',[wpt(1.042,0),wpt(1.042,1)],.013,black)
        root=body
        tube('A pillar',[wpt(-1.01,1),wpt(-.358,1)],.037,paint)
        tube('C pillar',[wpt(1.02,1),wpt(1.658,1)],.052,paint)
    us=lin(-1,1,n*2)
    for i,(a,b) in enumerate([(-2.36,-1.01),(1.658,2.36)]):
        root=None
        root=pivot('Hood' if not i else 'Trunk',(0,b if not i else a,belt(b if not i else a)))
        root['axis']='local X';root['open_degrees']=-52 if not i else 60
        grid('Lid',[[deck(t,u) for u in us] for t in span(a,b)],paint)
        if level<2:
            grid('Insulation',[[(x,y,z-.018) for x,y,z in [deck(t,u*.94) for u in us]] for t in span(a+.018,b-.018)],inside,True)
            for s in [-1,1]:
                tube('Lid reinforcement',[(x,y,z-.022) for x,y,z in [deck(t,s*.802) for t in span(a+.035,b-.035)]],.015,paint)
        for s in [-1,1]:tube('Shut line',[deck(t,s) for t in span(a,b)],.005,black)
        tube('Lid edge',[deck(b if not i else a,u) for u in us],.007,black)
        root=body
        for s in [-1,1]:
            grid('Bay rail',[[deck(t,s),(s*.66,t,.69)] for t in span(a,b)],black)
        if not i:
            box('Engine cover',(0,-1.645,.744),(.788,.796,.17),black,.07)
            box('Intake',(-.51,-1.756,.745),(.198,.648,.164),inside,.05)
            box('Battery',(.52,-1.56,.751),(.215,.378,.197),black,.033)
            if level<2:
                for x in lin(-.24,.24,7):
                    box('Engine rib',(x,-1.633,.834),(.03,.55,.017),dark,.008)
                for x in [-.53,.53]:
                    cylinder('Strut mount',(x,-1.19,.788),.095,.17,dark,'Z',bev=.01)
                    cylinder('Cap',(x,-1.19,.878),.045,.024,chrome,'Z')
                tube('Air line',[(-.54,-2,.793),(-.54,-2.123,.76),(-.239,-2.123,.76),(-.221,-1.94,.76)],.052,rubber)
        else:
            box('Cargo floor',(0,2,.698),(1.34,.699,.026),inside)
            box('Rear bulkhead',(0,1.675,.88),(1.37,.055,.39),inside)
    def roof(t,u):
        return (u*curve(t,[(-.358,.67),(.77,.677),(1.02,.68)]),t,top(t)+.049*(1-u*u))
    grid('Roof',[[roof(t,u) for u in us] for t in sorted(lin(-.358,1.02,n)+[-.18,.29,.77])],paint)
    for a,b in [(-1.01,-.358),(1.658,1.02)]:
        def windshield(t,u):
            v=Vector(deck(a,u)).lerp(Vector(roof(b,u)),t)
            v.z+=sin(t*pi)*.019*(1-u*u)
            return v
        grid('Windshield',[[windshield(t,u) for u in us] for t in lin(0,1,n)],glass,a>0)
        for t in [0,1]:tube('Gasket',[windshield(t,u) for u in us],.014,black)
    for s in [-1,1]:
        tube('Roof rail', [roof(t,s) for t in sorted(lin(-.358,1.02,n)+[-.18,.29,.77])],.026,paint)
    for sign in [-1,1]:
        front=sign<0
        y=2.36*sign
        w=width(y)
        points=[(-x,t,z) for x,t,z in side(y,1)]+[deck(y,u) for u in us[1:-1]]+side(y,1)[::-1]
        center=(0,y,.485)
        geo('Fascia',points+[center],[(k+1,k,len(points)) if front else (k,k+1,len(points)) for k in range(len(points)-1)],paint)
        box('Air dam',(0,y,.226),(1.587,.071,.112),black,.029)
        box('Lip',(0,y,.168),(1.586,.14,.037),dark,.017)
        if front:
            box('Intake surround',(0,y-.016,.389),(1.103,.102,.318),black,.045)
            box('Upper grille',(0,y-.014,.64),(1.542,.064,.143),black,.029)
            for s in [-1,1]:
                tube('Corner marker',[(s*.776,y-.064,.708),(s*.828,-2.315,.717),(s*.893,-2.169,.727)],.011,led)
                box('Bumper bridge',(s*.649,y-.042,.543),(.298,.071,.06),paint,.022)
            for h in (.283,.33,.377,.424,.471):
                box('Intake vane',(0,y-.067,h),(1.01,.014,.012),dark,.005)
            if hi:
                for x in lin(-.49,.49,34):box('Intake fin',(x,y-.066,.378),(.005,.011,.233),dark,.002,(0,.21,0))
            for s in [-1,1]:
                box('Cooling duct',(s*.669,y-.015,.377),(.17,.086,.26),black,.04,(0,s*.13,0))
                for h in [.32,.382,.444]:box('Duct vane',(s*.671,y-.058,h),(.137,.011,.012),dark,.004)
                box('Headlamp',(s*.565,y-.041,.654),(.441,.058,.126),dark,.026,(0,-s*.065,0))
                for x in [.505,.607,.709]:
                    cylinder('Projector',(s*x,y-.074,.651),.036,.016,chrome,'Y',bev=.004)
                    cylinder('Bulb',(s*x,y-.084,.651),.023,.006,led,'Y')
                tube('DRL',[(s*.091,y-.054,.68),(s*.34,y-.077,.689),(s*.77,y-.08,.722),(s*.778,y-.079,.625)],.009,led)
        else:
            box('Rear light bar',(0,y+.011,.85),(1.637,.068,.156),black,.027)
            for s in [-1,1]:
                box('Tail lens',(s*.588,y+.044,.85),(.456,.039,.121),red,.017)
                for h in [.83,.878]:
                    tube('Light blade',[(s*.111,y+.066,h),(s*.66,y+.066,h),(s*.79,y+.066,h+.017)],.009,tail)
                box('Reflector',(s*.675,y+.037,.36),(.186,.033,.032),red,.012)
                for t in [.548,.675]:
                    cylinder('Exhaust',(s*t,y+.047,.224),.055,.092,chrome,'Y',bev=.005)
                    cylinder('Bore',(s*t,y+.095,.224),.046,.003,black,'Y')
            for t in lin(-.427,.427,6):box('Diffuser',(t,y,.185),(.016,.171,.106),black,.005)
            root=next(o for o in col.objects if o.type=='EMPTY' and o.name.startswith('Trunk'))
            tube('Ducktail',[Vector(deck(y,u))+Vector((0,.014,.015)) for u in us],.024,paint)
            root=body
        for s in [-1,1]:
            tube('Vesper crest',[(s*.066,y+sign*.077,.705 if front else .899),(0,y+sign*.077,.625 if front else .825)],.012,chrome)
        plateZ=.386 if front else .592
        if not front:
            box('Rear valance',(0,y+.012,.295),(1.46,.069,.107),dark,.028)
            box('Plate plinth',(0,y+.041,plateZ),(.524,.083,.167),paint,.035)
            tube('Rear accent',[(-.763,y+.013,.45),(0,y+.019,.424),(.763,y+.013,.45)],.007,chrome)
        box('Plate',(0,y+sign*.086,plateZ),(.45,.022,.112),black,.009)
        if level<2:
            data=B.data.curves.new('Badge','FONT');data.body='V E S P E R';data.align_x='CENTER';data.align_y='CENTER';data.size=.066;data.extrude=.001
            data.materials.append(chrome)
            o=link('Lettering',data);o.rotation_euler=(pi/2,0,pi if sign>0 else 0);o.location=(0,y+sign*.1,plateZ)
    root=None
def cabin():
    global root
    root=pivot('Interior',(0,0,0))
    box('Dashboard',(0,-.782,.832),(1.602,.41,.255),inside,.096)
    box('Cockpit trim',(0,-.589,.786),(1.53,.043,.069),leather,.02)
    box('Console',(0,-.062,.534),(.297,.965,.239),inside,.069)
    box('Rear bench',(0,.891,.545),(1.49,.539,.163),leather,.075)
    box('Backrest',(0,1.15,.797),(1.48,.191,.591),leather,.084,(-.21,0,0))
    for s in [-1,1]:
        x=s*.443
        box('Seat base',(x,-.001,.547),(.519,.514,.179),leather,.08)
        box('Seat back',(x,.229,.805),(.51,.164,.582),leather,.078,(-.213,0,0))
        for y in [.319,1.22]:
            box('Head restraint',(x,y,1.14),(.291,.152,.197),leather,.068)
        if level<2:
            for t in [-1,1]:
                box('Bolster',(x+t*.194,.15,.819),(.117,.145,.483),leather,.051,(-.213,0,0))
            for h in lin(.702,.992,7):
                box('Stitch',(x,.136+.21*(h-.804),h),(.255,.006,.004),gold,.002)
    if level<2:
        box('Instrument cluster',(-.434,-.556,.916),(.377,.072,.161),black,.031)
        for x in [-.518,-.36]:
            cylinder('Dial',(x,-.513,.916),.061,.019,dark,'Y')
            tube('Needle',[(x,-.499,.916),(x+.031,-.499,.947)],.002,tail)
            if hi:
                for t in lin(-.64,pi+.64,18):
                    box('Gauge',(x+.051*cos(t),-.501,.916+.051*sin(t)),(.009,.002,.0017),led,0,(0,-t,0))
        tube('Steering wheel',[(-.435+.176*cos(a),-.386-.036*sin(a),.911+.176*sin(a)) for a in lin(0,2*pi,36)[:-1]],.019,black,closed=True)
        cylinder('Column',(-.435,-.473,.911),.057,.182,inside,'Y')
        for a in [0,pi,1.5*pi]:tube('Spoke',[(-.435,-.386,.911),(-.435+.176*cos(a),-.386-.036*sin(a),.911+.176*sin(a))],.018,dark)
        box('Airbag',(-.435,-.368,.911),(.142,.055,.107),black,.021)
        box('Screen',(0,-.54,.908),(.322,.042,.204),black,.017)
        for i,z in enumerate(lin(.846,.97,4)):
            box('UI',(-.065,-.517,z),(.124,.003,.003),display)
            box('UI status',(.085,-.517,z),(.08-.011*i,.003,.006),chrome)
        box('Vent',(0,-.555,.751),(.321,.072,.064),black,.012)
        for h in [.739,.751,.763]:box('Louver',(0,-.516,h),(.304,.006,.003),dark)
        for x in [-.109,.109]:
            cylinder('Climate',(x,-.53,.688),.022,.055,chrome,'Y',bev=.003)
        for s in [-1,1]:
            tube('Steering emblem',[(-.435+s*.029,-.338,.927),(-.435,-.338,.896)],.003,chrome)
        cylinder('Selector',(0,-.198,.676),.048,.052,chrome,'Z',bev=.008)
        box('Mirror',(0,-.468,1.307),(.25,.042,.069),black,.018)
    root=None

def build(k):
    global col,root,level,hi
    level=k;hi=k==0;root=None
    col=collection('Vesper 48 | LOD'+str(k))
    shell();cabin()
    for s in [-1,1]:
        for y in [-1.425,1.425]:wheel(s,y)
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
        B.ops.object.join()
        obj=C.object
        obj.name=node.name.split('.')[0]+'_LOD'+str(k)
        B.ops.object.transform_apply(location=True,rotation=True,scale=True)
        obj.select_set(False)
    return col

def saveglb(group,name):
    B.ops.object.select_all(action='DESELECT')
    for o in group.objects:
        o.select_set(True)
        if 'Door' in o.name and 'axis' in o:o['axis']='local Y'
    B.ops.export_scene.gltf(filepath=str(out/(name+'.glb')),export_format='GLB',use_selection=True,export_extras=True,export_yup=True)
    for o in group.objects:
        if 'Door' in o.name and 'axis' in o:o['axis']='local Z'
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
    saveglb(main,'Vesper48_LOD0')
    for k in [1,2]:
        group=build(k)
        saveglb(group,'Vesper48_LOD'+str(k))
        group.hide_viewport=True;group.hide_render=True
    col=collection('Collision | convex proxies')
    box('COL_Chassis',(0,0,.566),(1.79,4.649,.729),rubber)
    box('COL_Cabin',(0,.287,1.136),(1.456,2.074,.5),rubber)
    for s in (-1,1):
        for t in (-1,1):
            cylinder('COL_Wheel',(s*.82,t*1.425,.351),.35,.233,rubber,seg=16)
    saveglb(col,'Vesper48_Collision')
    col.hide_viewport=True;col.hide_render=True
showroom()
cam.location=(-5.36,-6.58,2.84)
cam.rotation_euler=(Vector((0,-.13,.689))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.lens=56
S.render.resolution_x=1440;S.render.resolution_y=900
for area in C.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.region_3d.view_perspective='CAMERA'
        area.spaces.active.overlay.show_overlays=False
        area.spaces.active.shading.color_type='MATERIAL'
if 'draft' in args:
    S.cycles.samples=7
    render('draft',cam.location.copy(),(0,-.13,.689),56,880,550)
else:
    B.ops.wm.save_as_mainfile(filepath=str(out/'Vesper48.blend'))
    render('Front',cam.location.copy(),(0,-.13,.689),56)
    render('Rear',(5.33,6.39,2.42),(0,.15,.69),55)
    render('Profile',(-8,0,1.37),(0,0,.69),51,1440,720)
    for node in main.objects:
        if 'open_degrees' in node:
            node.rotation_euler[2 if 'Door' in node.name else 0]=math.radians(node['open_degrees'])
    render('Open',(-6.4,-4.9,4.92),(0,0,.78),51)
    for node in main.objects:
        if 'open_degrees' in node and not node.name.startswith('Left_Front'):node.rotation_euler=(0,0,0)
    render('Cabin',(-.82,.104,1.253),(-.215,-.502,.816),24,1280,800)
