import bpy as B, bmesh, math, sys, json
import numpy as np
from pathlib import Path
from mathutils import Vector, Matrix
from math import sin,cos,pi,atan2,hypot
base=Path(__file__).resolve().parent
catalog=json.loads((base/'catalog.json').read_text('utf8'))
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
wear=float(next((a[5:] for a in args if a.startswith('wear=')),'.56'))
tint=next((a[5:] for a in args if a.startswith('tint=')),'')
assert 0<=wear<=1
C=B.context
C.preferences.filepaths.save_version=0
colors=dict(ink='19212a',dark='333c44',metal='647583',steel='adbbc0',silver='d5dddf',white='f4f1de',red='cc3829',berry='912932',amber='ffab21',orange='ed5c16',green='008661',teal='14767a',blue='1663aa',denim='1f3853',glass='76bccc',wood='ac6a39',stone='9a9993',paper='e7dec7',gold='c09551',black='0c1218',rubber='21232a',aqua='43fbda',hot='ff3123',lit='ffdc91',ice='b8efff',sunset='ef8854',stage='586976',rust='753d25',leaf='53794e')
def setup():
    global S,mats
    B.ops.wm.read_factory_settings(use_empty=True)
    S=C.scene;S.render.engine='CYCLES'
    S.cycles.samples=5;S.cycles.max_bounces=3;S.cycles.use_denoising=True
    S.render.use_persistent_data=True
    S.render.resolution_percentage=100
    S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast'
    prefs=C.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type='OPTIX'
        prefs.get_devices_for_type('OPTIX')
        for dev in prefs.devices:dev.use=dev.type=='OPTIX'
        if any(d.use for d in prefs.devices):S.cycles.device='GPU'
    except Exception:pass
    mats={}
def rgb(h):return tuple((int(h[i:i+2],16)/255)**2.2 for i in (0,2,4))
def material(k):
    if k in mats:return mats[k]
    m=B.data.materials.new(k);m.use_nodes=True
    nt=m.node_tree;bs=nt.nodes.get('Principled BSDF').inputs
    color=rgb(tint if tint and k in ['teal','denim','berry'] else colors[k])
    bs['Base Color'].default_value=(*color,1);m.diffuse_color=(*color,1)
    bs['Metallic'].default_value=.73 if k in ['steel','silver','metal','gold'] else .25 if k in ['ink','dark','teal','berry','denim','red'] else .03
    bs['Roughness'].default_value=.24 if k in ['silver','glass','gold'] else .465
    if k=='glass':
        bs['Alpha'].default_value=.31;bs['Metallic'].default_value=.4
    if k in ['aqua','lit','hot','ice']:
        bs['Emission Color'].default_value=(*color,1);bs['Emission Strength'].default_value=2.7
    if k in ['metal','steel','stone','wood','berry','teal','denim','red','ink','orange','green','amber','dark','rust']:
        rng=np.random.default_rng(101+idx+len(k));n=256
        y,x=np.mgrid[:n,:n]/n
        fine=rng.normal(0,1,(n,n))
        cloud=sum(np.sin((x*u+y*v)*2*pi+rng.random()*7) for u,v in [(2,5),(1,2),(5,2),(3,-7),(6,-1),(13,27)])
        grain=.965+.046*fine+wear*.072*cloud
        if k=='wood':grain+=.154*np.sin(187*y+2*cloud*.37)
        if k=='stone':grain+=fine*.119
        image=np.maximum(grain[:,:,None],0)*color
        if k not in ['stone','wood'] and wear>0:
            score=cloud+fine*.771
            image[score>5.73-2.55*wear]=rgb('875338')
            image[score>6.25-2.55*wear]=rgb('a79173')
            for _ in range(int(92*wear)):
                a,b=rng.integers(0,n,2);t=np.arange(rng.integers(2,13))
                image[(b+t)%n,(a+(t*rng.normal()).astype(int))%n]=rgb('a7a9a6')
        im=B.data.images.new(k+'_finish',n,n,alpha=False)
        arr=np.ones((n,n,4),np.float32);arr[:,:,:3]=np.clip(image,0,1)**(1/2.2)
        im.pixels.foreach_set(arr.ravel());im.update();im.pack()
        tex=nt.nodes.new('ShaderNodeTexImage');tex.image=im;tex.location=(-520,211)
        nt.links.new(tex.outputs['Color'],bs['Base Color'])
    mats[k]=m;return m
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

def group(tag,p=(0,0,0)):
    global root
    root=None;root=pivot(tag,p)
    root.empty_display_size=.064
    root['module']=tag
def box(m,x,y,z,w,d,h,b=.009,a=0,tilt=0):
    x0,y0,z0=w/2,d/2,h/2
    o=geo(m,[(i*x0,j*y0,k*z0) for k in (-1,1) for j in (-1,1) for i in (-1,1)],[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(0,4,6,2),(3,2,6,7)],material(m),min(b,w*.44,d*.44,h*.44))
    o.location=(x,y,z);o.rotation_euler=(tilt,a,0)
    return o
def cyl(m,x,y,z,r,h,axis='Z',n=0,r2=None,b=.003):
    bm=bmesh.new()
    bmesh.ops.create_cone(bm,cap_ends=True,segments=n or [36,16,8][level],radius1=r,radius2=r if r2 is None else r2,depth=h)
    data=B.data.meshes.new(m);bm.to_mesh(data);bm.free()
    o=link(m,data);o.location=(x,y,z);o.rotation_euler={'X':(0,pi/2,0),'Y':(pi/2,0,0),'Z':(0,0,0)}[axis]
    for f in data.polygons:f.use_smooth=len(f.vertices)==4 and n not in (3,4,5,6,8)
    return finish(o,material(m),min(b,r*.22,h*.21))
def rod(m,p,q,r,n=0):
    v=Vector(q)-Vector(p)
    o=cyl(m,*((Vector(q)+Vector(p))*.5),r,v.length,n=n,b=0)
    o.rotation_euler=v.to_track_quat('Z','Y').to_euler()
    return o
def stroke(m,points,r,n=0):
    for a,b in zip(points,points[1:]):rod(m,a,b,r,n)
