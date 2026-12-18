import * as T from 'three'
import {OrbitControls} from 'three/addons/controls/OrbitControls.js'
import {LDrawLoader} from 'three/addons/loaders/LDrawLoader.js'
import {LDrawConditionalLineMaterial} from 'three/addons/materials/LDrawConditionalLineMaterial.js'

const el=id=>document.getElementById(id)
async function render(){
 const [files,instances]=window.geometry
 const [id,num]=location.hash.slice(1).split(':')
 const [name,color]=instances[id]
 const step=Number(num), prior=[], added=[], steps=new Set()
 let i=1
 for(const line of files[name].split(/\r?\n/)){
   if(/^0\s+(ROTSTEP|STEP)\b/i.test(line))i++
   if(!/^1\s+/.test(line))continue
   steps.add(i)
   if(i<=step)(i===step?added:prior).push(line.replace(/^1\s+16\s+/,'1 '+color+' '))
 }
 el('title').textContent=name+' · '+id+' · step '+step
 for(const [button,delta] of [['before',-1],['after',1]]){
   const target=[...steps][[...steps].indexOf(step)+delta]
   el(button).disabled=!target
   el(button).onclick=()=>{location.hash=id+':'+target}
 }
 const urls=new Map(),manager=new T.LoadingManager()
 manager.setURLModifier(path=>{
   const k=path.toLowerCase().replaceAll('\\','/').replace(/^(parts\/|p\/)+/,'')
   if(!Object.hasOwn(files,k))throw new Error('Missing '+k)
   if(!urls.has(k))urls.set(k,URL.createObjectURL(new Blob([files[k]])))
   return urls.get(k)
 })
 const loader=new LDrawLoader(manager).setConditionalLineMaterial(LDrawConditionalLineMaterial)
 await loader.preloadMaterials('ldconfig.ldr')
 const load=lines=>new Promise((ok,fail)=>loader.parse('0 Local step\n'+lines.join('\n')+'\n',ok,fail))
 const scene=new T.Scene(),camera=new T.PerspectiveCamera(40,1,0.1,50000)
 const renderer=new T.WebGLRenderer({antialias:true,alpha:true})
 document.body.appendChild(renderer.domElement)
 const controls=new OrbitControls(camera,renderer.domElement)
 const light=new T.DirectionalLight(0xffffff,2.1)
 light.position.set(1,3,2)
 scene.add(light,new T.HemisphereLight(0xffffff,0xc8d7ee,1.9))
 const fresh=await load(added)
 const old=prior.length?await load(prior):new T.Group()
 fresh.rotation.x=old.rotation.x=Math.PI
 scene.add(fresh,old)
 // Dense linework obscures the ship at whole-model scale.
 const large=new T.Box3().setFromObject(scene).getSize(new T.Vector3()).length()>700
 fresh.traverse(o=>{if(large&&o.isLineSegments)o.visible=false})
 const draw=()=>renderer.render(scene,camera)
 function resize(){
   const height=Math.max(100,innerHeight-document.querySelector("aside").offsetHeight)
   renderer.setSize(innerWidth,height)
   camera.aspect=innerWidth/height
   camera.updateProjectionMatrix()
   draw()
 }
 function frame(obj){
   const box=new T.Box3().setFromObject(obj)
   if(box.isEmpty())throw new Error('Empty view')
   box.getCenter(controls.target)
   const distance=box.getSize(new T.Vector3()).length()*1.7/Math.min(1,camera.aspect)
   const upper=new T.Box3().setFromObject(fresh).getCenter(new T.Vector3()).y>=controls.target.y
   camera.position.copy(controls.target).addScaledVector(new T.Vector3(1,upper?1.15:-1.15,1.4).normalize(),distance)
   controls.update()
   draw()
 }
 controls.addEventListener('change',draw)
 window.addEventListener('resize',resize)
 const gray=new T.MeshStandardMaterial({color:0x98aabd,transparent:true,opacity:.2,depthWrite:true,side:T.DoubleSide})
 let mode=0
 old.traverse(o=>{if(o.material)o.original=o.material})
 function update(){
   old.visible=mode!==1
   old.traverse(o=>{
     if(o.original){o.visible=(mode===2&&!large)||o.isMesh;o.material=mode===2?o.original:gray}
   })
   el('mode').textContent='Earlier parts · '+['faded','hidden','solid'][mode]
   draw()
 }
 el('mode').onclick=()=>{mode=(mode+1)%3;update()}
 el('focus').onclick=()=>frame(fresh)
 resize()
 frame(scene)
 update()
 el('message').textContent='Drag to orbit · Scroll to zoom · Verify with booklet'
}
window.onhashchange=()=>location.reload()
render().catch(e=>{el('message').textContent='Preview unavailable. Use MPD. '+e;console.error(e)})
