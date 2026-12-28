const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict')
const root=__dirname
const rows=JSON.parse(fs.readFileSync(path.join(root,'catalog.json')))
const report={}
function read(file){
 const buf=fs.readFileSync(file)
 assert.equal(buf.toString('utf8',0,4),'glTF')
 assert.equal(buf.readUInt32LE(8),buf.length)
 const end=20+buf.readUInt32LE(12), g=JSON.parse(buf.toString('utf8',20,end))
 assert(!g.buffers[0].uri)
 assert((g.images||[]).every(im=>im.bufferView!=null))
 function values(index){
   const a=g.accessors[index], v=g.bufferViews[a.bufferView]
   const type={5121:Uint8Array,5123:Uint16Array,5125:Uint32Array,5126:Float32Array}[a.componentType]
   assert(!v.byteStride)
   return new type(buf.buffer,buf.byteOffset+end+8+(v.byteOffset||0)+(a.byteOffset||0),a.count*(a.type==='VEC3'?3:1))
 }
 let tris=0
 for(const m of g.meshes)for(const p of m.primitives)tris+=g.accessors[p.indices].count/3
 return {g,values,tris}
}
function boxes({g,values}){
 const result=[]
 for(const node of g.nodes){
    assert(!node.matrix&&!node.translation&&!node.rotation)
    for(const p of g.meshes[node.mesh].primitives){
      const xyz=values(p.attributes.POSITION),ids=values(p.indices)
      assert.equal(ids.length%36,0)
      for(let i=0;i<ids.length;i+=36){
        let x=[],y=[],z=[]
        for(let j=i;j<i+36;j++){
          const q=ids[j]*3;x.push(xyz[q]);y.push(-xyz[q+2]);z.push(xyz[q+1])
        }
        const b=[Math.min(...x),Math.max(...x),Math.min(...y),Math.max(...y),Math.min(...z),Math.max(...z)]
        assert(b.every(Number.isFinite)&&b[1]>b[0]&&b[3]>b[2]&&b[5]>b[4])
        result.push(b)
      }
    }
 }
 return result
}
function check(name){
 const dir=path.join(root,name),file=tag=>path.join(dir,name+'_'+tag+'.glb')
 const l=JSON.parse(fs.readFileSync(path.join(dir,'layout.json')))
 const lod=[0,1,2].map(n=>read(file('LOD'+n)))
 const tris=lod.map(m=>m.tris)
 assert(tris[0]>tris[1]&&tris[1]>tris[2],String(tris))
 const parts=lod[0].g.nodes.map(n=>n.name)
 assert(parts.includes('B1_Deck')&&parts.includes('F01_EntryDoor')&&parts.includes('Top_Roof'))
 assert.equal(parts.filter(n=>n.endsWith('_Stair')).length,l.floors)
 assert.equal(parts.filter(n=>n.endsWith('_Lift')).length,l.shaft?l.floors+1:0)
 const coll=boxes(read(file('Collision')))
 assert.equal(coll.length,l.colliders)
 let samples=0
 function walk(x,y,z){
    const radius=.275
    const on=coll.some(b=>b[0]<=x&&b[1]>=x&&b[2]<=y&&b[3]>=y&&Math.abs(b[5]-z)<.003)
    assert(on,'Missing floor '+[x,y,z])
    const hit=coll.find(b=>b[0]<x+radius&&b[1]>x-radius&&b[2]<y+radius&&b[3]>y-radius&&b[4]<z+1.86&&b[5]>z+.215)
    assert(!hit,'Blocked '+[x,y,z]+' by '+hit)
    samples++
 }
 const H=l.height, u=l.stair
 for(let j=0;j<=55;j++)walk(l.entrance,.025+(u-.69)*j/55,0)
 for(let f=-1;f<l.floors-1;f++){
    const n=Math.ceil(H/.364)
    walk(-.78,u-.46,f*H)
    for(let k=0;k<n;k++){
      walk(-.78,u+3*(k+.5)/n,H*(f+(k+1)/(2*n)))
      walk(.78,u+3*(1-(k+.5)/n),H*(f+.5+(k+1)/(2*n)))
    }
    for(let j=-4;j<=4;j++)walk(j*.196,u+3.59,H*(f+.5))
    walk(.78,u-.46,H*(f+1))
 }
 for(const tag of ['Day','Night','Plan']){
    let im=fs.readFileSync(path.join(dir,tag+'.png'))
    assert(im.readUInt32BE(0)===0x89504e47&&im.readUInt32BE(16)>=700)
 }
 const data={triangles:tris,parts:parts.length,boxes:coll.length,walkSamples:samples}
 report[name]=data
 console.log(name,JSON.stringify(data))
}
for(const [n] of rows)if(process.argv.length===2||process.argv.slice(2).includes(n.slice(0,2)))check(n)
if(Object.keys(report).length===rows.length)fs.writeFileSync(path.join(root,'checks.json'),JSON.stringify(report,null,2))
