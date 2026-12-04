/* Real server + real SQLite, with a disposable injected USB volume identity. */
'use strict';
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs/promises');
const {spawn}=require('node:child_process');
const readline=require('node:readline');
const {chromium}=require(require.resolve('playwright',{paths:[process.env.CODEX_PRIMARY_RUNTIME_NODE_MODULES||'',process.cwd()]}));
const root=path.resolve(__dirname,'..');
const source=`import json,sys
sys.path[:0]=['src','tests']
from test_storage import VolumeFixture
from offlinewerk.config import save_config
from offlinewerk.manager import Manager
from offlinewerk.server import LocalServer
from unittest import mock
from types import SimpleNamespace
space=mock.patch('offlinewerk.storage.shutil.disk_usage',return_value=SimpleNamespace(total=200*1024**3,free=100*1024**3,used=100*1024**3));space.start()
fixture=VolumeFixture('runTest');fixture.setUp()
import wave,math,struct
music=fixture.storage.safe_path('library/music');music.mkdir(parents=True,exist_ok=True)
with wave.open(str(music/'offline-test.wav'),'wb') as audio:
 audio.setparams((1,2,8000,0,'NONE','not compressed'));audio.writeframes(b''.join(struct.pack('<h',int(2000*math.sin(2*math.pi*220*i/8000))) for i in range(8000*12)))
fixture.storage.safe_path('work/read-me.txt').write_text('<script>literal preview</script>')
import io,zipfile
from PIL import Image
photo=io.BytesIO();Image.new('RGB',(32,16),(40,120,90)).save(photo,format='PNG')
archive_path=fixture.storage.safe_path('work/takeout-browser-001.zip')
with zipfile.ZipFile(archive_path,'w') as archive:
 archive.writestr('Takeout/Google Photos/Photos from 2026/picture.png',photo.getvalue())
 archive.writestr('Takeout/Google Photos/Photos from 2026/picture.png.json',json.dumps({'title':'picture.png','photoTakenTime':{'timestamp':'1767225600'}}))

host=fixture.base/'host.json';save_config(fixture.storage,host)
server=LocalServer(0,Manager(host,storage_factory=lambda:fixture.storage,volumes=lambda:[]),'browser-test-local-session')
print(json.dumps({'port':server.server_address[1],'token':server.token,'archive':str(archive_path)}),flush=True)
try: server.serve_forever()
finally: server.server_close();fixture.doCleanups()
`;
(async()=>{
 const child=spawn('python3',['-u','-c',source],{cwd:root,env:process.env,stdio:['ignore','pipe','pipe']});
 let stderr='';child.stderr.on('data',d=>stderr+=d);
 const started=await new Promise((resolve,reject)=>{const reader=readline.createInterface({input:child.stdout});reader.once('line',line=>{try{resolve(JSON.parse(line));}catch(e){reject(e);}});child.once('exit',()=>reject(new Error(stderr)));});
 let browser;
 try{
  browser=await chromium.launch({...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{}),headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
  const context=await browser.newContext({locale:'en-GB',viewport:{width:1366,height:900}}),errors=[],external=[];
  await context.route('**/*',route=>{const url=new URL(route.request().url());if(!['127.0.0.1','localhost'].includes(url.hostname)){external.push(url.origin);return route.abort();}return route.continue();});
  const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));
  await page.goto(`http://127.0.0.1:${started.port}/#token=${started.token}`);
  await page.getByRole('heading',{name:'Everything you keep. Ready when you need it.'}).waitFor();
  assert.equal(new URL(page.url()).hash,'');
  await page.getByRole('button',{name:'Prepare application data',exact:true}).click();
  await page.getByText('Application data is ready.',{exact:true}).waitFor();
  await page.locator('#navigation').getByRole('link',{name:'Knowledge',exact:true}).click();
  await page.getByLabel('Title',{exact:true}).fill('Water <img src=x onerror=alert(1)>');
  await page.getByLabel('Note',{exact:true}).fill('My local checklist');
  await page.getByRole('button',{name:'Save',exact:true}).click();
  await page.getByRole('heading',{name:'Water <img src=x onerror=alert(1)>',exact:true}).waitFor();
  assert.equal(await page.locator('.record img').count(),0);
  await page.reload();
  await page.getByRole('heading',{name:'Water <img src=x onerror=alert(1)>',exact:true}).waitFor();
  await page.locator('#navigation').getByRole('link',{name:'Overview',exact:true}).click();
  await page.getByLabel('Search your saved records',{exact:true}).fill('water');
  await page.getByRole('button',{name:'Search',exact:true}).click();
  await page.getByRole('heading',{name:'Water <img src=x onerror=alert(1)>',exact:true}).waitFor();
  await page.locator('#navigation').getByRole('link',{name:'Data drive',exact:true}).click();
  await page.getByRole('heading',{name:'Portable credential vault',exact:true}).waitFor();
  await page.getByLabel('Passphrase',{exact:true}).fill('browser acceptance passphrase');
  await page.getByLabel('Repeat passphrase',{exact:true}).fill('browser acceptance passphrase');
  await page.getByRole('button',{name:'Create vault',exact:true}).click();
  await page.getByText('Unlocked in this session.',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Lock vault',exact:true}).click();
  await page.getByText('Locked.',{exact:true}).waitFor();
  await page.getByLabel('Passphrase',{exact:true}).fill('browser acceptance passphrase');
  await page.getByRole('button',{name:'Unlock',exact:true}).click();
  await page.getByText('Unlocked in this session.',{exact:true}).waitFor();
  await page.locator('#navigation').getByRole('link',{name:'Overview',exact:true}).click();
  await page.locator('#navigation').getByRole('link',{name:'Updates',exact:true}).click();
  await page.getByRole('heading',{name:'Release trust',exact:true}).waitFor();
  await page.getByText('Running from a source checkout. These declarations are not installed Debian package evidence.',{exact:true}).waitFor();
  await page.getByText('Show component versions',{exact:true}).click();
  assert.equal(await page.locator('#view details li').count(),18);
  assert.equal(await page.getByRole('button',{name:'Apply verified bundle',exact:true}).isDisabled(),true);
  await page.getByText('No approved publisher key is enrolled.',{exact:false}).waitFor();
  assert.equal(await page.getByLabel('Release channel',{exact:true}).inputValue(),'stable');
  assert.equal(await page.getByLabel('Automatic updates',{exact:true}).inputValue(),'check');
  assert.equal(await page.getByLabel('Check interval in hours',{exact:true}).inputValue(),'24');
  assert.equal(await page.getByRole('button',{name:'Check for updates',exact:true}).isDisabled(),true);
  await page.getByLabel('Release channel',{exact:true}).selectOption('preview');
  await page.getByLabel('Automatic updates',{exact:true}).selectOption('manual');
  await page.getByLabel('Check interval in hours',{exact:true}).fill('12');
  const savedPolicy=page.waitForResponse(response=>response.url().endsWith('/api/components/policy')&&response.request().method()==='GET');
  await page.getByRole('button',{name:'Save update settings',exact:true}).click();
  await savedPolicy;
  await page.reload();
  await page.getByRole('heading',{name:'Updates from GitHub',exact:true}).waitFor();
  assert.equal(await page.getByLabel('Release channel',{exact:true}).inputValue(),'preview');
  assert.equal(await page.getByLabel('Automatic updates',{exact:true}).inputValue(),'manual');
  assert.equal(await page.getByLabel('Check interval in hours',{exact:true}).inputValue(),'12');
  await page.getByRole('heading',{name:'System and native applications',exact:true}).waitFor();
  await page.getByRole('button',{name:'Create installation report',exact:true}).click();
  await page.getByText('Some checks failed, were unavailable or have not been performed.',{exact:true}).waitFor();
  const downloaded=page.waitForEvent('download');
  await page.getByRole('button',{name:'Download report as JSON',exact:true}).click();
  const reportDownload=await downloaded;
  const observation=JSON.parse(await fs.readFile(await reportDownload.path(),'utf8'));
  assert.equal(observation.acceptance_complete,false);
  assert.equal(observation.public_release_approved,false);
  assert.equal(observation.configuration_changes_applied,false);
  assert.ok(observation.checks.some(item=>item.id==='installed-components'&&item.result==='failed'));
  assert.equal(JSON.stringify(observation).includes(started.token),false);
  await fs.mkdir(path.join(root,'artifacts'),{recursive:true});
  await page.screenshot({path:path.join(root,'artifacts/m10-updates-report.png'),fullPage:true});
  await page.locator('#navigation').getByRole('link',{name:'Cloud2OfflineWerk',exact:true}).click();
  await page.getByRole('heading',{name:'Add a connection',exact:true}).waitFor();
  await page.getByLabel('Service',{exact:true}).selectOption('drive');
  await page.getByLabel('Display name',{exact:true}).fill('My selected Drive folder');
  await page.getByLabel('Connection ID',{exact:true}).fill('browser-drive');
  await page.getByLabel('Selected rclone remote:path',{exact:true}).fill('selected:Documents');
  await page.getByRole('button',{name:'Save connection',exact:true}).click();
  await page.getByRole('heading',{name:'My selected Drive folder',exact:true}).waitFor();
  await page.reload();
  await page.getByRole('heading',{name:'My selected Drive folder',exact:true}).waitFor();
  await page.getByText('No import yet',{exact:true}).waitFor();
  await fs.mkdir(path.join(root,'artifacts'),{recursive:true});
  await page.screenshot({path:path.join(root,'artifacts/m5-cloud-connections.png'),fullPage:true});
  await page.locator('#navigation').getByRole('link',{name:'Preparedness',exact:true}).click();
  await page.getByRole('button',{name:'Install bundled practice guides',exact:true}).click();
  const lessonCard=page.locator('section').filter({has:page.getByRole('heading',{name:'Make a household outage plan',exact:true})}).last();
  await lessonCard.getByRole('button',{name:'Open lesson',exact:true}).click();
  await page.getByRole('heading',{name:'List dependencies',exact:true}).waitFor();
  await page.getByLabel('I practised this step',{exact:true}).first().check();
  await page.getByLabel('Your personal note',{exact:true}).fill('Our household practice record');
  await page.getByRole('button',{name:'Save practice record',exact:true}).click();
  await page.getByText('Practice record saved.',{exact:true}).waitFor();
  await page.reload();
  assert.equal(await page.getByLabel('Your personal note',{exact:true}).inputValue(),'Our household practice record');
  assert.ok(await page.getByLabel('I practised this step',{exact:true}).first().isChecked());
  await page.screenshot({path:path.join(root,'artifacts/m6-practice-guide.png'),fullPage:true});
  await page.getByRole('link',{name:'First aid',exact:true}).click();
  await page.getByText('No independently approved clinical edition is available.',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Emergency information',exact:true}).click();
  await page.getByText('EU emergency number: 112',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Learning',exact:true}).click();
  await page.getByRole('button',{name:'Explore the schematic body orientation',exact:true}).click();
  await page.locator('.ow3d').waitFor();
  await page.getByRole('button',{name:'Head',exact:true}).click();
  assert.equal(await page.locator('.ow3d-text h3').textContent(),'Head');
  await page.locator('#navigation').getByRole('link',{name:'Photo imports',exact:true}).click();
  await page.getByLabel('Import account ID',{exact:true}).fill('photos-browser');
  await page.getByLabel('Export ID',{exact:true}).fill('browser-baseline');
  await page.getByLabel('Absolute archive paths, one per line; optionally part|path',{exact:true}).fill('1|'+started.archive);
  await page.getByLabel('Total parts declared by the export',{exact:true}).fill('1');
  await page.getByLabel('I checked the export scope and downloaded all declared parts',{exact:true}).check();
  await page.getByRole('button',{name:'Preview selected parts',exact:true}).click();
  await page.getByText('1: '+started.archive,{exact:false}).waitFor();
  await page.getByRole('button',{name:'Import and verify',exact:true}).click();
  await page.waitForFunction(async token=>{const r=await fetch('/api/status',{headers:{'X-Offlinewerk-Token':token}});return !(await r.json()).job.running;},started.token);
  await page.getByRole('button',{name:'Refresh import state',exact:true}).click();
  await page.getByText('Declared export verified locally',{exact:true}).waitFor();
  await page.screenshot({path:path.join(root,'artifacts/m7-photo-import.png'),fullPage:true});
  await page.locator('#navigation').getByRole('link',{name:'Overview',exact:true}).click();
  await page.locator('#navigation').getByRole('link',{name:'Media',exact:true}).click();
  await page.getByRole('button',{name:'Index files',exact:true}).click();
  const song=page.locator('section, article').filter({has:page.getByRole('heading',{name:'offline-test.wav',exact:true})}).last();
  await song.getByLabel('Select',{exact:true}).check();
  await page.getByLabel('Collection title',{exact:true}).fill('Offline favorites');
  await page.getByRole('button',{name:'Save selected files',exact:true}).click();
  await page.getByRole('heading',{name:'Offline favorites',exact:true}).waitFor();
  await song.getByRole('button',{name:'Open',exact:true}).click();
  await page.waitForFunction(()=>Number.isFinite(document.querySelector('audio')?.duration));
  assert.ok(await page.locator('audio').evaluate(audio=>Math.abs(audio.duration-12)<.1));
  assert.ok(await page.locator('audio').evaluate(audio=>audio.getBoundingClientRect().height>=40),'Audio controls are visibly sized');
  await page.locator('audio').evaluate(async audio=>{audio.currentTime=5;await audio.play();audio.pause();});
  await page.waitForTimeout(500);
  await page.reload();
  await page.getByRole('heading',{name:'Offline favorites',exact:true}).waitFor();
  await page.getByRole('button',{name:'Open collection',exact:true}).click();
  await page.waitForFunction(()=>document.querySelector('audio')?.currentTime>=4.9);
  await fs.mkdir(path.join(root,'artifacts'),{recursive:true});
  await page.screenshot({path:path.join(root,'artifacts/m4-media-player.png'),fullPage:true});
  await page.locator('#navigation').getByRole('link',{name:'3D examples',exact:true}).click();
  await page.locator('.ow3d').waitFor();
  await page.getByRole('button',{name:'Arms',exact:true}).click();
  assert.equal(await page.locator('.ow3d-text h3').textContent(),'Arms');
  await page.locator('#navigation').getByRole('link',{name:'Files',exact:true}).click();
  await page.getByLabel('Library folder',{exact:true}).selectOption('work');
  await page.locator('li').filter({has:page.getByText('read-me.txt',{exact:true})}).getByRole('button',{name:'Open',exact:true}).click();
  await page.locator('pre').filter({hasText:'<script>literal preview</script>'}).waitFor();
  await page.locator('#navigation').getByRole('link',{name:'Overview',exact:true}).click();
  await fs.mkdir(path.join(root,'artifacts'),{recursive:true});
  await page.screenshot({path:path.join(root,'artifacts/m1-dashboard-en.png'),fullPage:true});
  await page.locator('#language').selectOption('de');
  await page.getByRole('heading',{name:'Was du aufbewahrst. Wenn du es brauchst.',exact:true}).waitFor();
  assert.equal(await page.locator('html').getAttribute('lang'),'de');
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:path.join(root,'artifacts/m1-dashboard-de-mobile.png'),fullPage:true});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'No horizontal document overflow');
  // UI-only policy-loss fixture. Real backend denial and session locking are
  // covered by test_release_integration; this proves no password form appears.
  const blockedPolicy={schema_version:1,qualified:false,reasons:[{code:'persistent_swap',message:'Synthetic browser test: persistent swap'}]};
  for(const endpoint of ['/api/status','/api/vault/status'])await context.route('**'+endpoint,async route=>{const response=await route.fetch();const value=await response.json();await route.fulfill({response,json:{...value,memory_policy:blockedPolicy}});});
  await page.locator('#language').selectOption('en');
  await page.getByRole('heading',{name:'Credential protection needs attention',exact:true}).waitFor();
  await page.locator('#navigation').getByRole('link',{name:'Data drive',exact:true}).click();
  await page.getByText('Credential entry is blocked until this host meets the memory policy. Check offlinewerk memory-policy and the offline help.',{exact:true}).waitFor();
  assert.equal(await page.locator('input[type=password]').count(),0);
  await page.screenshot({path:path.join(root,'artifacts/m9-memory-guard-mobile.png'),fullPage:true});
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
  console.log('Dashboard browser acceptance passed: real API, migration, SQLite persistence, search, XSS-safe text, vault, update trust, seventeen source-declared component versions, cloud connection persistence, instruction installation/progress/clinical-gate views, actual Takeout ZIP import/metadata, actual media playback/seek/resume/playlists, file preview, EN/DE, mobile, password form suppressed on simulated memory-policy loss, no external requests.');
 }finally{if(browser)await browser.close();child.kill('SIGTERM');}
})().catch(error=>{console.error(error);process.exitCode=1;});
