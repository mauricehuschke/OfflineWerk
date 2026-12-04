/* Local, on-demand Three.js views with an always-readable text/2D alternative. */
import {SCENE_IDS,createDiagram,createModel} from '/scene3d-models.js';

export const BUDGETS=Object.freeze({activeViewers:1,drawCalls:64,triangles:30000,canvasPixels:921600,canvasDimension:1280,pixelRatio:1,texturePixels:2097152,textureCount:1,maxFps:30});
const FILE_ID=/^file-[0-9a-f]{48}$/;
const labels={
 en:{examples:'3D examples',choose:'Choose an illustration',enable:'Enable 3D',text:'Use text and 2D',reset:'Reset view',left:'Turn left',right:'Turn right',up:'Look up',down:'Look down',closer:'Zoom in',farther:'Zoom out',ready:'Local 3D view ready.',textReady:'Text and 2D view. No graphics acceleration is needed.',loading:'Preparing the local view…',unsupported:'WebGL 2 is unavailable. Use the complete text and 2D view below.',budget:'This device or scene exceeds the rendering budget. Text and 2D remain available.',lost:'The graphics context was lost. Text and 2D remain available while the browser recovers.',restored:'The local 3D view has recovered.',failed:'3D could not be opened. Text and 2D remain available.',another:'Another illustration is using the single 3D viewer. This text and 2D view stays available.',closed:'3D resources released.',help:'Drag horizontally or vertically to turn. Keyboard: arrow keys turn, + and − zoom, Home resets, Escape returns to text and 2D. Nothing rotates automatically.',alternative:'Text and 2D alternative',step:'Inspection view',picture:'Reduced equirectangular panorama',pictureError:'The local panorama copy could not be opened. No original image or remote replacement was loaded.',source:'Local panorama loaded. Your original remains unchanged.',diagnostics:'Local rendering',frames:'frames',calls:'draw calls',triangles:'triangles',noHardware:'These examples do not establish hardware acceptance or reviewed practical/medical guidance.'},
 de:{examples:'3D-Beispiele',choose:'Darstellung wählen',enable:'3D einschalten',text:'Text und 2D verwenden',reset:'Ansicht zurücksetzen',left:'Nach links drehen',right:'Nach rechts drehen',up:'Nach oben schauen',down:'Nach unten schauen',closer:'Vergrößern',farther:'Verkleinern',ready:'Lokale 3D-Ansicht bereit.',textReady:'Text- und 2D-Ansicht. Grafikbeschleunigung ist nicht erforderlich.',loading:'Lokale Ansicht wird vorbereitet…',unsupported:'WebGL 2 ist nicht verfügbar. Verwende die vollständige Text- und 2D-Ansicht darunter.',budget:'Gerät oder Szene überschreiten die Darstellungsgrenzen. Text und 2D bleiben verfügbar.',lost:'Der Grafikkontext ist ausgefallen. Text und 2D bleiben verfügbar, während der Browser ihn wiederherstellt.',restored:'Die lokale 3D-Ansicht wurde wiederhergestellt.',failed:'3D konnte nicht geöffnet werden. Text und 2D bleiben verfügbar.',another:'Eine andere Darstellung verwendet die einzige 3D-Ansicht. Text und 2D bleiben hier verfügbar.',closed:'3D-Ressourcen freigegeben.',help:'Zum Drehen waagerecht oder senkrecht ziehen. Tastatur: Pfeiltasten drehen, + und − zoomen, Pos1 setzt zurück, Escape wechselt zu Text und 2D. Nichts dreht sich automatisch.',alternative:'Text- und 2D-Alternative',step:'Betrachtungsansicht',picture:'Verkleinertes equirektangulares Panorama',pictureError:'Die lokale Panoramakopie konnte nicht geöffnet werden. Weder das Originalbild noch ein Ersatz aus dem Internet wurden geladen.',source:'Lokales Panorama geladen. Dein Original bleibt unverändert.',diagnostics:'Lokale Darstellung',frames:'Bilder',calls:'Zeichenaufrufe',triangles:'Dreiecke',noHardware:'Diese Beispiele sind keine Hardwareabnahme und keine geprüfte praktische oder medizinische Anleitung.'}
};
let activeViewer=null,serial=0;
function node(tag,text,className){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(className)n.className=className;return n;}
function boundedJPEGDimensions(bytes){
 if(bytes.length<4||bytes[0]!==255||bytes[1]!==216)throw new Error('Invalid local JPEG.');
 let cursor=2;while(cursor+4<bytes.length){if(bytes[cursor++]!==255)throw new Error('Invalid JPEG marker.');while(bytes[cursor]===255)cursor++;const marker=bytes[cursor++];if(marker===217||marker===218)break;if(marker===1||marker>=208&&marker<=215)continue;const length=bytes[cursor]*256+bytes[cursor+1];if(length<2||cursor+length>bytes.length)break;if([192,193,194,195,197,198,199,201,202,203,205,206,207].includes(marker)){if(length<8)break;return{width:bytes[cursor+5]*256+bytes[cursor+6],height:bytes[cursor+3]*256+bytes[cursor+4]};}cursor+=length;}
 throw new Error('JPEG dimensions are missing.');
}
async function localPanorama(identity,api,signal){
 if(!FILE_ID.test(identity))throw new Error('Choose an indexed local panorama.');
 const meta=await api('/api/3d/panorama',{id:identity}),url='/stream/3d/'+identity;
 if(meta.id!==identity||meta.url!==url||!Number.isInteger(meta.width)||!Number.isInteger(meta.height)||meta.width!==meta.height*2||meta.width>2048||meta.height>1024||meta.width<2||!Number.isInteger(meta.bytes)||meta.bytes<1||meta.bytes>2097152)throw new Error('Invalid panorama budget.');
 await api('/api/media/session',{});
 const response=await fetch(url,{credentials:'same-origin',cache:'no-store',signal,redirect:'error'});
 if(!response.ok||response.headers.get('Content-Type')?.split(';')[0]!=='image/jpeg'||Number(response.headers.get('Content-Length'))!==meta.bytes)throw new Error('Local panorama unavailable.');
 const reader=response.body.getReader(),chunks=[];let total=0;
 try{for(;;){const {done,value}=await reader.read();if(done)break;total+=value.byteLength;if(total>meta.bytes||total>2097152)throw new Error('Panorama size limit.');chunks.push(value);}}catch(error){await reader.cancel();throw error;}finally{reader.releaseLock();}
 if(total!==meta.bytes)throw new Error('Incomplete panorama.');
 const bytes=new Uint8Array(total);let offset=0;for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.length;}
 const dimensions=boundedJPEGDimensions(bytes);if(dimensions.width!==meta.width||dimensions.height!==meta.height)throw new Error('Panorama dimensions changed.');
 const objectURL=URL.createObjectURL(new Blob([bytes],{type:'image/jpeg'})),image=new Image();image.decoding='async';image.src=objectURL;
 try{await image.decode();if(signal.aborted)throw new DOMException('Aborted','AbortError');return {image,objectURL,meta};}catch(error){URL.revokeObjectURL(objectURL);throw error;}
}

