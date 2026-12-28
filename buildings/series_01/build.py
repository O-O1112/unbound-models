import bpy as B, json, math, sys, random, os
from mathutils import Vector, Matrix
from pathlib import Path
from math import sin,cos,pi,hypot,atan2,ceil
import numpy as np
from collections import defaultdict
base=Path(__file__).resolve().parent
catalog=json.loads((base/'catalog.json').read_text('utf8'))
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
draft='draft' in args
seed=int(next((a.split('=')[1] for a in args if a.startswith('seed=')),'0'))
C=B.context
C.preferences.filepaths.save_version=0
palette=dict(cream='eadfc9',ivory='efede2',plaster='c9c6bc',clay='a36a50',sand='d6b390',slate='364959',stone='bdb5a7',cement='a4aaac',steel='8798a3',sky='83c3db',cedar='a5643c',bronze='a98253',copper='b06c4c',rust='81402f',wine='8e3344',sage='577e68',green='477746',teal='007f82',navy='214977',red='ca3020',amber='ffac22',brick='aa5741',ink='202b31',charcoal='42484a',roof='495357',glass='28546b',lit='ffd696',light='fff3cf',pale='c7d4d5',tile='d8cfc3',wood='835235',soil='595653',leaf='4e7953',grass='91a45c',silver='c0ced2',ground='80939d',pool='48b8bb')
def setup():
    global S,mats
    B.ops.wm.read_factory_settings(use_empty=True)
    S=C.scene;S.render.engine='CYCLES';S.render.resolution_percentage=100
    S.cycles.samples=3 if draft else 5
    S.render.use_persistent_data=True
    S.cycles.use_denoising=True;S.cycles.max_bounces=3
    S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast'
    prefs=C.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type='OPTIX'
        prefs.get_devices_for_type('OPTIX')
        for dev in prefs.devices:dev.use=dev.type=='OPTIX'
        if any(d.use for d in prefs.devices):S.cycles.device='GPU'
    except Exception:pass
    mats={}
def material(key):
    if key in mats:return mats[key]
    rgb=tuple((int(palette[key][i:i+2],16)/255)**2.2 for i in (0,2,4))
    m=B.data.materials.new(key);m.use_nodes=True
    m.diffuse_color=(*rgb,1)
    nt=m.node_tree;p=nt.nodes.get('Principled BSDF').inputs
    p['Base Color'].default_value=(*rgb,1)
    p['Roughness'].default_value=.17 if key in ['glass','lit','pool'] else .61
    if key in ['steel','bronze','silver','ink','sky','copper','glass']:p['Metallic'].default_value=.54
    if key in ['glass','lit']:
        p['Alpha'].default_value=.68 if key=='glass' else .83
        m.diffuse_color=(*rgb,p['Alpha'].default_value)
    if key in ['light','lit']:
        p['Emission Color'].default_value=(*rgb,1)
        p['Emission Strength'].default_value=1.35 if key=='light' else .54
    if key in ['brick','cement','cedar','wood','stone','tile','plaster','steel','clay','rust']:
        N=384
        y,x=np.mgrid[:N,:N]/N
        rng=np.random.default_rng(23)
        f=1+rng.normal(0,.077,(N,N))
        if key in ['brick','clay']:
            line=y*20;u=x*7+.5*np.floor(line)
            f+=rng.normal(0,.13,(20,7))[np.floor(line).astype(int),np.floor(u%7).astype(int)]
            f[(u%1<.042)|(line%1<.109)]=1.96
        if key in ['cement','stone','tile']:f[(x%0.5<.005)|(y%0.5<.005)]*=.591
        if key in ['wood','cedar']:
            f+=.125*np.sin(x*278+2*np.sin(y*9)+np.sin(x*32))
            f[x*9%1<.028]*=.39
        if key=='steel':f[x*17%1<.24]*=.735
        if key=='rust':f+=.145*np.sin(x*52+np.sin(y*11))
        img=B.data.images.new(key+'_surface',N,N,alpha=False)
        a=np.ones((N,N,4),np.float32)
        a[:,:,:3]=np.clip(np.maximum(0,np.array(rgb)*f[:,:,None])**(1/2.2),0,1)
        img.pixels.foreach_set(a.ravel());img.update();img.pack()
        tex=nt.nodes.new('ShaderNodeTexImage');tex.location=(-515,230);tex.image=img
        nt.links.new(tex.outputs['Color'],p['Base Color'])
    mats[key]=m;return m
