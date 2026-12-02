/* Real local Python server, SQLite/Pillow image cache and Chromium WebGL2. */
'use strict';
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs/promises');
const {spawn}=require('node:child_process');
const readline=require('node:readline');
const {chromium}=require(require.resolve('playwright',{paths:[process.env.CODEX_PRIMARY_RUNTIME_NODE_MODULES||'',process.cwd()]}));
const root=path.resolve(__dirname,'..');
const source=`import json,sys,mimetypes
from urllib.parse import urlsplit
sys.path[:0]=['src','tests']
from test_scene3d import PanoramaFixture,SceneHandler
from offlinewerk.scene3d import STATIC_FILES
from offlinewerk.server import LocalServer,STATIC
from offlinewerk.manager import Manager
fixture=PanoramaFixture('runTest');fixture.setUp()
row=fixture.picture()
html=b'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>OfflineWerk local 3D verification</title><link rel="stylesheet" href="/dashboard.css"></head><body><main><h1>OfflineWerk 3D</h1><div id="holder"></div></main><script type="module" src="/scene3d-harness.js"></script></body></html>'
script=b'''import {mountScene} from '/scene3d-view.js';
const api=async(path,body)=>{const response=await fetch(path,{method:body===undefined?'GET':'POST',headers:{'X-Offlinewerk-Token':'scene3d-test-token',...(body===undefined?{}:{'Content-Type':'application/json'})},body:body===undefined?undefined:JSON.stringify(body),credentials:'same-origin'});const data=await response.json();if(!response.ok)throw new Error(data.error||'API failed');return data;};
window.sceneTest={ready:true,current:null,api,mountScene,async mount(id,options={}){this.current?.dispose();const holder=document.querySelector('#holder');holder.replaceChildren();this.current=await mountScene(holder,{sceneId:id,language:'en',api,...options});return this.current.inspect();}};
'''
class BrowserSceneHandler(SceneHandler):
 def _authorize(self,require_token=True,mutate=False):
  if urlsplit(self.path).path.startswith('/stream/3d/') and self.headers.get('Cookie')=='offlinewerk-media=fixture-read-only': require_token=False
  return super()._authorize(require_token,mutate)
 def do_GET(self):
  path=urlsplit(self.path).path
  if path in STATIC_FILES or path in ('/scene3d-test','/scene3d-harness.js'):
   self._authorize(require_token=False)
   if path=='/scene3d-test': data,mime=html,'text/html; charset=utf-8'
   elif path=='/scene3d-harness.js': data,mime=script,'text/javascript; charset=utf-8'
   else:
    file=STATIC/STATIC_FILES[path];data=file.read_bytes();mime=mimetypes.guess_type(file)[0] or 'text/plain'
   self._headers(200,mime,len(data));self.end_headers();self.wfile.write(data);return
  return super().do_GET()
 def _post(self,path,body):
  if path=='/api/media/session':
   data=b'{}';self._headers(200,length=len(data));self.send_header('Set-Cookie','offlinewerk-media=fixture-read-only; HttpOnly; SameSite=Strict; Path=/stream/');self.end_headers();self.wfile.write(data);return
  return super()._post(path,body)
server=LocalServer(0,Manager(storage_factory=lambda:fixture.storage),'scene3d-test-token');server.RequestHandlerClass=BrowserSceneHandler
print(json.dumps({'port':server.server_address[1],'panorama':row['id']}),flush=True)
try: server.serve_forever()
finally: server.server_close();fixture.doCleanups()
`;