def face(m,pts,y,d=.013):
    n=len(pts)
    if sum(x*w-z*u for (x,z),(u,w) in zip(pts,pts[1:]+pts[:1]))<0:pts=pts[::-1]
    vs=[(x,t,z) for t in (y-d/2,y+d/2) for x,z in pts]
    fs=[tuple(range(n)),tuple(reversed(range(n,2*n)))]+[((j+1)%n,j,j+n,(j+1)%n+n) for j in range(n)]
    return geo('Panel',vs,fs,material(m),.001)
def text(s,x,y,z,h,m='white',a=0):
    if level==2 and idx not in [3,5,6,8,9]:return
    data=B.data.curves.new('Type','FONT');data.size=h;data.body=s;data.align_x='CENTER';data.align_y='CENTER';data.extrude=.001;data.resolution_u=4 if hi else 2
    data.materials.append(material(m))
    obj=link('Type',data);obj.location=(x,y,z);obj.rotation_euler=(pi/2,a,0)
    return obj
def bolt(x,y,z,r=.013):
    if hi:cyl('silver',x,y,z,r,.014,'Y',6)
def pole(h,x=0,r=.051,m='metal',y=0):
    cyl(m,x,y,h/2,r,h,r2=r*.82)
    cyl('dark',x,y,.061,r*1.78,.122)
    if level<2:
        cyl('steel',x,y,.163,r*1.23,.107)
        box('steel',x,y,.018,r*4,r*4,.036)
        if hi:
            for s in (-1,1):
                for t in (-1,1):cyl('ink',x+r*s*1.52,y+r*t*1.52,.043,r*.153,.022,n=6)
def proxy(x,y,z,w,d,h):
    hull.append((x,y,z,w,d,h))
def post(h,r=.051,x=0,y=0,m='metal'):
    pole(h,x,r,m,y);proxy(x,y,h/2,2*r,2*r,h)
def signal():
    if idx==4:
        cabinet()
        return
    group('Post')
    if idx==1:
        post(3.12,.075)
        for k in [.42,.78,1.14]:cyl('amber',0,0,k,.076,.178)
        group('Housing',(0,0,2.53))
        box('amber',0,-.181,2.586,.568,.281,1.496,.064)
        box('ink',0,-.337,2.586,.505,.074,1.431,.036)
        proxy(0,-.19,2.586,.568,.38,1.496)
        for j,m in enumerate(['hot','amber','green']):
            z=3.04-j*.454
            group(['Red','Amber','Green'][j],(0,-.387,z))
            cyl('black',0,-.388,z,.205,.112,'Y')
            cyl(m,0,-.449,z,.164,.031,'Y')
            if j: cyl('glass',0,-.47,z,.163,.01,'Y')
            if level<2:
                n=15 if hi else 7
                for k in range(n):
                    a=.147+(pi-.294)*(k+.5)/n
                    box('ink',.193*cos(a),-.505,z+.193*sin(a),.016,.217,.195*(pi-.23)/n,.002,-a)
            if hi:
                for i in [-1,1]:bolt(i*.224,-.379,z+.174,.009)
    elif idx in [2,3]:
        post(2.742)
        group('Case',(0,-.17,2.441))
        box('amber',0,-.163,2.441,.694,.266,.746,.049)
        box('ink',0,-.303,2.441,.616,.044,.662,.034)
        box('dark',0,-.392,2.803,.721,.352,.039)
        proxy(0,-.212,2.44,.697,.344,.758)
        group('Display',(0,-.337,2.44))
        if idx==3:
            for x,segments in [(-.141,'bc'),(.132,'abdeg')]:
                for c in segments:
                    a,b={'a':(0,1),'b':(1,.5),'c':(1,-.5),'d':(0,-1),'e':(-1,-.5),'g':(0,0)}[c]
                    box('hot',x+a*.095,-.34,2.44+.211*b,.19 if not a else .039,.021,.039 if not a else .186)
        else:
            cyl('aqua',.035,-.347,2.658,.053,.024,'Y')
            for line in [[(.026,2.58),(-.025,2.413),(.083,2.334),(.135,2.209)],[(-.013,2.418),(-.084,2.298),(-.188,2.235)],[(-.157,2.456),(-.097,2.569),(.015,2.571),(.098,2.481),(.193,2.447)]]:
                stroke('aqua',[(x,-.349,z) for x,z in line],.026,8)
            group('Button',(0,-.071,1.09));box('amber',0,-.076,1.09,.168,.104,.313,.028)
            cyl('steel',0,-.139,1.052,.049,.039,'Y')
            text('WAIT',0,-.133,1.185,.039,'ink')
def sign():
    group('Support')
    z=2.631
    if idx==9:
        for x in [-3.428,3.428]:post(5.826,.127,x)
        rod('metal',(-3.478,0,5.737),(3.478,0,5.737),.127)
        group('Panel',(0,0,5.716))
        box('steel',0,-.137,5.71,5.997,.155,1.649,.071)
        box('green',0,-.227,5.71,5.9,.041,1.56,.062)
        box('white',0,-.26,5.704,.023,.018,1.463)
        for x,t in [(-1.49,'Harbor'),(1.49,'North City')]:
            text(t,x,-.259,5.893,.431)
            text('EXIT  08' if x<0 else 'ROUTE  12',x,-.258,6.266,.148)
            stroke('white',[(x-.14,-.27,5.388),(x,-.27,5.213),(x+.14,-.27,5.388)],.032,6)
            rod('white',(x,-.27,5.23),(x,-.27,5.529),.032,6)
        proxy(0,-.118,5.717,6.79,.316,1.649)
        return
    post(2.751,.044)
    group('Board',(0,-.076,z))
    if idx in [5,6,7]:
        sides=8 if idx==6 else [64,32,16][level]
        for y,r,m in [(-.066,.441,'steel'),(-.089,.427,'white'),(-.111,.401,'red')]:
            o=cyl(m,0,y,z,r,.023,'Y',sides)
            if idx==6:o.rotation_euler=(pi/2,pi/8,0)
        if idx==5:
            cyl('white',0,-.129,z,.322,.017,'Y',sides)
            text('50',0,-.143,z,.367,'ink')
        elif idx==6:text('STOP',0,-.129,z,.241)
        else:box('white',0,-.13,z,.579,.024,.137)
        proxy(0,-.089,z,.848,.112,.858)
    elif idx==8:
        for s in [-1,1]:
            z=2.287 if s==1 else 2.741
            shape=[(-.689,-.175),(.519,-.175),(.72,0),(.519,.175),(-.689,.175)]
            for k,y,m in [(1,-.078,'white'),(.944,-.099,'blue' if s==1 else 'green')]:
                face(m,[(x*s*k,z+q*k) for x,q in shape],y,.022)
            text('Downtown' if s==1 else 'West Pier',-.059*s,-.115,z,.154)
            proxy(0,-.079,z,1.42,.095,.35)
    else:
        box('ink',0,-.086,z,.836,.062,.836,.021,pi/4)
        box('amber',0,-.124,z,.771,.024,.771,.012,pi/4)
        cyl('ink',-.038,-.147,z+.251,.059,.013,'Y')
        for pts in [[(-.095,.067),(-.237,-.206)],[(-.185,.031),(-.039,-.048),(.014,-.205)],[(-.201,.027),(-.092,.174),(.046,.075)], [(-.22,.181),(.236,-.163)]]:
            stroke('ink',[(x,-.154,z+q) for x,q in pts],.024,7)
        face('ink',[(.037,z-.215),(.184,z-.084),(.302,z-.215)],-.148)
        proxy(0,-.075,z,.944,.111,.963)
    if idx in [5,6,7,10]:
        for q in [-.337,.337]:bolt(0,-.142,z+q,.012)