def collection(label):
    c=B.data.collections.new(label);S.collection.children.link(c);return c
def node(tag):
    global part
    part=prefix+'_'+tag
def solid(m,vs,faces):
    V,F,M=batches[part];off=len(V)
    V.extend(vs);F.extend(tuple(off+i for i in face) for face in faces);M.extend([m]*len(faces))
faces=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(0,4,6,2),(3,2,6,7)]
def box(m,x,y,z,w,d,h,coll=False,rot=0):
    if min(w,d,h)<.0001:return
    if coll and lod==0:
        solids.append((prefix,x,y,z,w,d,h,rot))
    c,s=cos(rot),sin(rot)
    solid(m,[(x+c*i-s*j,y+s*i+c*j,z+k) for k in [-h/2,h/2] for j in [-d/2,d/2] for i in [-w/2,w/2]],faces)
def drum(m,x,y,z,r,h,n=14,top=1):
    v=[(x+rad*cos(i*2*pi/n),y+rad*sin(i*2*pi/n),zz) for rad,zz in [(r,z-h/2),(r*top,z+h/2)] for i in range(n)]
    solid(m,v,[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
def label(text,x,y,z,h,m='light',rot=0):
    if lod>1:return
    data=B.data.curves.new('Letter','FONT')
    data.body=text;data.size=h;data.align_x='CENTER';data.align_y='CENTER';data.extrude=.014
    data.materials.append(material(m))
    o=B.data.objects.new(prefix+'_Sign',data);col.objects.link(o)
    o.location=(x,y,z);o.rotation_euler=(pi/2,0,rot)
def finish():
    for name,(v,f,keys) in batches.items():
        if not f:continue
        mesh=B.data.meshes.new(name);mesh.from_pydata(v,[],f);mesh.update()
        obj=B.data.objects.new(name,mesh);col.objects.link(obj)
        obj['module']=name
        ids={key:i for i,key in enumerate(dict.fromkeys(keys))}
        for key in ids:mesh.materials.append(material(key))
        mesh.polygons.foreach_set('material_index',np.array([ids[k] for k in keys],np.int32))
        if any(key+'_surface' in B.data.images for key in ids):
            uv=mesh.uv_layers.new(name='Metres')
            for face in mesh.polygons:
                dim=max(range(3),key=lambda a:abs(face.normal[a]))
                for j in face.loop_indices:
                    pos=mesh.vertices[mesh.loops[j].vertex_index].co
                    uv.data[j].uv=(pos[1 if dim==0 else 0]*.5,pos[1 if dim==2 else 2]*.5)
    batches.clear()
    C.view_layer.update()
def slab(z,cut,lift):
    # Partition the deck at opening edges. Each cell is a closed prism.
    holes=[]
    if cut:holes.append((-1.6,1.6,start,D-.23))
    if lift:holes.append((2.1,4.36,D-2.84,D-.23))
    if style=='parking' and z>0:holes.append((-X+.55,-X+4.55,5.5,D-5.5))
    xs=sorted({-X,X,*[a for l,r,b,t in holes for a in (l,r)]})
    ys=sorted({0,D,*[a for l,r,b,t in holes for a in (b,t)]})
    for a,b in zip(xs,xs[1:]):
        for u,v in zip(ys,ys[1:]):
            if not any(l<=(a+b)/2<=r and q<=(u+v)/2<=t for l,r,q,t in holes):
                box('tile' if style!='parking' else 'cement',(a+b)/2,(u+v)/2,z-.112,b-a,v-u,.224,True)
def circulation(i,z):
    if i<N-1:
        node('Stair')
        steps=ceil(H/.364)
        for flight in [0,1]:
            for k in range(steps):
                x=-.78 if not flight else .78
                y=start+3*((k+.5)/steps if not flight else 1-(k+.5)/steps)
                t=z+H*(flight+(k+1)/steps)/2
                box('stone',x,y,t-.095,1.47,3/steps+.005,.19,True)
                box('charcoal',x,y-(1 if not flight else -1)*1.42/steps,t+.005,1.43,.026,.012)
        box('stone',0,start+3.65,z+H/2-.104,3.16,1.30,.208,True)
        box('ink',0,start+1.5,z+H*.5,.072,3,H,True)
        for s in [-1,1]:
            box('plaster',s*1.62,start+2.15,z+H*.5,.115,4.3,H,True)
    if i>=0:
        node('Guard')
        for s in [-1,1]:
            box('ink',s*1.64,start+2.16,z+.493,.08,4.32,.986,True)
        box('ink',-.79,start-.04,z+.482,1.59,.09,.964,True) if i==N-1 else None
    if elevator:
        node('Lift')
        for x in [2.045,4.415]:box('cement',x,D-1.53,z+H/2,.11,2.79,H,True)
        box('ink',3.23,D-2.84,z+H/2,2.32,.15,H,True)
        for s in [-1,1]:box('silver',3.23+s*.484,D-2.927,z+1.166,.95,.048,2.332)
        box('light',3.23,D-2.934,z+2.5,.59,.045,.088)
    if style=='parking' and 0<=i<N-1:
        node('Ramp')
        # A through lane with a level turning area at either end.
        for k in range(110):
            y=5.5+(D-11)*(k+.5)/110
            box('cement',-X+2.55,y,z+H*(k+1)/110-.136,4,(D-11)/110+.001,.272,True)
def partition(x,a,b,z):
    if b-a<1.7:return
    mid=(a+b)/2
    for u,v in [(a,mid-.71),(mid+.71,b)]:box('plaster',x,(u+v)/2,z+(H-.22)/2,.117,v-u,H-.22,True)
    box('plaster',x,mid,z+(H+2.09)/2,.117,1.42,H-2.53,True)
    box('wood',x+.64,mid+.67,z+1.135,1.27,.074,2.27,True)
def rooms(i,z):
    node('Rooms')
    if i<0:
        for x in [-2.08,2.08]:partition(x,.22,start-.36,z)
        for s in [-1,1]:
            for y in [1.3,2.68,3.8]:box('wood',s*(X-1.07),y,z+.586,1.02,1.06,1.172,True)
        return
    if style=='parking':
        for s in [-1,1]:
            for j in range(6):
                y=3.3+j*2.91
                box('cream',s*7.34,y,z+.012,4.97,.086,.025)
                box('amber',s*9.39,y+.94,z+.091,.18,1.57,.182,True)
        return
    if style in ['depot','factory','fire','mart','market','mall','bistro','coffee'] or (i==0 and style in ['care','station','hotel','bank','office','spire']):
        if style in ['depot','factory','fire']:
            for s in [-1,1]:
                if style=='fire':
                    for y in [2.8,5.02,7.24,9.46]:
                        box('red',s*(X-1.32),y,z+1.11,.785,2.092,2.22,True)
                        for t in (-.72,0,.72):box('ink',s*(X-1.32),y+t,z+1.48,.811,.078,.293)
                elif style=='depot':
                    for y in [4,9,14]:
                        for h in [.65,2.21,3.77]:
                            box('navy',s*(X-3.86),y,z+h,3.764,2.31,.114,True)
                            for k in [-1,0,1]:box('cedar',s*(X-3.86)+k*1.19,y,z+h+.615,1.104,1.954,1.132,True)
                        for dx in [-1.826,1.826]:box('amber',s*(X-3.86)+dx,y,z+2.47,.102,2.312,4.94,True)
                else:
                    for y in [3.5,7.86,12.22]:
                        box('sage',s*X*.6,y,z+.754,3.6,2.42,1.508,True)
                        drum('steel',s*X*.6,y,z+1.95,.792,1.123)
                        box('amber',s*X*.6,y-1.232,z+1.142,3.46,.08,.24)
            return
        for s in [-1,1]:
            x=s*(X*.57)
            if style in ['mart','market','mall']:
                for j in range(2 if style=='mart' else 4):
                    y=2.8+j*(D-6)/4
                    box('ink',x,y,z+.676,X*.538,.764,1.35,True)
                    for h in [.22,.73,1.24]:box('cream',x,y,z+h,X*.556,.899,.066)
            elif style in ['bistro','coffee']:
                for y in [2.37,5.11,7.86]:
                    drum('cedar',x,y,z+.813,.631,.079)
                    drum('ink',x,y,z+.395,.097,.79)
                    for sign in [-1,1]:box('wood',x+sign*.89,y,z+.25,.441,.493,.5,True)
            else:box(accent,x,4,z+.594,X*.616,1.095,1.19,True)
        return
    div=min(1.93,X*.41)
    for s in [-1,1]:
        x=s*div
        count=max(1,int((start-.18)/3.28))
        for j in range(count):
            u=.22+j*(start-.22)/count;v=.22+(j+1)*(start-.22)/count
            partition(x,u,v,z)
            if j:box('plaster',s*(X+div)/2,u,z+(H-.24)/2,X-div-.24,.12,H-.24,True)
            box('cedar',s*(X-1.02),(u+v)/2,z+.37,1.23,1.74,.74,True)
            if style in ['hotel','terrace','villa','gable','care']:
                box('cream',s*(X-1.02),(u+v)/2,z+.816,1.24,1.76,.154)
                box(accent,s*(X-1.02),(u+v)/2+.45,z+.922,1.23,.719,.08)
    if style=='villa':
        box('stone',-X+2.9,D-2.61,z+.47,3.9,2.69,.94,True)
        box('pool',-X+2.9,D-2.61,z+.948,3.62,2.51,.027)

def facade(i,z,side):
    horizontal=side<2
    count=nb if horizontal else max(3,round(D/3.48))
    span=(W if horizontal else D-.44)/count
    sign=-1 if side in (0,2) else 1
    h=H-.224
    def panel(m,l,r,b,t,depth=.22,offset=0,coll=False):
        if r-l<.001 or t-b<.001:return
        q=sign*offset
        if horizontal:box(m,(l+r)/2-X,.11+q if not side else D-.11+q,z+(b+t)/2,r-l,depth,t-b,coll)
        else:box(m,sign*(X-.11)+q,(l+r)/2+.22,z+(b+t)/2,depth,r-l,t-b,coll)
    for j in range(count):
        a=j*span;b=a+span;t=(a+b)/2
        key='ABCD'[side]+str(j+1).zfill(2)
        entry=side==0 and i==0 and j==door
        loading=side==0 and i==0 and not entry and ((style in ['fire','depot'] and j in [1,nb-2]) or (style=='parking' and j==0))
        balcony=side==0 and 0<i and (style=='terrace' and (nb<=3 and j==1 or nb>3 and j%2) or style=='villa' and j in [0,1,3,4] or style=='hotel' and j in [1,3])
        curtain=style in ['office','spire','mall'] or (i==0 and style in ['coffee','bistro','mart','market','villa','care'])
        opaque=(style in ['factory','depot','fire'] and j%3==0) or (i!=0 and side==1 and abs(t-X)<2)
        u=max(.16,(span-(3.64 if loading else 1.99))/2) if entry or loading else span*(.056 if curtain or style=='parking' else .196+.032*((i+j+variant)%3))
        sill=0 if entry or loading or balcony else .335 if curtain else .925
        if style in ['factory','depot'] and not loading and not entry:sill=H-1.74
        top=h-(.155 if curtain or loading else .43)
        if style=='parking' and not loading and not entry:sill=1.09;top=h-.23
        if entry:top=min(h-.34,2.681)
        l=a+u;r=b-u
        node('Wall_'+key if lod==0 else 'Shell')
        if opaque and not entry and not loading:
            panel(wall,a,b,0,h,coll=True);continue
        if lod==0 or entry or loading:
            panel(wall,a,l,0,h,coll=True);panel(wall,r,b,0,h,coll=True)
            panel(wall,l,r,0,sill,coll=True);panel(wall,l,r,top,h,coll=True)
        else:panel(wall,a,b,0,h)
        if lod==0:node('Frame_'+key)
        depth=.13 if lod else .035
        if entry or loading:
            for x in [l,r]:panel(accent,x-.079,x+.079,0,top,.33,.063,True)
            panel(accent,l-.08,r+.08,top-.023,top+.177,.32,.058)
            if loading:
                for k in range(4):panel('silver',l,r,top-.126*k-.093,top-.126*k,.074,.022)
            else:
                if lod==0:node('EntryDoor')
                # Leave both leaves fully open against the returns.
                for x in [l+.062,r-.062]:
                    box('ink',x-X,.622,z+top/2,.067,1.044,top,True)
                    box('bronze',x-X,.983,z+1.108,.148,.045,.531)
            continue
        if balcony and not lod:
            node('BalconyDoor_'+key)
            panel('ink',l-.044,l+.046,0,top,.14,.054,True)
            panel('ink',r-.045,r+.044,0,top,.14,.054,True)
            if r-l>1.69:
                panel('glass',l,l+.58,0,top,.057,.042,True)
                panel('ink',l+.56,l+.61,0,top,.135,.055,True)
        elif style!='parking':
            lit=(j*13+i*5+side*3+variant)%7 in (0,2,4)
            if lod==0:node('Glass_'+key)
            panel('lit' if lit else 'glass',l,r,sill,top,.041,depth,True)
            if lod<2:
                if lod==0:node('Frame_'+key)
                for x in [l,r,t]:
                    panel('ink',x-.035,x+.035,sill,top,.109,depth+.02)
                for q in [sill,top,top-.474]:panel('ink',l,r,q-.034,q+.034,.106,depth+.023)
                if not curtain:panel('stone',l-.14,r+.14,sill-.109,sill+.021,.41,.115)
                if style in ['office','spire','care']:panel(accent,a,a+.133,.05,H,.42,.189)
                if style=='spire' and j%2==0:panel('silver',a-.06,a+.087,.11,H,.593,.23)
                if style in ['gable','bistro'] and not balcony:
                    for x in [l-.178,r+.178]:panel('wood' if num==4 else accent,x-.121,x+.121,sill,top,.087,.142)
                if style=='terrace' and not balcony and side==0:
                    panel('ivory',l,r,top,top+.104,.59,.177)
        if balcony and lod<2:
            if lod==0:
                node('Balcony_'+key)
                box('stone',t-X,-.739,z-.095,span-.018,1.58,.188,True)
                box('ink',t-X,-1.512,z+.995,span,.07,.085)
                box('glass',t-X,-1.51,z+.501,span,.045,.913,True)
                for x in [a+.037,b-.037]:
                    box('ink',x-X,-.742,z+.483,.066,1.45,.976,True)
                for k in range(7):box('ink',a-X+(k+.5)*span/7,-1.51,z+.5,.031,.065,1)
            else:panel('stone',a,b,0,1,.97,.64)
def details(i,z):
    node('Cornice')
    if not lod:
        for y in [.102,D-.102]:box(wall,0,y,z+H-.112,W,.212,.224)
        for x in [-X+.102,X-.102]:box(wall,x,D/2,z+H-.112,.212,D,.224)
    if style in ['spire','office','care','parking','terrace','hotel','villa','mall']:
        ext=.624 if style in ['villa','parking','mall'] else .19
        box('ivory' if style in ['villa','care','mall'] else wall,0,D/2,z+H-.139,W+ext*2,D+ext*2,.267) if lod>0 else None
        if lod==0:
            for y in [0,D]:box('ivory' if style in ['villa','care','mall'] else wall,0,y,z+H-.136,W+2*ext,2*ext,.257)
            for x in [-X,X]:box(wall,x,D/2,z+H-.136,2*ext,D,.255)
        if style=='spire' and i%6==5:
            for y in [0,D]:box('sky',0,y,z+H-.47,W+.651,.661,.59)
        if style=='care':
            box('teal',0,-.078,z+H-.419,W+.071,.235,.31)
    if style=='bank' and i==0:
        for j in range(nb+1):
            x=-X+j*bw
            drum('cream',x,-1.097,H*.954,.374,H*1.908,18)
            for q in [.179,2*H-.519]:box('sand',x,-1.097,q,1.017,1.017,.353)
            if lod==0:box('stone',x,-1.097,H*.96,.74,.74,H*1.92,True)
        box('ivory',0,-1.07,H*2-.195,W+1.176,2.317,.59)
    if style=='hotel' and i>0:
        for x in [-X+.142,X-.142]:box('bronze',x,-.208,z+H/2,.43,.606,H)
    if i!=0:return
    if style in ['depot','factory','fire']:
        for s in [-1,1]:
            for y in [2.4,5.37,8.34,11.31]:
                box('amber',s*(X-1.126),y,.774,.197,.202,1.548,True)
                box('ink',s*(X-1.126),y,1.047,.202,.214,.305)
    if style in ['mart','market','coffee','bistro','mall','station','care','hotel','bank','fire','depot','factory','parking','office','spire']:
        node('Storefront')
        y=-.253;zsign=H-.467
        if style=='bank':y=-2.114;zsign=H*2-.17
        if style in ['bistro','coffee']:
            for j in range(nb):
                x=-X+bw*(j+.5)
                for k in range(12):
                    tint=accent if k%2==0 else 'cream'
                    xx=x+bw*.071*(k-5.5)
                    box(tint,xx,-.729,2.755,bw*.072,1.595,.099)
                    box(tint,xx,-1.48,2.635,bw*.072,.107,.242)
        if style in ['market','mart','care','hotel','station','mall','office','spire']:
            box('ink',entryX,-1.16,2.857,min(W,2.33*bw),2.497,.244)
            box('light',entryX,-2.409,2.834,min(W,2.33*bw)-.112,.051,.094)
        full=style in ['market','mart','mall','station','fire','depot','factory','bank','parking','care']
        width=W+.253 if full else min(2.203*bw,W)
        if style in ['fire','depot','parking']:zsign=H-.261
        if style in ['bistro','coffee']:zsign=H-.335
        box(accent if full else 'charcoal',entryX if not full else 0,y,zsign,width,.355,.81)
        label(title,entryX if not full else 0,y-.184,zsign,min(.569,width*1.24/len(title)))
        if style=='care':
            box('red',0,-.432,N*H-1.99,2.504,.464,.69)
            box('red',0,-.443,N*H-1.99,.68,.456,2.535)
        if style=='station':
            for s in [-1,1]:box(accent,s*(X-.375),-.223,H*N/2,.753,.58,N*H)
        if style=='parking':
            box('navy',X-1.27,-.398,H*2.059,2.176,.576,3.211)
            label('P',X-1.27,-.704,H*2.059,2.15)
    else:
        node('Porch')
        box(accent,entryX,-.803,2.827,2.66,1.774,.184)
        for s in [-1,1]:
            box('ink',entryX+s*1.258,-1.52,1.372,.102,.121,2.744,True)
            box('light',entryX+s*1.209,-.164,1.95,.125,.161,.532)
def rooftop(z):
    node('Roof')
    if not lod:box('cement',0,D/2,z-.111,W,D,.222,True)
    box('roof',0,D/2,z+.036,W+.18,D+.18,.077,True)
    if style in ['gable','factory']:
        n=3 if style=='factory' else 1
        for k in range(n):
            x=-X+W*(k+.5)/n
            a=W/(2*n)+.441;rise=a*.381
            v=[(x+u,y,z+h) for y in [-.52,D+.52] for u,h in [(-a,0),(a,0),(0,rise)]]
            solid('rust' if num==4 else 'slate',v,[(0,1,2),(5,4,3),(0,3,4,1),(1,4,5,2),(2,5,3,0)])
            box('ink',x,D/2,z+rise,.18,D+1.17,.134)
            if lod==0:
                for k2 in range(1,14):
                    for s in [-1,1]:box('roof',x+s*a*k2/14,D/2,z+rise*(1-k2/14),.058,D+1.02,.059)
        box(wall,X-.996,D*.672,z+1.14,.966,1.026,2.28)
        if style=='factory':
            for x in [-X+1.5,-X+3.38]:
                drum('rust',x,D-2,z+4.37,.732,8.74,18,.713)
                for h in [6.53,7.61,8.64]:drum('cream',x,D-2,z+h,.58,.267)
        return
    for y in [0,D]:box(wall,0,y,z+.366,W,.243,.732,True)
    for x in [-X,X]:box(wall,x,D/2,z+.366,.241,D,.732,True)
    if style=='spire':
        for j in range(3):box('slate',0,D/2,z+1.41+j*2.76,W*(.769-j*.206),D*(.79-j*.196),2.821)
        drum('silver',0,D/2,z+13,.142,12)
        drum('light',0,D/2,z+19,.224,.522)
    if lod==2 or style=='spire':return
    node('Services')
    if elevator:box('cement',2.99,D-2,z+1.334,3.861,3.566,2.667)
    if style in ['terrace','hotel','care','station','fire','office']:
        x=-X*.51
        drum('silver',x,D*.746,z+1.679,1.084,2.27,24)
        for h in [.55,1.23,2.15,2.79]:drum('ink',x,D*.746,z+h,1.112,.091,24)
        for s in [-1,1]:
            box('steel',x+s*.71,D*.746,z+.287,.24,1.42,.574)
        box('steel',x,D*.746-1,z+.434,.169,2.68,.147)
    for k in range(1+nb//2):
        x=(k-nb//4)*2.77;y=D*.292+variant*.312
        box('steel',x,y,z+.517,1.873,1.485,.89)
        drum('ink',x,y,z+.985,.532,.089,18)
        if lod==0:
            for j in range(8):box('silver',x,y+(j-3.5)*.106,z+1.035,.776,.028,.025)
            for h in [.33,.49,.65]:box('ink',x,y-.748,z+h,1.391,.048,.057)
        box('bronze',x,y+1.606,z+.233,.104,1.918,.139)
    if style in ['villa','coffee','bistro','mall']:
        for x in [-X+.92,X-.92]:
            for t in range(6):box('wood',x,D*.68+t*.452,z+1.985,1.53,.18,.132)
            for y in [D*.68,D*.68+2.26]:box('wood',x,y,z+1,.153,.151,2)

def make(k):
    global lod,col,prefix
    lod=k;col=collection(name+'_'+('Collision' if lod==3 else 'LOD'+str(lod)))
    if k==3:
        for prefix,x,y,z,w,d,h,rot in solids:
            node('Collision')
            box('cement',x,y,z,w,d,h,False,rot)
        finish()
        return col
    for i in range(-1 if lod==0 else 0,N):
        prefix='B1' if i<0 else f'F{i+1:02}'
        z=i*H
        node('Deck')
        if not lod:
            slab(z,i>=0,elevator and i>=0)
            circulation(i,z)
            rooms(i,z)
            node('Column')
            for s in [-1,1]:
                for j in range(nb+1):
                    x=j*bw-X
                    if style=='parking' and j==1:continue
                    box('cement',x*.976,.369 if s<0 else D-.36,z+H/2,.21,.225,H,True)
            if i<0:
                for y in [.11,D-.11]:box('cement',0,y,z+H/2,W,.22,H,True)
                for x in [-X+.11,X-.11]:box('cement',x,D*.5,z+H/2,.22,D,H,True)
                continue
        else:box('stone',0,D/2,z-.112,W,D,.224)
        for side in range(4):facade(i,z,side)
        if lod<2:details(i,z)
    prefix='Top'
    rooftop(N*H)
    finish()
    return col
def exp(group,tag):
    B.ops.object.select_all(action='DESELECT')
    for o in group.objects:o.select_set(True)
    B.ops.export_scene.gltf(filepath=str(out/(name+'_'+tag+'.glb')),export_format='GLB',use_selection=True,export_extras=True,export_yup=True,export_apply=True,export_cameras=False)
    B.ops.object.select_all(action='DESELECT')
def site():
    global prefix,col,cam,sun,bg
    col=collection('Showroom')
    prefix='Site';node('Backdrop')
    box('ground',0,D/2,-.388,1250,1250,.116)
    box('stone',0,D/2,-.182,W+5,D+6,.292)
    box('tile',entryX,-1.412,-.03,3.4,2.832,.062)
    for s in [-1,1]:
        x=s*(X+1.249)
        for k in range(3):
            y=D*(.175+k*.341)
            box('cement',x,y,.123,1.51,2.707,.291)
            box('leaf',x,y,.461,1.329,2.487,.468)
            drum('wood',x,y,1.253,.11,2.335,8)
            for h,r in [(1.99,.882),(2.537,.725),(3.143,.499)]:drum('grass' if k%2 else 'sage',x,y,h,r,.724,9,.57)
    finish()
    S.world=B.data.worlds.new('Sky');S.world.use_nodes=True
    bg=S.world.node_tree.nodes.get('Background').inputs
    bg[0].default_value=(.616,.775,1,1);bg[1].default_value=.658
    sun=B.data.lights.new('Daylight','SUN');sun.energy=3.25;sun.angle=.119;sun.color=(1,.866,.706)
    obj=B.data.objects.new('Sun',sun);col.objects.link(obj)
    obj.rotation_euler=Vector((.56,.72,-1.12)).to_track_quat('-Z','Y').to_euler()
    cam=B.data.objects.new('Camera',B.data.cameras.new('Camera'));S.camera=cam;col.objects.link(cam)
    cam.data.type='ORTHO';cam.data.clip_end=1800
def frame(tag):
    cut=tag=='Plan';night=tag=='Night'
    h=H if cut else N*H+({'gable':W*.19,'factory':8.74,'spire':19}.get(style,2.7))
    q=Vector((-.096,.352,-1.37) if cut else (.594,1,-.435) if night else (-.654,1,-.378 if N>6 else -.626)).to_track_quat('-Z','Y')
    c=Vector((0,D/2,h/2));cam.location=c+q@Vector((0,0,245));cam.rotation_euler=q.to_euler()
    points=[q.inverted()@Vector((x,y,z)) for x in [-X-2.6,X+2.6] for y in [-D/2-3,D/2+3] for z in [-h/2,h/2]]
    portrait=h>W*1.78 and not cut
    w,r=(756,1000) if portrait else (1000,736)
    if draft:w,r=round(w*.62),round(r*.62)
    S.render.resolution_x=w;S.render.resolution_y=r
    cam.data.ortho_scale=max(max(abs(p.x) for p in points)/w,max(abs(p.y) for p in points)/r)*max(w,r)*2.084
    for o in main.objects:
        o.hide_render=cut and not o.name.startswith('F01')
    sun.energy=.266 if night else 3.25
    bg[1].default_value=.102 if night else .658
    for m in ['lit','light']:
        if m in mats:mats[m].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=(3 if m=='lit' else 4) if night else (.54 if m=='lit' else 1.35)
def generate(row):
    global name,title,N,nb,bw,D,H,wall,accent,style,X,W,start,door,entryX,elevator,variant,num,out,batches,solids,main
    setup()
    name,titleCH,title,N,nb,bw,D,H,wall,accent,style=row
    num=int(name[:2])
    variant=(num+seed)%3
    if seed:
        rng=random.Random(num*197+seed)
        if N>=3:N=max(2,N+rng.choice([-1,1,2]))
        accent=rng.choice(['sage','copper','bronze','navy','teal','rust'])
        wall=rng.choice(['stone','brick','cream','cement','steel'])
    W=nb*bw;X=W/2;start=D-4.53
    door=nb//2
    if seed and nb>=5 and style in ['market','mart','bistro','mall','factory']:door+=rng.choice([-1,1])
    entryX=(door+.5)*bw-X
    elevator=N>=4 or style in ['bank','station','care','mall']
    out=(base/('variant_'+str(seed)) if seed else base)/name
    out.mkdir(parents=True,exist_ok=True)
    batches=defaultdict(lambda:([],[],[]));solids=[]
    print('Building',name,flush=True)
    main=make(0)
    if not draft:
        exp(main,'LOD0')
        for k in [1,2,3]:
            grp=make(k);exp(grp,'LOD'+str(k) if k<3 else 'Collision')
            grp.hide_render=True;grp.hide_viewport=True
        (out/'layout.json').write_text(json.dumps(dict(name=titleCH,floors=N,height=H,width=W,depth=D,entrance=entryX,stair=start,shaft=elevator,colliders=len(solids)),ensure_ascii=False,indent=2),encoding='utf8')
    site();frame('Day')
    for area in C.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
            area.spaces.active.overlay.show_overlays=False
            area.spaces.active.shading.color_type='MATERIAL'
    if not draft:B.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')))
    for tag in (['Day'] if draft else ['Day','Night','Plan']):
        frame(tag)
        S.render.filepath=str(out/(('Draft' if draft else tag)+'.png'))
        B.ops.render.render(write_still=True)
def reframe(row):
    global name,S,main,cam,bg,sun,mats,N,H,W,X,D,style
    name=row[0];directory=base/name
    B.ops.wm.open_mainfile(filepath=str(directory/(name+'.blend')))
    data=json.loads((directory/'layout.json').read_text('utf8'))
    N,H,W,D,style=data['floors'],data['height'],data['width'],data['depth'],row[-1]
    X=W/2;S=C.scene;cam=S.camera;main=B.data.collections[name+'_LOD0']
    bg=S.world.node_tree.nodes.get('Background').inputs;sun=B.data.lights['Daylight'];mats=B.data.materials
    for tag in ['Day','Night']:
        frame(tag)
        if tag=='Day':B.ops.wm.save_as_mainfile(filepath=str(directory/(name+'.blend')))
        S.render.filepath=str(directory/(tag+'.png'))
        B.ops.render.render(write_still=True)
for row in catalog:
    if row[0][:2] in args or 'all' in args:
        if 'reframe' in args:reframe(row)
        else:generate(row)