(async()=>{
 const child=spawn('python3',['-u','-c',source],{cwd:root,env:process.env,stdio:['ignore','pipe','pipe']});
 let stderr='';child.stderr.on('data',data=>stderr+=data);
 const started=await new Promise((resolve,reject)=>{const reader=readline.createInterface({input:child.stdout});reader.once('line',line=>{try{resolve(JSON.parse(line));}catch(error){reject(error);}});child.once('exit',()=>reject(new Error(stderr)));});
 let browser;
 try{
  browser=await chromium.launch({...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  const context=await browser.newContext({locale:'en-GB',viewport:{width:1100,height:1000},deviceScaleFactor:2}),external=[],errors=[];
  await context.route('**/*',route=>{const url=new URL(route.request().url());if(!['127.0.0.1','localhost'].includes(url.hostname)){external.push(url.href);return route.abort();}return route.continue();});
  const page=await context.newPage();page.on('pageerror',error=>errors.push(error.message));
  const base=`http://127.0.0.1:${started.port}`;
  await page.goto(base+'/scene3d-test');await page.waitForFunction(()=>window.sceneTest?.ready);
  const ready=()=>page.waitForFunction(()=>window.sceneTest.current?.inspect().mode==='webgl'&&window.sceneTest.current.inspect().frames>0);
  const inspect=()=>page.evaluate(()=>window.sceneTest.current.inspect());
  const observed={};
  for(const id of ['body-orientation','shelter-frame','knot-overhand','panorama-grid']){
   await page.evaluate(id=>window.sceneTest.mount(id),id);await ready();
   const state=await inspect();observed[id]=state;
   assert.ok(state.drawCalls>0&&state.drawCalls<=64,id+' draw budget');assert.ok(state.triangles>0&&state.triangles<=30000,id+' triangle budget');
   assert.ok(state.width*state.height<=921600,id+' canvas budget');assert.equal(state.pixelRatio,1);assert.equal(state.textures,0);
   const attributes=await page.locator('.ow3d canvas').evaluate(canvas=>canvas.getContext('webgl2').getContextAttributes());
   assert.equal(attributes.antialias,false);assert.equal(attributes.preserveDrawingBuffer,false);
   await page.waitForTimeout(150);const quiet=await inspect();await page.waitForTimeout(250);assert.equal((await inspect()).frames,quiet.frames,'Idle scene has no continuous render loop');
  }
  await page.evaluate(()=>window.sceneTest.mount('body-orientation'));await ready();
  const before=await inspect();await page.locator('.ow3d canvas').focus();await page.keyboard.press('ArrowRight');
  await page.waitForFunction(previous=>window.sceneTest.current.inspect().frames>previous,before.frames);
  assert.notEqual((await inspect()).yaw,before.yaw);
  await page.keyboard.press('+');await page.waitForFunction(previous=>window.sceneTest.current.inspect().distance<previous,before.distance);
  await page.keyboard.press('Home');assert.equal((await inspect()).step,'overview');
  await page.getByRole('button',{name:'Head',exact:true}).click();assert.equal((await inspect()).step,'head');
  assert.equal(await page.locator('.ow3d-text h3').textContent(),'Head');
  await page.locator('.ow3d canvas').focus();const rapid=await inspect();
  await page.locator('.ow3d canvas').evaluate(canvas=>{for(let i=0;i<100;i++)canvas.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));});
  await page.waitForTimeout(180);assert.ok((await inspect()).frames-rapid.frames<=6,'Input updates coalesce within the 30 fps budget');
  await page.evaluate(()=>{const gl=document.querySelector('.ow3d canvas').getContext('webgl2');window.contextLoss=gl.getExtension('WEBGL_lose_context');if(!window.contextLoss)throw new Error('Context-loss extension required for this acceptance test.');window.contextLoss.loseContext();});
  await page.waitForFunction(()=>window.sceneTest.current.inspect().mode==='context-lost');
  assert.equal(await page.locator('.ow3d-fallback').isVisible(),true);assert.equal(await page.locator('.ow3d-text h3').textContent(),'Head');
  await page.evaluate(()=>new Promise(resolve=>setTimeout(()=>{window.contextLoss.restoreContext();resolve();},150)));
  await ready();assert.equal((await inspect()).restores,1);
  await page.locator('.ow3d canvas').focus();await page.keyboard.press('Escape');
  const released=await inspect();assert.equal(released.mode,'text');assert.ok(released.disposedGeometries>0&&released.disposedMaterials>0);assert.equal(released.geometries,0);assert.equal(await page.locator('.ow3d canvas').count(),0);
  await page.getByRole('button',{name:'Enable 3D',exact:true}).click();await ready();
  await page.evaluate(async()=>{const holder=document.createElement('div');holder.id='second';document.querySelector('main').append(holder);window.secondScene=await window.sceneTest.mountScene(holder,{sceneId:'shelter-frame',api:window.sceneTest.api});});
  await page.waitForFunction(()=>window.secondScene.inspect().frames>0);assert.equal((await inspect()).reason,'another');assert.equal(await page.locator('.ow3d canvas').count(),1);
  await page.evaluate(()=>document.querySelector('#second').remove());await page.waitForFunction(()=>window.secondScene.inspect().disposed);assert.equal(await page.locator('.ow3d canvas').count(),0);
  await page.evaluate(id=>window.sceneTest.mount('panorama-grid',{panoramaId:id}),started.panorama);await ready();
  const panorama=await inspect();assert.equal(panorama.photoReady,true);assert.equal(panorama.texturePixels,2048*1024);assert.equal(panorama.textures,1);assert.ok(panorama.triangles<=30000);
  await fs.mkdir(path.join(root,'artifacts'),{recursive:true});await page.screenshot({path:path.join(root,'artifacts/m8-panorama.png'),fullPage:true});
  await page.getByRole('button',{name:'Use text and 2D',exact:true}).click();assert.equal((await inspect()).disposedTextures,1);assert.equal((await inspect()).textures,0);
  assert.equal(await page.locator('.ow3d-flat-photo').evaluate(image=>image.naturalWidth),2048);
  await page.evaluate(()=>window.sceneTest.mount('body-orientation',{language:'de'}));await ready();await page.getByRole('button',{name:'Beine',exact:true}).click();assert.equal((await inspect()).step,'legs');
  await page.setViewportSize({width:390,height:844});await page.waitForTimeout(120);assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Mobile layout has no horizontal overflow');
  await page.screenshot({path:path.join(root,'artifacts/m8-body-de.png'),fullPage:true});
  const rejected=await page.evaluate(async()=>{try{await window.sceneTest.mountScene(document.querySelector('#holder'),{sceneId:'panorama-grid',panoramaId:'https://remote.example/photo.jpg',api:window.sceneTest.api});return false;}catch(_){return true;}});assert.equal(rejected,true);
  const detached=await page.evaluate(async()=>{try{await window.sceneTest.mountScene(document.createElement('div'),{sceneId:'shelter-frame',api:window.sceneTest.api});return false;}catch(error){return error.name==='AbortError';}});assert.equal(detached,true,'Closed destinations do not allocate orphaned renderers');
  const fallback=await context.newPage();fallback.on('pageerror',error=>errors.push(error.message));
  await fallback.addInitScript(()=>{const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){return type==='webgl2'?null:original.call(this,type,...args);};});
  await fallback.goto(base+'/scene3d-test');await fallback.waitForFunction(()=>window.sceneTest?.ready);await fallback.evaluate(()=>window.sceneTest.mount('shelter-frame'));
  assert.equal(await fallback.evaluate(()=>window.sceneTest.current.inspect().reason),'unsupported');assert.equal(await fallback.locator('.ow3d-diagram').isVisible(),true);
  await fallback.getByRole('button',{name:'Cover',exact:true}).click();assert.equal(await fallback.locator('.ow3d-text h3').textContent(),'Cover');assert.equal(await fallback.locator('.ow3d-diagram [data-part=cover]').getAttribute('class'),'ow3d-highlight');
  await fallback.evaluate(id=>window.sceneTest.mount('panorama-grid',{panoramaId:id}),started.panorama);assert.equal(await fallback.locator('.ow3d-flat-photo').isVisible(),true);assert.equal(await fallback.locator('.ow3d canvas').count(),0);
  await fallback.screenshot({path:path.join(root,'artifacts/m8-no-webgl.png'),fullPage:true});
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
  console.log(JSON.stringify({result:'passed',scenes:Object.fromEntries(Object.entries(observed).map(([id,value])=>[id,{drawCalls:value.drawCalls,triangles:value.triangles,canvas:[value.width,value.height]}])),panorama:{pixels:panorama.texturePixels,textures:panorama.textures},verified:['real WebGL2 draw','keyboard and EN/DE','idle/on-demand and pixel/geometry budgets','actual context loss/restore','resource disposal and single active viewer','real HDD-derived local panorama','WebGL2 refusal and complete text/SVG fallback','mobile layout','no external requests'],hardwareAcceptance:false},null,2));
 }finally{if(browser)await browser.close();child.kill('SIGTERM');}
})().catch(error=>{console.error(error);process.exitCode=1;});
