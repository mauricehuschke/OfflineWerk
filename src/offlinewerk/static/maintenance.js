/* Local restart surface; no application modules are loaded during replacement. */
const de=navigator.language.startsWith('de'),text=(en,ger)=>de?ger:en;
document.documentElement.lang=de?'de':'en';
document.querySelector('#title').textContent=text('Finish the software update','Softwareupdate abschließen');
const restart=document.querySelector('#restart'),status=document.querySelector('#status');
const recoverComponents=document.querySelector('#recover-components'),recoverNative=document.querySelector('#recover-native');
restart.textContent=text('Restart interface','Oberfläche neu starten');
recoverComponents.textContent=text('Resume verified transaction','Geprüfte Transaktion fortsetzen');
recoverNative.textContent=text('Recheck system software','Systemsoftware erneut prüfen');
let token='',restarting=false;
try{const fragment=new URLSearchParams(location.hash.slice(1));token=fragment.get('token')||sessionStorage.getItem('offlinewerk-ui-token')||sessionStorage.getItem('offlinewerk.token')||'';if(token)sessionStorage.setItem('offlinewerk-ui-token',token);if(fragment.has('token'))history.replaceState(null,'','/#app=updates');}catch(_){}
async function request(path,body){const response=await fetch(path,{method:body?'POST':'GET',headers:{'X-Offlinewerk-Token':token,...(body?{'Content-Type':'application/json'}:{})},body:body?JSON.stringify(body):undefined,cache:'no-store'});const value=await response.json();if(!response.ok)throw new Error(value.error||value.code);return value;}
async function poll(){
  if(!token){status.textContent=text('Reopen OfflineWerk from the desktop launcher.','Öffne OfflineWerk erneut über den Desktopstarter.');return;}
  try{
    const value=await request('/api/status');
    if(!value.restart_required){location.replace('/dashboard#app=updates');return;}
    const protectedJobs=value.protected_updates||{running:false,blocked:false,recovery:[],jobs:[]};
    restart.disabled=value.restart_allowed===false||value.job.running||restarting;
    recoverComponents.hidden=!protectedJobs.recovery.includes('components');
    recoverNative.hidden=!protectedJobs.recovery.includes('native');
    recoverComponents.disabled=recoverNative.disabled=value.job.running||restarting;
    const unknown=protectedJobs.jobs.some(job=>['unknown','unavailable'].includes(job.state));
    status.textContent=unknown?text('The protected software operation cannot be verified. Keep OfflineWerk paused and check the local system service with your administrator.','Die geschützte Softwareaufgabe ist nicht sicher prüfbar. Lass OfflineWerk pausiert und prüfe den lokalen Systemdienst mit deinem Administrator.'):
      value.job.running?text('The system software operation is still running, including after logout. Keep the computer powered and the data drive connected.','Die Systemsoftwareaufgabe läuft noch, auch nach einer Abmeldung. Lass den Computer eingeschaltet und die Datenplatte angeschlossen.'):
      value.job.error||(protectedJobs.recovery.length?text('A software operation was interrupted. Resume the verified component transaction or recheck system software before restarting.','Eine Softwareaufgabe wurde unterbrochen. Setze die geprüfte Komponententransaktion fort oder prüfe die Systemsoftware erneut, bevor du neu startest.'):
      text('Restart the interface to load the installed software. Your records stay on the data drive.','Starte die Oberfläche neu, um die installierte Software zu laden. Deine Einträge bleiben auf der Datenplatte.'));
  }catch(error){status.textContent=restarting?text('Restarting…','Neustart läuft…'):error.message;}
  setTimeout(poll,1200);
}
restart.addEventListener('click',async()=>{restart.disabled=true;try{await request('/api/components/restart',{});restarting=true;}catch(error){status.textContent=error.message;restart.disabled=false;}});
for(const [button,path] of [[recoverComponents,'/api/components/recover'],[recoverNative,'/api/native-updates/check']])button.addEventListener('click',async()=>{
  button.disabled=true;try{await request(path,{});}catch(error){status.textContent=error.message;button.disabled=false;}
});
poll();
