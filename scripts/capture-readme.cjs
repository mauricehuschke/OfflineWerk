/* Genuine browser screenshots against the unchanged local application. */
'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs/promises');
const crypto = require('node:crypto');
const {spawn,execFileSync} = require('node:child_process');
const readline = require('node:readline');
const modulePaths=[process.env.OFFLINEWERK_PLAYWRIGHT_MODULES||'',process.env.CODEX_PRIMARY_RUNTIME_NODE_MODULES||'',process.cwd()];
const {chromium} = require(require.resolve('playwright',{paths:modulePaths}));
const playwrightVersion=require(require.resolve('playwright/package.json',{paths:modulePaths})).version;
const root=path.resolve(__dirname,'..'), destination=path.join(root,'docs/images/apps');
const viewport={width:1366,height:900};
const sha256=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
async function productFingerprint(){
  const files=execFileSync('git',['ls-files','-z','src','profiles','catalogs','packaging'],{cwd:root}).toString().split('\0').filter(Boolean);
  const hash=crypto.createHash('sha256');
  for(const name of files){hash.update(name+'\0');hash.update(await fs.readFile(path.join(root,name)));}
  return hash.digest('hex');
}
(async()=>{
  await fs.mkdir(destination,{recursive:true});
  const before=await productFingerprint(), sourceSHA=execFileSync('git',['rev-parse','HEAD'],{cwd:root}).toString().trim();
  const child=spawn(process.env.PYTHON||'python3',['-u','scripts/readme-demo.py'],{cwd:root,env:process.env,stdio:['ignore','pipe','pipe']});
  let stderr=''; child.stderr.on('data',data=>stderr+=data);
  const reader=readline.createInterface({input:child.stdout});
  const backendExternal=[];
  let backendSummary=false;
  reader.on('line',line=>{try{const value=JSON.parse(line);if(value.backend_external_request)backendExternal.push(value.backend_external_request);if(Array.isArray(value.backend_external_requests)){backendSummary=true;}}catch(_){}});
  const started=await new Promise((resolve,reject)=>{
    reader.once('line',line=>{try{resolve(JSON.parse(line));}catch(error){reject(error);}});
    child.once('exit',code=>reject(new Error('Demo server exited '+code+'\n'+stderr)));
  });
  const external=[], requests=[], errors=[], screenshots=[];
  const browserArgs=['--no-sandbox','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'];
  let browser;
  let stopped=false;
  async function stopServer(){
    if(stopped)return;
    const exited=new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>reject(new Error('Demo server shutdown timed out.')),10000);
      child.once('exit',code=>{clearTimeout(timer);code===0?resolve():reject(new Error('Demo server exit '+code+'\n'+stderr));});
    });
    child.kill('SIGTERM');await exited;stopped=true;
  }
  try{
    browser=await chromium.launch({...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),headless:true,args:browserArgs});
    for(const language of ['en','de']){
      const context=await browser.newContext({locale:language==='de'?'de-DE':'en-GB',viewport,colorScheme:'light',reducedMotion:'reduce'});
      const origin=`http://127.0.0.1:${started.port}`;
      await context.route('**/*',route=>{
        const url=new URL(route.request().url());
        if(url.origin!==origin){external.push({language,url:url.href});return route.abort();}
        requests.push({language,method:route.request().method(),path:url.pathname});
        return route.continue();
      });
      const page=await context.newPage();
      page.on('pageerror',error=>errors.push({language,message:error.message}));
      await page.goto(origin+'/#token='+started.token);
      await page.locator('#view h1').waitFor();
      await page.waitForFunction(()=>document.querySelector('#navigation')?.children.length>10);
      async function open(id,heading){
        await page.goto(origin+'/dashboard#app='+id);
        await page.getByRole('heading',{name:heading,exact:true}).first().waitFor();
        await page.waitForLoadState('networkidle');
      }
      async function capture(name,{focus=null}={}){
        await page.evaluate(()=>document.fonts.ready);
        if(focus)await focus.evaluate(element=>element.scrollIntoView({block:'start'}));
        else await page.evaluate(()=>window.scrollTo(0,0));
        await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
        let playback=null;
        if(name==='media')playback=await page.locator('video').evaluate(async video=>{
          await video.play();
          await new Promise((resolve,reject)=>{
            const timer=setTimeout(()=>reject(new Error('No decoded video frame presented.')),5000);
            video.requestVideoFrameCallback(()=>{clearTimeout(timer);resolve();});
          });
          video.pause();
          return {duration:video.duration,position:video.currentTime,width:video.videoWidth,height:video.videoHeight,
                  frames:video.getVideoPlaybackQuality().totalVideoFrames,error:video.error?.code||null};
        });
        const file=name+(language==='de'?'.de':'')+'.png';
        await page.screenshot({path:path.join(destination,file),fullPage:false});
        const data=await fs.readFile(path.join(destination,file));
        const scenes=await page.locator('.ow3d').evaluateAll(nodes=>nodes.map(node=>{
          const scene=node.ow3dController?.inspect();if(!scene)return null;
          const gl=node.querySelector('canvas')?.getContext('webgl2');
          const extension=gl?.getExtension('WEBGL_debug_renderer_info');
          return {...scene,actual_renderer:gl?gl.getParameter(extension?extension.UNMASKED_RENDERER_WEBGL:gl.RENDERER):null};
        }).filter(Boolean));
        const scroll=await page.evaluate(()=>({x:scrollX,y:scrollY}));
        screenshots.push({file,language,view:name,viewport,scroll,bytes:data.length,sha256:sha256(data),scenes,playback,
                          url:'/dashboard'+new URL(page.url()).hash});
        console.log('Captured '+file);
      }
      await open('dashboard',language==='de'?'Was du aufbewahrst. Wenn du es brauchst.':'Everything you keep. Ready when you need it.');
      await capture('dashboard');
      await open('knowledge',language==='de'?'Wissen':'Knowledge');
      await capture('knowledge');
      await open('maps',language==='de'?'Karten':'Maps');
      await capture('maps');
      await open('files',language==='de'?'Dateien':'Files');
      await page.getByLabel(language==='de'?'Bibliotheksordner':'Library folder',{exact:true}).selectOption('library');
      await page.locator('.file-list > li').filter({has:page.getByText('documents',{exact:true})})
        .getByRole('button',{name:language==='de'?'Ordner öffnen':'Open folder',exact:true}).click();
      const fileRow=page.locator('.file-list > li').filter({has:page.getByText('DEMO-household-notes.txt',{exact:true})});
      await fileRow.getByRole('button',{name:language==='de'?'Öffnen':'Open',exact:true}).click();
      await page.locator('pre').filter({hasText:'SYNTHETIC DEMO FILE'}).waitFor();
      await capture('files');
      await open('media',language==='de'?'Medien':'Media');
      await page.getByLabel(language==='de'?'Medientyp':'Media type',{exact:true}).selectOption('video');
      const videoTile=page.locator('section').filter({has:page.getByRole('heading',{name:'DEMO-generated-test-pattern.webm',exact:true})}).last();
      await videoTile.getByRole('button',{name:language==='de'?'Öffnen':'Open',exact:true}).click();
      await page.waitForFunction(()=>Number.isFinite(document.querySelector('video')?.duration));
      await page.locator('video').evaluate(async video=>{video.currentTime=2;await video.play();video.pause();});
      await page.waitForFunction(()=>document.querySelector('video')?.readyState>=2);
      const videoPlayer=page.locator('section').filter({has:page.locator('video')}).last();
      await capture('media',{focus:videoPlayer});
      await open('cloud','Cloud2OfflineWerk');
      await capture('cloud');
      await open('imports',language==='de'?'Google-Photos-Exporte':'Google Photos exports');
      await page.getByLabel(language==='de'?'Importkonto-Kennung':'Import account ID',{exact:true}).fill('photos-demo');
      await page.getByLabel(language==='de'?'Exportkennung':'Export ID',{exact:true}).fill('demo-baseline');
      await page.getByLabel(language==='de'?'Absolute Archivpfade, eine Zeile pro Teil; optional Teilnummer|Pfad':'Absolute archive paths, one per line; optionally part|path',{exact:true}).fill('1|'+started.archive);
      await page.getByLabel(language==='de'?'Vom Export angegebene Gesamtzahl der Teile':'Total parts declared by the export',{exact:true}).fill('1');
      await page.getByLabel(language==='de'?'Gewählter Google-Photos-Umfang':'Selected Google Photos scope',{exact:true}).selectOption('selected-albums');
      await page.getByLabel(language==='de'?'Ich habe den Exportumfang geprüft und alle angegebenen Teile heruntergeladen':'I checked the export scope and downloaded all declared parts',{exact:true}).check();
      await page.getByRole('button',{name:language==='de'?'Importstand aktualisieren':'Refresh import state',exact:true}).click();
      const imported=page.getByRole('heading',{name:language==='de'?'Lokaler Importstand':'Local import state',exact:true});
      await page.getByText(language==='de'?'Deklarierter Export lokal geprüft':'Declared export verified locally',{exact:true}).waitFor();
      await capture('imports',{focus:imported});
      for(const [id,guide,lesson,en,de] of [
        ['preparedness','guide-preparedness-basics','household-outage-plan','Make a household outage plan','Einen Haushaltsplan für Ausfälle erstellen'],
        ['outdoors','guide-outdoors-basics','tent-and-tarp-practice','Set up a tent or low practice tarp','Zelt oder niedriges Übungstarp aufbauen'],
        ['repair','guide-repair-basics','equipment-triage','Inspect and document equipment safely','Geräte sicher prüfen und dokumentieren'],
      ]){
        await open(id+'&guide='+guide+'&lesson='+lesson+'&mode=learning',language==='de'?de:en);
        await page.getByLabel(language==='de'?'Ich habe diesen Schritt geübt':'I practised this step',{exact:true}).first().waitFor();
        assert.ok(await page.getByLabel(language==='de'?'Ich habe diesen Schritt geübt':'I practised this step',{exact:true}).first().isChecked(),'Practice is loaded from the real SQLite record.');
        await capture(id,{focus:page.getByRole('heading',{name:language==='de'?de:en,exact:true})});
      }
      await open('first-aid',language==='de'?'Erste Hilfe':'First aid');
      await page.getByText(language==='de'?'Es ist keine unabhängig freigegebene medizinische Ausgabe verfügbar.':'No independently approved clinical edition is available.',{exact:true}).waitFor();
      await capture('firstaid');
      await open('three',language==='de'?'3D-Beispiele':'3D examples');
      await page.locator('.ow3d[data-mode="webgl"]').waitFor();
      await page.waitForFunction(()=>document.querySelector('.ow3d')?.ow3dController?.inspect().frames>0);
      await page.locator('.ow3d').evaluate(element=>element.scrollIntoView({block:'start'}));
      const previousFrame=await page.locator('.ow3d').evaluate(element=>element.ow3dController.inspect().frames);
      await page.getByRole('button',{name:language==='de'?'Arme':'Arms',exact:true}).click();
      await page.waitForFunction(previous=>{const state=document.querySelector('.ow3d')?.ow3dController?.inspect();return state.step==='arms'&&state.frames>previous;},previousFrame);
      await capture('three',{focus:page.locator('.ow3d')});
      await open('updates','Updates');
      await page.getByRole('heading',{name:language==='de'?'Updates von GitHub':'Updates from GitHub',exact:true}).waitFor();
      await capture('updates');
      await open('setup',language==='de'?'Datenplatte':'Data drive');
      await page.getByRole('heading',{name:language==='de'?'Portabler Zugangstresor':'Portable credential vault',exact:true}).waitFor();
      await capture('storage');
      await context.close();
    }
    assert.deepEqual(external,[],'Every external request is blocked and fails the capture.');
    assert.deepEqual(errors,[],'No unhandled UI errors.');
    await stopServer();
    assert.ok(backendSummary,'Backend network guard completed its audit.');
    assert.deepEqual(backendExternal,[],'Backend non-loopback requests are forbidden.');
    assert.equal(await productFingerprint(),before,'Product source bytes changed during capture.');
    const {token,port,archive,...fixture}=started;
    const provenance={schema_version:1,captured_at:new Date().toISOString(),source_sha:sourceSHA,
      product_tree_sha256:before,product_paths:['src','profiles','catalogs','packaging'],
      browser:{name:'Chromium',version:browser.version(),playwright_version:playwrightVersion,headless:true,args:browserArgs,rendering:'SwiftShader software WebGL; not a physical GPU'},
      viewport,fixture,screenshots,external_requests:external,backend_external_requests:backendExternal,local_requests:requests,ui_errors:errors,
      limits:['Source checkout, not an installed distribution or physical USB drive.',
              'No real cloud account, native Kiwix archive, world map archive, VLC process or hardware acceptance.',
              'Practice guides retain their original-draft status; no independently approved clinical guide is added.',
              'No DOM edits, CSS injections, response substitutions or image retouching.'],
      scripts:await Promise.all(['scripts/capture-readme.cjs','scripts/readme-demo.py'].map(async file=>({file,sha256:sha256(await fs.readFile(path.join(root,file)))})))};
    await fs.writeFile(path.join(destination,'capture-provenance.json'),JSON.stringify(provenance,null,2)+'\n');
  }finally{
    if(browser)await browser.close();
    if(!stopped){try{await stopServer();}catch(error){console.error(error);}}
    reader.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