def lights():
    group('Shaft')
    old=idx==14
    h=[4.84,6.17,8.52,2.957][idx-11]
    post(h,.078 if old else .097,m='ink' if old else 'metal')
    if old:
        for z,r,d in [(.256,.181,.312),(.49,.142,.163),(.688,.11,.301),(2.58,.117,.138),(2.778,.153,.126),(2.931,.229,.121)]:
            cyl('ink',0,0,z,r,d,n=8)
            if level<2:cyl('gold',0,0,z+d*.47,r*1.03,.02,n=8)
        group('Lantern',(0,0,h))
        cyl('lit',0,0,3.294,.219,.627,n=6,r2=.325)
        for j in range(6):
            a=2*pi*j/6
            rod('ink',(.214*cos(a),.214*sin(a),2.976),(.328*cos(a),.328*sin(a),3.613),.023,8)
        cyl('ink',0,0,3.642,.414,.091,n=6)
        cyl('ink',0,0,3.79,.408,.229,n=6,r2=.069)
        cyl('gold',0,0,3.957,.052,.138)
        proxy(0,0,3.413,.621,.621,1.038)
    else:
        cyl('ink',0,0,h-.186,.102,.283)
        for s in ([-1,1] if idx==12 else [1]):
            a=[1.267,1.78,3.12][idx-11]
            group('Arm'+str(s),(0,0,h-.24))
            stroke('metal',[(0,0,h-.38),(.286*a*s,0,h+.131),(.694*a*s,0,h+.319),(a*s,0,h+.319)],.06)
            if idx==13:rod('steel',(0,0,h-1.103),(s*a*.683,0,h+.266),.035)
            proxy(a*s*.5,0,h,.99*a,.12,.49)
            group('Lamp'+str(s),(s*a,0,h+.297))
            box('ink',a*s,0,h+.314,.975,.475,.196,.084)
            box('steel',a*s,0,h+.392,.803,.41,.082,.032)
            box('ice',a*s,0,h+.211,.784,.349,.076,.029)
            if level<2:
                for k in range(9):box('dark',a*s+(k-4)*.077,0,h+.433,.027,.35,.037,.007)
            proxy(a*s,0,h+.30,.975,.475,.261)
def cabinet():
    group('Base')
    w,d,h={4:(.879,.617,1.402),34:(1.971,1.244,1.476),35:(1.162,.584,1.883)}[idx]
    shell={4:'metal',34:'teal',35:'steel'}[idx]
    box('stone',0,0,.092,w+.168,d+.15,.184,.019)
    box(shell,0,0,h*.5+.153,w,d,h,.035)
    box('ink',0,0,h+.17,w+.029,d+.041,.052)
    box(shell,0,0,h+.222,w+.108,d+.109,.071,.017)
    proxy(0,0,(h+.242)/2,w,d,h+.242)
    y=-d*.5
    for s in [-1,1]:
        x=s*w*.248
        group('Door'+str(s),(s*w*.49,y,.18))
        box('ink',x,y-.013,.16+h*.5,w*.481,.039,h*.941)
        box(shell,x,y-.04,.16+h*.5,w*.462,.044,h*.921)
        box('black',s*.069,y-.074,h*.57,.036,.027,.185)
        if level<2:
            for j in range(6):
                box('dark',x,y-.066,.322+j*.034,w*.366,.022,.013)
                if idx==34:box('dark',x,y-.066,h-.033-j*.034,w*.366,.022,.014)
        for z in [.371,h-.018]:bolt(s*w*.449,y-.061,z)
    group('Badge',(-w*.25,y,h*.759))
    box('amber',-w*.246,y-.07,h*.76,.237,.019,.144)
    text('U  /  '+str(idx),-w*.246,y-.083,h*.759,.047,'ink')
    if idx==34 and level<2:
        for x in [-1,1]:
            for j in range(14):box('teal',x*1.046,(j-6.5)*.071,.927,.174,.029,1.123)
def bench(y=0):
    group('Feet')
    for x in [-.726,.726]:
        box('ink',x,y,.246,.087,.333,.458)
        box('ink',x,y,.041,.187,.447,.082)
        box('ink',x,y+.19,.674,.075,.066,.549,.009,tilt=-.097)
        proxy(x,y,.21,.132,.363,.415)
        if level<2:
            stroke('ink',[(x,y-.191,.436),(x,y-.191,.657),(x,y+.128,.657),(x,y+.177,.519)],.024,8)
    group('Seat',(0,y,.429))
    for k in range(5):box('wood',0,y-.202+k*.101,.459,1.869,.088,.057,.01)
    group('Back',(0,y+.2,.503))
    for k in range(3):
        box('wood',0,y+.134+k*.012,.646+.107*k,1.866,.06,.093,.013,tilt=-.111)
        for x in [-.726,.726]:bolt(x,y+.104+k*.012,.647+.107*k,.009)
    proxy(0,y,.439,1.869,.508,.099)
    proxy(0,y+.164,.741,1.869,.084,.393)
