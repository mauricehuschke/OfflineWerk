/* Original procedural illustrations. No downloaded models, fonts or decoders. */
export const SCENE_IDS=Object.freeze(['body-orientation','shelter-frame','knot-overhand','panorama-grid']);
const COLORS={body:0x79bfa4,frame:0xd9b47a,cover:0x4c9589,ground:0x496a59,cord:0xf5c17e,highlight:0xffdd66};

export function createModel(THREE,id){
  if(!SCENE_IDS.includes(id))throw new Error('Unknown installed scene.');
  const scene=new THREE.Scene();scene.background=new THREE.Color(0x102e2a);
  const root=new THREE.Group(),parts=new Map();scene.add(root);
  scene.add(new THREE.HemisphereLight(0xe6fff2,0x263628,2));
  const light=new THREE.DirectionalLight(0xffffff,2);light.position.set(-3,6,5);scene.add(light);
  function material(color,extra={}){const m=new THREE.MeshLambertMaterial({color,...extra});m.userData.baseColor=color;return m;}
  function mesh(part,geometry,mat,position=[0,0,0],scale=[1,1,1]){const n=new THREE.Mesh(geometry,mat);n.position.set(...position);n.scale.set(...scale);root.add(n);if(!parts.has(part))parts.set(part,[]);parts.get(part).push(n);return n;}
  function pole(part,a,b,radius=.065,color=COLORS.frame){const start=new THREE.Vector3(...a),end=new THREE.Vector3(...b),delta=end.clone().sub(start);const n=mesh(part,new THREE.CylinderGeometry(radius,radius,delta.length(),8,1),material(color));n.position.copy(start.add(end).multiplyScalar(.5));n.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),delta.normalize());return n;}
  let distance=5,target=new THREE.Vector3(0,1,0),panorama=null;
  if(id==='body-orientation'){
    distance=5.1;target.set(0,1.52,0);
    mesh('head',new THREE.SphereGeometry(.26,16,12),material(COLORS.body),[0,2.77,0],[.9,1.1,.9]);
    pole('head',[0,2.38,0],[0,2.53,0],.09,COLORS.body);
    mesh('trunk',new THREE.SphereGeometry(1,16,12),material(COLORS.body),[0,1.99,0],[.42,.51,.21]);
    mesh('trunk',new THREE.SphereGeometry(1,16,10),material(COLORS.body),[0,1.51,0],[.32,.24,.21]);
    for(const sign of [-1,1]){
      pole('arms',[sign*.37,2.27,0],[sign*.58,1.85,0],.095,COLORS.body);
      pole('arms',[sign*.58,1.85,0],[sign*.69,1.43,.04],.075,COLORS.body);
      mesh('arms',new THREE.SphereGeometry(.085,12,8),material(COLORS.body),[sign*.70,1.33,.04],[.7,1.3,.65]);
      pole('legs',[sign*.19,1.4,0],[sign*.22,.78,0],.13,COLORS.body);
      pole('legs',[sign*.22,.78,0],[sign*.24,.18,0],.09,COLORS.body);
      mesh('legs',new THREE.BoxGeometry(.20,.13,.34),material(COLORS.body),[sign*.24,.095,.07]);
    }
    // Nose marks the front; no anatomical feature or treatment point is encoded.
    mesh('head',new THREE.ConeGeometry(.055,.10,6),material(COLORS.frame),[0,2.77,.25]).rotation.x=Math.PI/2;
  }else if(id==='shelter-frame'){
    distance=5.5;target.set(0,.8,0);
    for(const z of [-1.25,1.25]){pole('frame',[-1.05,0,z],[0,1.75,z]);pole('frame',[1.05,0,z],[0,1.75,z]);}
    pole('frame',[0,1.75,-1.30],[0,1.75,1.30]);
    for(const sign of [-1,1]){
      const positions=new Float32Array([0,1.72,-1.28,sign*1.07,.08,-1.28,sign*1.07,.08,1.28,0,1.72,1.28]);
      const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.BufferAttribute(positions,3));geometry.setIndex([0,1,2,0,2,3]);geometry.computeVertexNormals();
      mesh('cover',geometry,material(COLORS.cover,{side:THREE.DoubleSide,transparent:true,opacity:.65,depthWrite:false}));
    }
    mesh('ground',new THREE.BoxGeometry(2.2,.06,2.7),material(COLORS.ground),[0,-.045,0]);
  }else if(id==='knot-overhand'){
    distance=4.8;target.set(0,0,0);
    // Cutting an open segment from a trefoil gives a schematic overhand path.
    const points=[];
    for(let i=0;i<=120;i++){const t=.43+(Math.PI*2-.86)*i/120;points.push(new THREE.Vector3((2+Math.cos(3*t))*Math.cos(2*t)*.38,(2+Math.cos(3*t))*Math.sin(2*t)*.38,Math.sin(3*t)*.32));}
    const first=points[0].clone().sub(points[1]).normalize(),last=points.at(-1).clone().sub(points.at(-2)).normalize();
    points.unshift(points[0].clone().add(first.multiplyScalar(.7)));points.push(points.at(-1).clone().add(last.multiplyScalar(.7)));
    const path=new THREE.CatmullRomCurve3(points,false,'centripetal');
    class Segment extends THREE.Curve{constructor(start,end){super();this.start=start;this.end=end;}getPoint(t,out=new THREE.Vector3()){return path.getPoint(this.start+t*(this.end-this.start),out);}}
    for(const [part,start,end,color] of [['ends',0,.12,COLORS.frame],['loop',.12,.51,COLORS.cord],['crossing',.51,.88,0x7cb9bb],['ends',.88,1,COLORS.frame]])mesh(part,new THREE.TubeGeometry(new Segment(start,end),48,.065,8,false),material(color));
  }else{
    target.set(0,0,-1);distance=0;
    const geometry=new THREE.SphereGeometry(10,32,16);geometry.scale(-1,1,1);
    const positions=geometry.getAttribute('position'),colors=new Float32Array(positions.count*3);
    const palette=[0x224e49,0x355f74,0x675844,0x4a4b70];
    for(let i=0;i<positions.count;i++){const angle=Math.atan2(positions.getZ(i),positions.getX(i)),sector=Math.min(3,Math.floor((angle+Math.PI)/(Math.PI/2)));const color=new THREE.Color(palette[sector]);color.multiplyScalar(.7+.3*(positions.getY(i)+10)/20);color.toArray(colors,i*3);}
    geometry.setAttribute('color',new THREE.BufferAttribute(colors,3));
    panorama=mesh('sphere',geometry,new THREE.MeshBasicMaterial({vertexColors:true}));
    const lines=[];for(let latitude=-60;latitude<=60;latitude+=30){const a=latitude*Math.PI/180;for(let lon=0;lon<64;lon++){for(const b of [lon,lon+1]){const phi=b*Math.PI/32;lines.push(9.9*Math.cos(a)*Math.cos(phi),9.9*Math.sin(a),9.9*Math.cos(a)*Math.sin(phi));}}}
    for(let lon=0;lon<12;lon++){const phi=lon*Math.PI/6;for(let lat=-8;lat<8;lat++){for(const a of [lat,lat+1]){const theta=a*Math.PI/16;lines.push(9.9*Math.cos(theta)*Math.cos(phi),9.9*Math.sin(theta),9.9*Math.cos(theta)*Math.sin(phi));}}}
    const grid=new THREE.BufferGeometry();grid.setAttribute('position',new THREE.Float32BufferAttribute(lines,3));const wire=new THREE.LineSegments(grid,new THREE.LineBasicMaterial({color:0x90b5ad,transparent:true,opacity:.6}));root.add(wire);panorama.userData.grid=wire;
  }
  return {scene,root,target,distance,panorama,parts,
    highlight(step){for(const [part,nodes]of parts)for(const n of nodes){const m=n.material;if(m.userData.baseColor!==undefined)m.color.setHex(part===step?COLORS.highlight:m.userData.baseColor);}},
    dispose(){const geometries=new Set(),materials=new Set(),textures=new Set();scene.traverse(node=>{if(node.geometry)geometries.add(node.geometry);for(const mat of (Array.isArray(node.material)?node.material:[node.material]))if(mat){materials.add(mat);for(const value of Object.values(mat))if(value?.isTexture)textures.add(value);}});for(const texture of textures)texture.dispose();for(const geometry of geometries)geometry.dispose();for(const mat of materials)mat.dispose();scene.clear();return{geometries:geometries.size,materials:materials.size,textures:textures.size};}
  };
}