export async function mountScene(container,{sceneId='body-orientation',language='en',stepId,panoramaId,api,start3D=true}={}){
 if(!/^[a-z][a-z0-9-]{0,63}$/.test(sceneId)||!['en','de'].includes(language)||typeof api!=='function'||panoramaId!==undefined&&(sceneId!=='panorama-grid'||!FILE_ID.test(panoramaId)))throw new Error('Invalid installed scene request.');
 const w=labels[language],metadata=await api('/api/3d/scenes/'+sceneId+'?lang='+language);
 if(!container.isConnected)throw new DOMException('The scene destination was closed.','AbortError');
 if(metadata.id!==sceneId||metadata.language!==language||metadata.clinical_instruction!==false||!Array.isArray(metadata.steps)||!metadata.steps.length||metadata.steps.length>12)throw new Error('Incompatible scene metadata.');
 if(stepId!==undefined&&!metadata.steps.some(s=>s.id===stepId))throw new Error('Unknown inspection step.');
 if(!document.getElementById('ow3d-style')){const link=node('link');link.id='ow3d-style';link.rel='stylesheet';link.href='/scene3d.css';document.head.append(link);}
 const host=node('section',undefined,'ow3d'),name='ow3d-'+(++serial),life=new AbortController();host.dataset.sceneId=sceneId;container.append(host);
 const title=node('h2',metadata.title),summary=node('p',metadata.summary),notice=node('p',metadata.notice,'ow3d-notice'),status=node('p',w.textReady,'ow3d-status');status.setAttribute('role','status');status.setAttribute('aria-live','polite');
 const stage=node('div',undefined,'ow3d-stage');stage.hidden=true;
 const controls=node('div',undefined,'ow3d-controls'),steps=node('div',undefined,'ow3d-steps');steps.setAttribute('role','group');steps.setAttribute('aria-label',w.step);
 const help=node('p',w.help,'ow3d-help');help.id=name+'-help';
 const field = metadata.asset_kind === 'blender';
 let diagram;
 if (field) {
   const picture = node('img', undefined, 'ow3d-flat-photo');
   picture.src = '/field/' + sceneId + '.jpg';
   picture.alt = metadata.title;
   picture.width = 1600; picture.height = 1200;
   diagram = {element: picture, highlight() {}};
 } else {
   diagram = createDiagram(sceneId, metadata);
 }
 const fallback=node('div',undefined,'ow3d-fallback');fallback.append(node('h3',w.alternative),diagram.element);
 const text=node('div',undefined,'ow3d-text'),stepTitle=node('h3'),stepText=node('p');text.append(stepTitle,stepText);
 const diagnostic=node('details'),diagnosticTitle=node('summary',w.diagnostics),diagnosticText=node('p',undefined,'ow3d-inspection');diagnostic.append(diagnosticTitle,diagnosticText);
 host.append(title,summary,notice,status,stage,controls,steps,help,text,fallback,diagnostic);
 let renderer=null,model=null,camera=null,THREE=null,canvasLife=null,resize=null,visibility=null,photo=null,pendingContext=null;
 let mode='text',reason='textReady',disposed=false,lost=false,visible=true,epoch=0,frame=0,timer=0,lastDraw=0,restores=0;
 let yaw=0,pitch=.12,distance=5,fov=75,step=stepId||metadata.steps[0].id,target=null;
 let metrics={frames:0,drawCalls:0,triangles:0,geometries:0,textures:0,width:0,height:0,texturePixels:0,disposedGeometries:0,disposedMaterials:0,disposedTextures:0};
 function on(target,type,fn,options={}){target.addEventListener(type,fn,{...options,signal:life.signal});}
 function action(label,fn){const b=node('button',label,'secondary');b.type='button';on(b,'click',()=>Promise.resolve().then(fn).catch(()=>setStatus('failed')));return b;}
 function setStatus(key){reason=key;status.textContent=w[key]||w.failed;host.dataset.mode=mode;host.dataset.reason=key;}
 const enable=action(w.enable,()=>enable3D()),textButton=action(w.text,()=>release3D('textReady'));
 controls.append(enable,textButton);
 const turnButtons=[];for(const [label,dy,dp,dz]of [['left',-.14,0,0],['right',.14,0,0],['up',0,.12,0],['down',0,-.12,0],['closer',0,0,-1],['farther',0,0,1]]){const b=action(w[label],()=>move(dy,dp,dz));turnButtons.push(b);controls.append(b);}
 const reset=action(w.reset,()=>setStep(metadata.steps[0].id));controls.append(reset);
 const stepButtons=new Map();for(const item of metadata.steps){const b=action(item.title,()=>setStep(item.id));b.setAttribute('aria-pressed','false');steps.append(b);stepButtons.set(item.id,b);}
 function syncControls(){enable.disabled=disposed||mode==='webgl'||mode==='loading';textButton.disabled=disposed||mode==='text';for(const b of turnButtons)b.disabled=disposed||mode!=='webgl';reset.disabled=disposed;}
 function stopFrames(){if(frame)cancelAnimationFrame(frame);if(timer)clearTimeout(timer);frame=0;timer=0;}
 function requestRender(){if(disposed||mode!=='webgl'||lost||!visible||document.hidden||!host.isConnected||frame||timer)return;const wait=Math.max(0,1000/BUDGETS.maxFps-(performance.now()-lastDraw));if(wait>1)timer=setTimeout(()=>{timer=0;frame=requestAnimationFrame(draw);},wait);else frame=requestAnimationFrame(draw);}
 function updateCamera(){if(!camera||!model)return;if(sceneId==='panorama-grid'){camera.position.set(0,0,0);camera.fov=fov;camera.lookAt(Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),-Math.cos(yaw)*Math.cos(pitch));}else{camera.position.set(target.x+Math.sin(yaw)*Math.cos(pitch)*distance,target.y+Math.sin(pitch)*distance,target.z+Math.cos(yaw)*Math.cos(pitch)*distance);camera.lookAt(target);}camera.updateProjectionMatrix();}
 function resizeCanvas(){if(!renderer||!camera)return;const rect=stage.getBoundingClientRect();let width=Math.max(1,Math.min(BUDGETS.canvasDimension,Math.round(rect.width))),height=Math.max(1,Math.min(BUDGETS.canvasDimension,Math.round(rect.height)));if(width*height>BUDGETS.canvasPixels){const scale=Math.sqrt(BUDGETS.canvasPixels/(width*height));width=Math.floor(width*scale);height=Math.floor(height*scale);}renderer.setSize(width,height,false);camera.aspect=width/height;camera.updateProjectionMatrix();metrics.width=width;metrics.height=height;}
 function draw(){frame=0;if(disposed||mode!=='webgl'||lost||document.hidden||!visible)return;try{updateCamera();renderer.render(model.scene,camera);lastDraw=performance.now();const info=renderer.info;Object.assign(metrics,{frames:metrics.frames+1,drawCalls:info.render.calls,triangles:info.render.triangles,geometries:info.memory.geometries,textures:info.memory.textures});if(metrics.drawCalls>BUDGETS.drawCalls||metrics.triangles>BUDGETS.triangles||metrics.textures>BUDGETS.textureCount||metrics.width*metrics.height>BUDGETS.canvasPixels){release3D('budget');return;}diagnosticText.textContent=`${metrics.frames} ${w.frames} · ${metrics.drawCalls} ${w.calls} · ${metrics.triangles} ${w.triangles} · ${metrics.width} × ${metrics.height}`;}catch(_){release3D('failed');}}
 function move(dy,dp,dz){if(mode!=='webgl')return;yaw+=dy;pitch=Math.max(-1.35,Math.min(1.35,pitch+dp));if(sceneId==='panorama-grid')fov=Math.max(40,Math.min(100,fov+dz*5));else distance=Math.max(model.distance*.35,Math.min(model.distance*2,distance*Math.exp(dz*.12)));requestRender();}
 function setStep(identity){const selected=metadata.steps.find(item=>item.id===identity);if(!selected)throw new Error('Unknown inspection step.');step=identity;stepTitle.textContent=selected.title;stepText.textContent=selected.text;for(const [key,b]of stepButtons)b.setAttribute('aria-pressed',String(key===identity));diagram.highlight(identity);if(model){model.highlight(field ? selected.materials || [] : identity);target=model.target.clone();distance=model.distance;yaw=sceneId==='shelter-frame'?.55:0;pitch=sceneId==='panorama-grid'?0:.12;fov=75;if(field){yaw=identity==='side'?Math.PI/2:.45;pitch=identity==='below'?-1.12:.45;}if(sceneId==='body-orientation'){if(identity==='back')yaw=Math.PI;const focus={head:[2.68,1.9],trunk:[1.95,2.4],arms:[1.9,3.8],legs:[.85,2.6]}[identity];if(focus){target.y=focus[0];distance=focus[1];}}if(sceneId==='panorama-grid'){const direction={front:[0,0],right:[Math.PI/2,0],back:[Math.PI,0],left:[-Math.PI/2,0],up:[0,1.35],down:[0,-1.35]}[identity];[yaw,pitch]=direction;}requestRender();}}
 function release3D(why='textReady'){
  epoch++;stopFrames();if(pendingContext){pendingContext.getExtension('WEBGL_lose_context')?.loseContext();pendingContext=null;}canvasLife?.abort();canvasLife=null;resize?.disconnect();resize=null;visibility?.disconnect();visibility=null;
  if(model){const released=model.dispose();metrics.disposedGeometries+=released.geometries;metrics.disposedMaterials+=released.materials;metrics.disposedTextures+=released.textures;model=null;}
  if(renderer){renderer.dispose();if(!lost)renderer.forceContextLoss();renderer=null;}
  camera=null;target=null;lost=false;metrics.geometries=0;metrics.textures=0;metrics.texturePixels=0;stage.replaceChildren();stage.hidden=true;fallback.hidden=false;mode='text';if(activeViewer===controller)activeViewer=null;setStatus(why);syncControls();
 }
 async function enable3D(){
  if(disposed||mode==='loading'||mode==='webgl')return;if(activeViewer&&activeViewer!==controller)activeViewer.release3D('another');release3D('loading');activeViewer=controller;mode='loading';restores=0;setStatus('loading');syncControls();const current=++epoch;
  const canvas=node('canvas');canvas.tabIndex=0;canvas.setAttribute('role','img');canvas.setAttribute('aria-label',metadata.title);canvas.setAttribute('aria-describedby',help.id);
  let context;try{context=canvas.getContext('webgl2',{alpha:false,antialias:false,depth:true,stencil:false,powerPreference:'low-power',preserveDrawingBuffer:false});}catch(_){}
  if(!context){release3D('unsupported');return;}pendingContext=context;
  if(context.getParameter(context.MAX_TEXTURE_SIZE)<2048||context.getParameter(context.MAX_RENDERBUFFER_SIZE)<512){release3D('budget');return;}
  try{
   THREE=await import('/vendor/three/0.180.0/three.module.min.js');
   if(disposed||epoch!==current||!host.isConnected){context.getExtension('WEBGL_lose_context')?.loseContext();if(!disposed&&epoch===current)release3D('closed');return;}
   let fieldModel;
   if (field) {
     const {loadFieldModel} = await import('/field-model.js');
     fieldModel = await loadFieldModel(THREE, sceneId, life.signal);
     if (disposed || epoch !== current || !host.isConnected) {
       fieldModel.dispose();
       if (!disposed && epoch === current) release3D('closed');
       return;
     }
   }
   model = fieldModel || createModel(THREE, sceneId);
   renderer=new THREE.WebGLRenderer({canvas,context,alpha:false,antialias:false,powerPreference:'low-power'});pendingContext=null;renderer.setPixelRatio(BUDGETS.pixelRatio);renderer.shadowMap.enabled=false;renderer.outputColorSpace=THREE.SRGBColorSpace;
   camera=new THREE.PerspectiveCamera(45,1,.05,sceneId==='panorama-grid'?20:50);target=model.target.clone();
   if(photo){const texture=new THREE.Texture(photo.image);texture.colorSpace=THREE.SRGBColorSpace;texture.generateMipmaps=false;texture.minFilter=THREE.LinearFilter;texture.magFilter=THREE.LinearFilter;texture.needsUpdate=true;model.panorama.material.vertexColors=false;model.panorama.material.map=texture;model.panorama.material.needsUpdate=true;model.panorama.userData.grid.visible=false;metrics.texturePixels=photo.meta.width*photo.meta.height;}
   canvasLife=new AbortController();const listen=(type,fn,options={})=>canvas.addEventListener(type,fn,{...options,signal:canvasLife.signal});
   listen('webglcontextlost',event=>{event.preventDefault();lost=true;stopFrames();mode='context-lost';stage.hidden=true;fallback.hidden=false;setStatus('lost');syncControls();});
   listen('webglcontextrestored',()=>{if(disposed||!renderer)return;lost=false;if(++restores>2){release3D('failed');return;}mode='webgl';stage.hidden=false;fallback.hidden=true;resizeCanvas();setStatus('restored');syncControls();requestRender();});
   let drag=null;listen('pointerdown',event=>{if(event.button!==0)return;drag={id:event.pointerId,x:event.clientX,y:event.clientY};canvas.setPointerCapture(event.pointerId);canvas.focus({preventScroll:true});});
   listen('pointermove',event=>{if(!drag||drag.id!==event.pointerId)return;const dx=event.clientX-drag.x,dy=event.clientY-drag.y;drag.x=event.clientX;drag.y=event.clientY;move(dx*.006,-dy*.006,0);});
   listen('pointerup',()=>{drag=null;});listen('pointercancel',()=>{drag=null;});
   listen('keydown',event=>{const movement={ArrowLeft:[-.14,0,0],ArrowRight:[.14,0,0],ArrowUp:[0,.12,0],ArrowDown:[0,-.12,0],'+':[0,0,-1],'=':[0,0,-1],'-':[0,0,1]};if(movement[event.key]){event.preventDefault();move(...movement[event.key]);}else if(event.key==='Home'){event.preventDefault();setStep(metadata.steps[0].id);}else if(event.key==='Escape'){event.preventDefault();release3D('textReady');enable.focus();}});
   stage.replaceChildren(canvas);stage.hidden=false;fallback.hidden=true;mode='webgl';setStep(step);resizeCanvas();setStatus('ready');syncControls();
   resize=new ResizeObserver(()=>{if(mode==='webgl'){resizeCanvas();requestRender();}});resize.observe(stage);
   if('IntersectionObserver'in window){visibility=new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;if(visible)requestRender();else stopFrames();});visibility.observe(stage);}requestRender();
  }catch(_){if(epoch!==current){context.getExtension('WEBGL_lose_context')?.loseContext();return;}release3D('failed');}
 }
 function dispose(){if(disposed)return;release3D('closed');disposed=true;life.abort();observer.disconnect();if(photo){photo.image.removeAttribute('src');URL.revokeObjectURL(photo.objectURL);photo=null;}syncControls();if(host.ow3dController===controller)delete host.ow3dController;}
 const controller={setStep,enable3D,release3D,dispose,inspect(){return{sceneId,step,mode,reason,disposed,lost,restores,photoReady:!!photo,yaw,pitch,distance,fov,...metrics,pixelRatio:BUDGETS.pixelRatio,activeViewers:activeViewer?1:0};}};host.ow3dController=controller;
 const observer=new MutationObserver(()=>{if(!host.isConnected)dispose();});observer.observe(document.body,{childList:true,subtree:true});
 on(document,'visibilitychange',()=>{if(document.hidden)stopFrames();else requestRender();});on(window,'pagehide',dispose);
 setStep(step);syncControls();
 if(panoramaId){setStatus('loading');try{photo=await localPanorama(panoramaId,api,life.signal);if(disposed){URL.revokeObjectURL(photo.objectURL);photo=null;return controller;}photo.image.alt=w.picture;photo.image.className='ow3d-flat-photo';diagram.element.replaceWith(photo.image);summary.textContent=w.source;}catch(error){if(!disposed){setStatus('pictureError');enable.disabled=true;}return controller;}}
 if(start3D&&!disposed)await enable3D();return controller;
}