def public():
    if idx==15:
        group('Barrel')
        cyl('red',0,0,.44,.164,.827)
        for z in [.067,.184,.727,.811]:cyl('red',0,0,z,.216,.058)
        if hi:
            for j in range(8):
                a=j*pi/4
                cyl('dark',.187*cos(a),.187*sin(a),.764,.018,.041,n=6)
        group('Crown',(0,0,.831))
        cyl('red',0,0,.885,.19,.126,r2=.114)
        cyl('red',0,0,.953,.112,.043)
        cyl('gold',0,0,1.003,.054,.067,n=5)
        for s in [-1,1]:
            group('Cap'+str(s),(s*.193,0,.587))
            cyl('red',s*.204,0,.587,.097,.204,'X')
            cyl('dark',s*.289,0,.587,.116,.059,'X')
            cyl('gold',s*.335,0,.587,.048,.046,'X',6)
            if level<2:
                stroke('metal',[(s*.279,0,.488),(s*.248,-.066,.317),(s*.151,-.139,.336),(s*.101,-.133,.453)],.009,6)
        group('Outlet',(0,-.16,.44))
        cyl('red',0,-.176,.44,.124,.181,'Y')
        cyl('gold',0,-.273,.44,.132,.058,'Y')
        cyl('red',0,-.319,.44,.067,.063,'Y',6)
        proxy(0,0,.517,.337,.34,1.031);proxy(0,0,.584,.704,.206,.207);proxy(0,-.231,.438,.241,.207,.238)
    if idx==16:
        group('Base')
        pole(.794,0,.091,'ink')
        box('teal',0,0,1.085,.726,.49,.912,.071)
        cyl('teal',0,0,1.514,.249,.729,'X',b=.023)
        group('Flap',(0,-.251,1.484))
        box('dark',0,-.249,1.449,.587,.038,.137)
        box('black',0,-.273,1.448,.485,.022,.058)
        box('silver',0,-.308,1.507,.559,.121,.029)
        group('Door',(0,-.263,.761))
        box('ink',0,-.248,.991,.611,.029,.462)
        box('teal',0,-.273,.991,.585,.039,.429)
        box('white',0,-.298,1.104,.315,.013,.145)
        text('POST',0,-.311,1.104,.099,'teal')
        cyl('gold',0,-.305,.884,.027,.031,'Y')
        proxy(0,0,.349,.18,.18,.698);proxy(0,0,1.17,.732,.506,1.13)
    if idx==17:
        group('Booth')
        box('dark',0,0,.075,1.242,1.26,.15)
        for x in [-.537,.537]:
            for y in [-.534,.534]:box('berry',x,y,1.209,.109,.112,2.368)
            for z in [.249,1.084,2.123]:box('berry',x,0,z,.087,1.059,.099)
            proxy(x,0,1.176,.102,1.178,2.35)
        box('berry',0,.54,1.178,1.108,.088,2.313)
        box('berry',0,0,2.318,1.252,1.271,.377,.052)
        box('lit',0,-.637,2.312,1.019,.03,.205)
        text('T E L E P H O N E',0,-.66,2.313,.094,'berry')
        proxy(0,.543,1.164,1.098,.092,2.306);proxy(0,0,.071,1.251,1.267,.142);proxy(0,0,2.325,1.246,1.26,.375)
        for s in [-1,1]:
            group('Window'+str(s),(s*.539,0,1.182))
            box('glass',s*.539,0,1.182,.028,1.022,1.939)
            if level<2:
                for y in [-.179,.179]:box('berry',s*.542,y,1.188,.056,.038,1.917)
                for z in [.656,1.609]:box('berry',s*.542,0,z,.063,1.018,.04)
        group('Phone',(0,.461,1.25))
        box('dark',0,.34,1.277,.522,.279,.677,.034)
        box('ice',.061,.192,1.468,.284,.021,.115)
        stroke('black',[(-.174,.14,1.085),(-.174,.098,1.188),(-.174,.098,1.358),(-.174,.146,1.468)],.038)
        for z in [1.085,1.468]:cyl('black',-.174,.109,z,.068,.118,'Y')
        if level<2:
            for i in range(12):box('silver',.009+i%3*.066,.189,1.316-i//3*.067,.055,.039,.051)
        box('steel',0,.305,.864,1.028,.428,.074)
    if idx==18:
        group('Column')
        post(2.855,.056)
        group('Stop',(0,0,2.679))
        cyl('teal',0,-.083,2.648,.413,.113,'Y')
        cyl('white',0,-.146,2.648,.358,.027,'Y')
        text('BUS',0,-.169,2.706,.223,'teal')
        text('NORTH QUAY',0,-.169,2.516,.068,'ink')
        group('Timetable',(0,-.083,1.576))
        box('teal',0,-.086,1.576,.522,.105,.916,.046)
        box('paper',0,-.144,1.569,.451,.019,.845)
        for j in range(3):
            box(['red','teal','blue'][j],-.115,-.159,1.843-j*.182,.18,.018,.104)
            text(['12','68','91'][j],-.115,-.174,1.843-j*.182,.075)
            if hi:
                for v in range(3):box('ink',.095,-.165,1.875-j*.182-v*.031,.164,.011,.008)
        text('06 - 23',0,-.166,1.268,.071,'ink')
        proxy(0,-.1,1.582,.51,.124,.914);proxy(0,-.103,2.66,.774,.11,.775)
    if idx==19:
        group('Structure')
        for x in [-1.97,1.97]:
            for y in [-.674,.702]:box('denim',x,y,1.293,.116,.117,2.586,.017)
            proxy(x,0,1.28,.133,1.458,2.56)
        for z in [.222,2.246]:box('denim',0,.701,z,3.999,.113,.125)
        group('Canopy',(0,0,2.471))
        box('denim',0,0,2.481,4.417,1.991,.183,.046)
        box('teal',0,-.948,2.489,4.41,.168,.169)
        box('ice',0,-.346,2.381,3.244,.075,.054)
        text('NORTH QUAY   /   12    68    91',0,-1.046,2.494,.119)
        for j in range(3):
            x=(j-1)*1.29
            group('RearGlass'+str(j),(x,.69,.24))
            box('glass',x,.69,1.248,1.277,.047,2.032)
            box('white',x,.658,1.264,1.266,.014,.047)
        for s in [-1,1]:
            group('Side'+str(s),(s*1.968,0,.173))
            box('glass',1.968*s,0,1.272,.045,1.271,2.123)
            box('teal',1.978*s,0,1.254,.055,1.272,.08)
        proxy(0,.685,1.204,3.933,.086,2.173);proxy(0,0,2.493,4.411,1.998,.187)
        bench(.169)
    if idx==20:bench()
def waste():
    if idx in [21,22]:
        m='teal' if idx==21 else 'blue'
        group('Bin')
        if idx==21:
            cyl('ink',0,0,.516,.313,.943)
            for z in [.091,.879]:cyl('metal',0,0,z,.383,.109)
            for i in range([24,16,10][level]):
                t=2*pi*i/[24,16,10][level]
                o=box('wood',.337*cos(t),.337*sin(t),.486,.042,.071,.79)
                o.rotation_euler.z=t
            group('Lid',(0,.315,.926))
            cyl(m,0,0,1.005,.421,.155,r2=.354)
            cyl('black',0,0,1.089,.212,.019)
            proxy(0,0,.531,.727,.727,1.066)
        else:
            box(m,0,0,.575,.697,.729,.932,.064)
            for s in [-1,1]:
                cyl('rubber',s*.339,.269,.138,.134,.084,'X')
                cyl('silver',s*.385,.269,.138,.053,.024,'X')
            box('white',0,-.371,.637,.476,.016,.302)
            text('RECYCLE',0,-.382,.681,.078,'blue')
            text('02    PLASTIC',0,-.382,.564,.05,'blue')
            group('Lid',(0,.35,1.04))
            box('green',0,0,1.057,.766,.812,.113,.036)
            box('ink',0,-.049,1.113,.434,.136,.017)
            rod('ink',(-.33,.416,1.017),(.33,.416,1.017),.029)
            proxy(0,0,.571,.709,.735,1.085)
    if idx==23:
        group('Container')
        box('teal',0,0,.886,1.946,1.113,1.216,.074)
        box('dark',0,0,1.447,2.052,1.187,.106)
        for x in [-.812,-.42,.42,.812]:box('teal',x,-.576,.882,.066,.076,1.028)
        for x in [-.824,.824]:
            for y in [-.399,.399]:
                cyl('rubber',x,y,.137,.129,.101,'X')
                box('steel',x,y,.239,.115,.088,.209)
        box('white',0,-.566,.973,.623,.031,.312)
        text('CITY  /  23',0,-.59,.975,.096,'ink')
        for s in [-1,1]:
            group('Cover'+str(s),(s*.514,.539,1.51))
            box('ink',s*.514,0,1.543,1.011,1.266,.146,.041)
            if level<2:
                for j in range(6):box('dark',s*(.116+j*.151),0,1.627,.06,1.113,.065)
        proxy(0,0,.821,2.035,1.192,1.614)
    if idx==24:
        for j,(x,y,r) in enumerate([(-.224,.056,.293),(.277,.079,.234),(.033,-.285,.186)]):
            group('Sack'+str(j),(x,y,0))
            n=[32,16,8][level]
            rows=[(.026,.603),(.22,.914),(.72,1), (1.31,.888),(1.67,.618),(1.99,.153),(2.15,.096),(2.338,.35)]
            vs=[]
            for k,(h,w) in enumerate(rows):
                for i in range(n):
                    a=2*pi*i/n
                    rho=r*w*(1+.065*sin(7*a+.24*k)+.036*cos(13*a-.41*k))
                    vs.append((x+rho*cos(a)+r*h*.052,y+rho*sin(a),r*h))
            fs=[(j0*n+i,j0*n+(i+1)%n,(j0+1)*n+(i+1)%n,(j0+1)*n+i) for j0 in range(len(rows)-1) for i in range(n)]
            fs.extend([tuple(range(n))[::-1],tuple(range(7*n,8*n))])
            geo('Sack',vs,fs,material('black' if j!=1 else 'dark'),0,True)
            cyl('amber',x+r*.103,y,r*2.074,r*.144,r*.129)
            proxy(x,y,r,1.69*r,1.69*r,2*r)
    if idx==25:
        group('Rim')
        cyl('dark',0,0,.032,.437,.064)
        group('Cover',(0,0,.066))
        cyl('metal',0,0,.069,.384,.031)
        cyl('ink',0,0,.086,.352,.012)
        cyl('metal',0,0,.096,.327,.012)
        for r in [.159,.261]:
            for j in range([24,14,7][level]):
                a=j*2*pi/[24,14,7][level]
                o=box('dark',r*cos(a),r*sin(a),.106,.068,.025,.014,.005);o.rotation_euler.z=a+.48
        cyl('ink',0,0,.107,.103,.018)
        cyl('gold',0,0,.118,.083,.011,n=6)
        proxy(0,0,.054,.814,.814,.108)
    if idx==26:
        group('Rim')
        box('rust',0,0,.037,1.208,.607,.074,.016)
        box('black',0,0,.076,1.132,.536,.012)
        group('Grate')
        for x in np.linspace(-.531,.531,17 if level<2 else 9):box('metal',x,0,.097,.036,.547,.041,.004)
        for y in [-.268,0,.268]:box('dark',0,y,.113,1.139,.039,.037)
        proxy(0,0,.067,1.207,.611,.134)
def safety():
    if idx==27:
        group('Supports')
        for x in [-1.53,0,1.53]:
            box('steel',x,.103,.442,.094,.143,.885)
            box('dark',x,.103,.022,.251,.24,.044)
            proxy(x,.093,.403,.12,.13,.806)
        group('Rail',(0,0,.719))
        for s in [-1,1]:
            for t in [-1,1]:
                box('steel',0,-.043,.716+s*.102+t*.045,3.975,.031,.135,.008,tilt=t*.604)
            box('silver',0,-.092,.716+s*.102,3.99,.034,.041)
        for x in [-1.53,0,1.53]:
            for z in [.621,.817]:bolt(x,-.111,z,.021)
        for x in [-1.812,1.812]:box('amber',x,-.128,.726,.082,.04,.264)
        proxy(0,0,.73,3.99,.13,.409)
    if idx==28:
        group('Block')
        section=[(-.361,0),(-.361,.153),(-.164,.411),(-.109,.967),(.109,.967),(.164,.411),(.361,.153),(.361,0)]
        vs=[(x,y,z) for x in [-1.54,1.54] for y,z in section]
        geo('Jersey',vs,[tuple(range(8)),tuple(reversed(range(8,16)))]+[(i,(i+8),(i+1)%8+8,(i+1)%8) for i in range(8)],material('stone'),.016)
        group('Chevron',(0,-.148,.684))
        for s in [-1,1]:
            box('amber',0,s*.156,.662,2.798,.049,.336,.006,tilt=s*.09)
            for j in range(9):
                box('black',(j-4)*.297,s*.189,.667,.132,.027,.348,.004,.391)
        for x in [-1.421,1.421]:box('red',x,0,.978,.076,.164,.063)
        proxy(0,0,.207,3.08,.654,.415);proxy(0,0,.65,3.08,.319,.639)
    if idx==29:
        group('Stem')
        cyl('amber',0,0,.498,.104,.981)
        cyl('ink',0,0,.053,.183,.106)
        for j in range(6):
            a=j*pi/3;bolt(.139*cos(a),.139*sin(a),.106,.014)
        group('Sleeve',(0,0,.733))
        for z in [.36,.568,.776]:cyl('black',0,0,z,.106,.103)
        cyl('white',0,0,.887,.107,.057)
        cyl('ink',0,0,.984,.11,.077,r2=.081)
        proxy(0,0,.511,.218,.218,1.022)
    if idx==30:
        group('Foot')
        box('rubber',0,0,.037,.535,.535,.074,.035)
        cyl('dark',0,0,.078,.249,.049)
        group('Cone',(0,0,.094))
        cyl('orange',0,0,.442,.216,.701,r2=.041)
        for z in [.381,.607]:
            r=.216-(z-.091)*.25
            cyl('white',0,0,z,r+.017,.114,r2=r-.011)
        cyl('ink',0,0,.796,.029,.008)
        proxy(0,0,.042,.537,.537,.084)
        for j in range(3):proxy(0,0,.201+j*.239,.387-.114*j,.387-.114*j,.239)
    if idx==31:
        group('Legs')
        for x in [-.751,.751]:
            for s in [-1,1]:
                box('steel',x,s*.182,.519,.086,.064,1.067,.009,tilt=s*.351)
                box('rubber',x,s*.346,.054,.131,.135,.098)
            proxy(x,0,.501,.101,.449,.999)
        group('Striped panel',(0,0,.833))
        for z in [.467,.872]:
            box('white',0,-.149,z,2.046,.112,.267,.012)
            for j in range(7):box('orange',(j-3)*.281,-.21,z,.144,.021,.258,.003,.418)
        for x in [-.751,.751]:
            cyl('ink',x,0,1.069,.096,.13,'Y')
            cyl('lit',x,-.071,1.069,.073,.031,'Y')
        proxy(0,-.144,.689,2.052,.128,.719)
    if idx==32:
        group('Frame')
        for x in [-1.479,1.479]:
            post(2.141,.051,x)
            cyl('steel',x,0,2.139,.062,.07,r2=.044)
        for z in [.136,2.031]:rod('steel',(-1.478,0,z),(1.478,0,z),.041)
        group('Mesh',(0,0,1.113))
        step=[.145,.238,.458][level]
        for sign in [-1,1]:
            for j in range(1,math.ceil(4.829/step)):
                b=j*step
                l=max(0,b-1.898);r=min(2.946,b)
                if r-l>.028:
                    rod('metal',((l-1.473)*sign,.008*sign,.136+b-l),((r-1.473)*sign,.008*sign,.136+b-r),.008,5 if hi else 3)
        proxy(0,0,1.091,2.971,.055,1.937)
def utility():
    if idx in [34,35]:cabinet();return
    group('Mast')
    if idx==33:
        post(7.78,.151,m='wood')
        for z in [.412,.87,1.328]:cyl('amber',0,0,z,.155,.198)
        for z in [4.337,5.798,6.643,7.245]:cyl('metal',0,0,z,.163,.122)
        group('Crossbar',(0,0,7.21))
        for z in [6.271,7.287]:
            box('wood',0,-.149,z,3.439,.191,.173)
            proxy(0,-.145,z,3.439,.191,.177)
            for s in [-1,1]:
                rod('steel',(0,-.141,z-.644),(s*1.142,-.146,z),.043)
                for x in [.83,1.511]:
                    cyl('ink',s*x,-.147,z+.245,.046,.378)
                    for i in range(4 if hi else 2):cyl('teal',s*x,-.147,z+.183+.061*i,.105,.054,r2=.078)
        group('Drum',(.394,-.198,4.92))
        cyl('steel',.403,-.177,4.995,.299,1.012)
        for z in [4.525,5.484]:cyl('ink',.403,-.177,z,.327,.064)
        for x in [.221,.455,.618]:
            cyl('dark',x,-.161,5.603,.056,.205)
            if level<2:stroke('ink',[(x,-.155,5.707),(x+.075,-.169,5.858),(x+.402,-.165,5.711),(.833,-.152,6.229)],.016,6)
        proxy(.397,-.166,4.998,.598,.591,1.084)
    else:
        post(5.456,.124)
        for s in [-1,1]:
            rod('steel',(0,0,3.48),(s*.846,0,0),.061)
            box('dark',s*.846,0,.076,.35,.371,.152)
        for i in range(3):
            a=i*2*pi/3
            x,y=.64*sin(a),-.64*cos(a)
            group('Panel'+str(i),(x,y,4.283))
            for z in [3.66,4.993]:rod('dark',(0,0,z),(x,y,z),.048)
            o=box('white',x,y,4.344,.459,.194,1.918,.061)
            o.rotation_euler.z=a
            o=box('metal',x+.101*sin(a),y-.101*cos(a),3.564,.294,.037,.125)
            o.rotation_euler.z=a
            proxy(x,y,4.33,.435,.35,1.925)
        group('Dish',(0,-.29,2.572))
        rod('dark',(0,0,2.533),(0,-.341,2.533),.103)
        cyl('steel',0,-.356,2.543,.256,.294,'Y',r2=.59)
        cyl('white',0,-.509,2.543,.547,.059,'Y')
        cyl('teal',0,-.547,2.543,.112,.046,'Y')
        cyl('hot',0,0,5.575,.101,.256)
        proxy(0,-.398,2.537,1.012,.349,1.013)
def shops():
    if idx==37:
        group('Cabinet')
        box('ink',0,0,.127,1.286,.837,.232)
        box('berry',0,0,1.127,1.373,.912,1.954,.057)
        proxy(0,0,1.054,1.372,.918,2.108)
        group('Face',(-.63,-.461,1.154))
        box('ink',-.161,-.469,1.327,.902,.063,1.109)
        for k in range(3):
            z=.958+k*.336
            box('silver',-.155,-.533,z-.133,.855,.129,.055)
            box('ice',-.155,-.603,z-.138,.809,.019,.013)
            for i in range(6):
                x=-.492+i*.134
                cyl(['red','teal','amber','blue','green','white'][(i+k)%6],x,-.529,z,.052,.199)
                if level<2:
                    cyl('silver',x,-.529,z+.102,.052,.014)
                    cyl('white',x,-.529,z-.013,.053,.026)
        box('glass',-.16,-.609,1.327,.864,.012,1.087)
        box('black',-.11,-.479,.464,.814,.059,.283)
        box('dark',-.11,-.514,.478,.752,.031,.211)
        text('C O L D    /    3 7',0,-.467,1.984,.101)
        group('Console',(.462,-.46,1.314))
        box('dark',.464,-.479,1.313,.293,.078,.78)
        box('aqua',.464,-.525,1.54,.226,.031,.121)
        for i in range(12):box('silver',.398+.066*(i%3),-.529,1.379-.069*(i//3),.049,.032,.051)
        box('ink',.462,-.526,1.026,.214,.024,.069)
    if idx==38:
        group('Safe')
        box('denim',0,0,.932,.972,.829,1.859,.052)
        box('ink',0,-.441,.521,.882,.091,.881)
        box('metal',0,-.492,.537,.759,.036,.739)
        for z in [.261,.389]:bolt(.331,-.516,z)
        group('Console',(0,-.426,1.339))
        box('teal',0,-.429,1.815,1.017,.302,.337,.029)
        text('A T M',0,-.591,1.813,.186,'ice')
        box('dark',0,-.465,1.343,.911,.133,.652)
        box('aqua',-.123,-.544,1.399,.486,.024,.298)
        text('UNBOUND',-.123,-.567,1.394,.067,'ink')
        box('ink',0,-.58,1.007,.93,.398,.131)
        for j in range(12):box('steel',-.141+j%3*.126,-.567-j//3*.054,1.079,.098,.042,.022)
        box('black',.275,-.538,1.402,.205,.061,.131)
        box('lit',.275,-.575,1.414,.153,.017,.023)
        box('ink',0,-.532,.792,.55,.051,.116)
        proxy(0,-.057,.997,.998,1.012,1.988)
    if idx==39:
        group('Column')
        post(3.654,.264)
        box('steel',0,0,3.587,5.868,.471,.176)
        for s in [-1,1]:rod('dark',(0,0,2.842),(s*1.61,0,3.58),.069)
        group('Board',(0,0,4.848))
        box('ink',0,0,4.988,6.41,.29,2.84,.045)
        box('teal',0,-.165,4.993,6.235,.052,2.667)
        cyl('sunset',1.774,-.209,5.274,.744,.036,'Y')
        face('denim',[(.008,3.672),(1.417,5.244),(2.23,4.513),(3.117,5.153),(3.117,3.672)],-.243)
        face('ink',[(-.187,3.672),(.927,4.598),(1.681,4.161),(2.114,4.61),(3.111,4.039),(3.112,3.672)],-.263)
        text('NORTH',-1.525,-.229,5.377,.619)
        text('QUAY',-1.699,-.231,4.785,.658)
        text('T H E   C O A S T   A W A I T S',-1.459,-.241,4.139,.152,'lit')
        if level<2:
            for x in [-2.433,-.811,.811,2.433]:
                rod('metal',(x,0,3.689),(x,-.717,3.678),.039)
                box('ink',x,-.703,3.728,.39,.227,.164)
                box('lit',x,-.703,3.821,.332,.164,.041)
        proxy(0,0,4.99,6.416,.321,2.841)
    if idx==40:
        group('Stem')
        post(1.141,.071)
        group('Head',(0,0,1.123))
        box('denim',0,0,1.283,.374,.292,.684,.054)
        box('dark',0,0,1.656,.436,.357,.173,.037)
        box('blue',0,-.163,1.627,.301,.069,.208)
        text('P',0,-.205,1.625,.195)
        box('aqua',0,-.153,1.413,.237,.027,.093)
        text('00:30',0,-.173,1.41,.057,'ink')
        box('ink',0,-.162,1.227,.284,.049,.124)
        for s in [-1,1]:cyl('red' if s<0 else 'green',s*.077,-.195,1.231,.039,.031,'Y')
        box('silver',0,-.151,1.062,.21,.042,.078)
        proxy(0,0,1.336,.414,.352,.792)
def build(k):
    global col,root,hi,level,hull
    level=k;hi=k==0;root=None
    col=collection(name+'_'+('Collision' if k==3 else 'LOD'+str(k)))
    if k==3:
        for j,p in enumerate(hull):
            o=box('black',*p,b=0);o.name='COL_%02d'%j
        C.view_layer.update()
        return col
    hull=[]
    if idx<=4:signal()
    elif idx<=10:sign()
    elif idx<=14:lights()
    elif idx<=20:public()
    elif idx<=26:waste()
    elif idx<=32:safety()
    elif idx<=36:utility()
    else:shops()
    for obj in col.objects:
        if obj.parent:obj.location-=obj.parent.location
    C.view_layer.update()
    parts=[o for o in col.objects if o.type=='EMPTY']
    B.ops.object.select_all(action='DESELECT')
    for obj in col.objects:
        if obj.type!='EMPTY':
            obj.select_set(True);C.view_layer.objects.active=obj
    B.ops.object.convert(target='MESH')
    B.ops.object.select_all(action='DESELECT')
    for p in parts:
        children=list(p.children)
        assert children,p.name
        for child in children:child.select_set(True)
        C.view_layer.objects.active=children[0]
        if len(children)>1:B.ops.object.join()
        obj=C.object
        obj.name=p['module']+'_LOD'+str(k)
        B.ops.object.transform_apply(location=True,rotation=True,scale=True)
        obj.select_set(False)
        mesh=obj.data
        while mesh.uv_layers:mesh.uv_layers.remove(mesh.uv_layers[0])
        uv=mesh.uv_layers.new(name='Surface')
        for f in mesh.polygons:
            a=max(range(3),key=lambda i:abs(f.normal[i]))
            for j in f.loop_indices:
                v=mesh.vertices[mesh.loops[j].vertex_index].co
                uv.data[j].uv=(v[1 if a==0 else 0]*1.24,v[1 if a==2 else 2]*1.24)
        mesh.update()
    C.view_layer.update()
    return col
def export(grp,tag):
    B.ops.object.select_all(action='DESELECT')
    for o in grp.objects:o.select_set(True)
    B.ops.export_scene.gltf(filepath=str(out/(name+'_'+tag+'.glb')),export_format='GLB',use_selection=True,export_extras=True,export_yup=True)
    B.ops.object.select_all(action='DESELECT')
def studio(main):
    global cam,col,root,focus,size,bounds,bg,lamps
    col=collection('Studio');root=None
    S.world=B.data.worlds.new('Studio');S.world.use_nodes=True
    bg=S.world.node_tree.nodes.get('Background').inputs
    bg[0].default_value=(.459,.581,.731,1);bg[1].default_value=.496
    cam=link('Camera',B.data.cameras.new('Camera'));S.camera=cam
    cam.data.type='ORTHO';cam.data.clip_start=.0005;cam.data.clip_end=500
    bounds=[o.matrix_world@Vector(p) for o in main.objects if o.type=='MESH' for p in o.bound_box]
    lo=Vector([min(p[i] for p in bounds) for i in range(3)])
    high=Vector([max(p[i] for p in bounds) for i in range(3)])
    focus=(lo+high)*.5;size=max(high-lo)
    box('stage',focus.x,focus.y,lo.z-.051*size,80*size,80*size,.10*size,0)
    lamps=[]
    for pos,w,h,power,color in [((-.82,-.93,1.354),1.36,.66,36,(1,.878,.739)),((.58,.721,.89),1.11,.427,27,(.74,.876,1)),((1.01,-.532,.651),.89,.4,11,(.75,.891,1))]:
        light=B.data.lights.new('Strip','AREA');light.shape='RECTANGLE';light.size=w*size;light.size_y=h*size;light.energy=power*size*size;light.color=color
        o=link('Strip',light);o.location=focus+Vector(pos)*size
        o.rotation_euler=(focus-o.location).to_track_quat('-Z','Y').to_euler()
        lamps.append(light)
def frame(night):
    direction=Vector((-.618 if night else .42,-1,1.83 if idx in [25,26] else .232 if idx in [1,2,3,5,6,7,8,9,10,11,12,13,14,33,36,39] else .435))
    q=(-direction).to_track_quat('-Z','Y')
    points=[q.inverted()@(p-focus) for p in bounds]
    x,y=[(min(p[i] for p in points)+max(p[i] for p in points))*.5 for i in [0,1]]
    cam.location=focus+q@Vector((x,y,size*2))
    cam.rotation_euler=q.to_euler()
    w,h=[max(p[i] for p in points)-min(p[i] for p in points) for i in [0,1]]
    W,H=(848,648) if w>h*1.19 else (672,844) if h>w*1.31 else (760,760)
    cam.data.ortho_scale=max(w/W,h/H)*max(W,H)*1.124
    S.render.resolution_x=W;S.render.resolution_y=H
    if night:
        bg[1].default_value=.092
        for lamp in lamps:lamp.energy*=.164;lamp.color=(.486,.686,1)
        for k in ['aqua','lit','ice','hot']:
            if k in mats:mats[k].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=5
        if 11<=idx<=14:
            for n in B.data.collections[name+'_LOD0'].objects:
                if n.type=='EMPTY' and (n.name.startswith('Lamp') or n.name=='Lantern'):
                    l=B.data.lights.new('Pool','POINT')
                    l.energy=size*size*4.7;l.color=(1,.69,.31) if idx==14 else (.628,.821,1);l.shadow_soft_size=size*.088
                    o=link('Pool',l);o.location=n.location+Vector((0,0,-size*.084))
def generate(i):
    global idx,name,out
    idx=i+1;name=catalog[i][0]
    out=base/name if not (tint or wear!=.56) else base/('alt_'+tint+'_'+str(wear))/name
    out.mkdir(exist_ok=True,parents=True)
    print('BEGIN',name,flush=True)
    setup();main=build(0)
    export(main,'LOD0')
    for k in [1,2,3]:
        grp=build(k);export(grp,'LOD'+str(k) if k<3 else 'Collision')
        grp.hide_viewport=True;grp.hide_render=True
    studio(main);frame(False)
    for area in C.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
            area.spaces.active.overlay.show_overlays=False
            area.spaces.active.shading.color_type='MATERIAL'
    B.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')))
    for tag in ['Day','Night']:
        if tag=='Night':frame(True)
        S.render.filepath=str(out/(tag+'.png'))
        B.ops.render.render(write_still=True)
    print('DONE',name,flush=True)
for i,info in enumerate(catalog):
    if 'all' in args or info[0][:2] in args:generate(i)