function svgNode(tag,attributes={},text){const n=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [key,value]of Object.entries(attributes))n.setAttribute(key,String(value));if(text!==undefined)n.textContent=text;return n;}
export function createDiagram(id,metadata){
  if(!SCENE_IDS.includes(id))throw new Error('Unknown installed scene.');
  const svg=svgNode('svg',{viewBox:'0 0 640 360',role:'img','aria-label':metadata.title,class:'ow3d-diagram'});svg.append(svgNode('title',{},metadata.title));
  const groups=new Map();function group(part){if(!groups.has(part)){const n=svgNode('g',{'data-part':part});groups.set(part,n);svg.append(n);}return groups.get(part);}
  function shape(part,tag,attributes){group(part).append(svgNode(tag,attributes));}
  if(id==='body-orientation'){
    shape('head','circle',{cx:320,cy:60,r:30});shape('head','path',{d:'M310 88 L330 88 L330 106 L310 106 Z'});
    shape('trunk','path',{d:'M275 105 Q320 91 365 105 L352 205 Q320 225 288 205 Z'});
    shape('arms','path',{d:'M275 111 L245 170 L230 228 M365 111 L395 170 L410 228',fill:'none','stroke-width':20,'stroke-linecap':'round'});
    shape('legs','path',{d:'M300 214 L294 310 L276 322 M340 214 L346 310 L364 322',fill:'none','stroke-width':24,'stroke-linecap':'round'});
  }else if(id==='shelter-frame'){
    shape('ground','path',{d:'M95 287 L390 331 L560 201 L270 160 Z'});
    shape('cover','path',{d:'M95 282 L225 80 L400 42 L560 197 L390 326 L225 80 Z'});
    shape('frame','path',{d:'M95 282 L225 80 L390 326 M270 160 L400 42 L560 197 M225 80 L400 42',fill:'none','stroke-width':9,'stroke-linecap':'round'});
  }else if(id==='knot-overhand'){
    shape('ends','path',{d:'M85 285 Q180 245 228 209 M410 139 Q480 105 555 75',fill:'none','stroke-width':17,'stroke-linecap':'round'});
    shape('loop','path',{d:'M228 209 C105 60 290 20 390 120 C490 220 315 330 235 220',fill:'none','stroke-width':17,'stroke-linecap':'round'});
    shape('crossing','path',{d:'M235 220 C195 165 320 105 410 139',fill:'none','stroke-width':17,'stroke-linecap':'round'});
  }else{
    for(let i=0;i<4;i++){shape('grid','rect',{x:20+i*150,y:35,width:150,height:285,fill:['#224e49','#355f74','#675844','#4a4b70'][i]});shape('grid','text',{x:95+i*150,y:186,'text-anchor':'middle',class:'ow3d-svg-label'});group('grid').lastChild.textContent=metadata.steps[i].title;}
    for(let x=20;x<=620;x+=75)shape('grid','path',{d:`M${x} 35 V320`,fill:'none',stroke:'#9cc2b7','stroke-width':1});
    for(let y=35;y<=320;y+=95)shape('grid','path',{d:`M20 ${y} H620`,fill:'none',stroke:'#9cc2b7','stroke-width':1});
  }
  const caption=svgNode('text',{x:20,y:26,class:'ow3d-svg-label'},metadata.steps[0].title);svg.append(caption);
  return {element:svg,highlight(step){for(const [part,node]of groups)node.classList.toggle('ow3d-highlight',part===step);caption.textContent=metadata.steps.find(item=>item.id===step)?.title||metadata.title;}};
}