export default function registerThree(kit){
 const {ctx,local,el,api,showError}=kit;
 kit.register('three',async view=>{
  const data=await api('/api/3d/scenes?lang='+ctx.language),selection=el('label',local('Choose an illustration','Darstellung wählen')),select=el('select'),holder=el('div');select.setAttribute('aria-label',local('Choose an illustration','Darstellung wählen'));selection.append(select);view.append(el('p',local(labels.en.noHardware,labels.de.noHardware)),selection,holder);
  const fragment=new URLSearchParams(location.hash.slice(1));for(const scene of data.scenes){const option=el('option',scene.title);option.value=scene.id;select.append(option);}select.value=data.scenes.some(item=>item.id===fragment.get('scene'))?fragment.get('scene'):SCENE_IDS[0];
  let controller=null,generation=0;async function show(){const version=++generation;controller?.dispose();const target=el('div');holder.replaceChildren(target);const imageId=select.value==='panorama-grid'&&FILE_ID.test(fragment.get('panorama')||'')?fragment.get('panorama'):undefined;try{const next=await mountScene(target,{sceneId:select.value,language:ctx.language,panoramaId:imageId,api});if(version!==generation){next.dispose();target.remove();}else controller=next;}catch(error){if(version===generation&&error.name!=='AbortError')throw error;}}
  select.addEventListener('change',()=>show().catch(showError));await show();
 });
}
