import {renderNativeUpdates} from '/native-updates-view.js';

export default function registerUpdates(k) {
  const {ctx,local,el,button,field,card,api,register,refreshStatus}=k;
  register('updates',async view=>{
    const inventory=await api('/api/components/runtime');
    const software=card(local('Software on this computer','Software auf diesem Rechner'),inventory.mode==='source-checkout'?local('Running from a source checkout. These declarations are not installed Debian package evidence.','Läuft aus einem Quellstand. Diese Deklarationen belegen keine installierten Debian-Pakete.'):local('Versions are checked against the installed packages.','Versionen werden gegen die installierten Pakete geprüft.'));
    const versions=el('details');versions.append(el('summary',local('Show component versions','Komponentenversionen anzeigen')));
    const list=el('ul');for(const item of inventory.components)list.append(el('li',`${item.package} · ${item.version}`));versions.append(list);software.append(versions);
    for(const item of inventory.unavailable)software.append(el('p',`${item.package}: ${item.reason}`));view.append(software);
    if(!ctx.status.storage.available){view.append(el('p',local('Connect the registered data drive first.','Verbinde zuerst die registrierte Datenplatte.')));await renderNativeUpdates(k,view);return;}
    const state=await api('/api/components/status');
    const trust=card(local('Release trust','Vertrauen in Veröffentlichungen'),state.trust==='configured'?local('Publisher keys enrolled: ','Eingetragene Herausgeberschlüssel: ')+state.enrolled_keys:local('No approved publisher key is enrolled. An administrator must verify and enroll the release public key before updates can be accepted.','Kein freigegebener Herausgeberschlüssel ist eingetragen. Ein Administrator muss den öffentlichen Veröffentlichungsschlüssel prüfen und eintragen, bevor Updates angenommen werden.'));
    view.append(trust,el('p',local('Applications, engines and content update separately from installation images. Software installation requests administrator authentication. Your personal records remain on the data drive.','Anwendungen, Engines und Inhalte werden unabhängig von Installationsabbildern aktualisiert. Softwareinstallation fordert Administrator-Authentifizierung an. Deine persönlichen Einträge bleiben auf der Datenplatte.')));
    const result=el('div',undefined,'stack');
    async function restart(){await api('/api/components/restart',{});result.replaceChildren(el('p',local('Restarting the interface…','Oberfläche wird neu gestartet…')));setTimeout(()=>location.assign('/#app=updates'),3500);}
    async function run(action,body={}){
      await api('/api/components/'+action,body);result.replaceChildren(el('p',local('Working. Keep the drive connected.','Läuft. Lass die Platte angeschlossen.')));
      for(;;){
        await new Promise(r=>setTimeout(r,700));const status=await api('/api/status');if(status.job.running)continue;
        if(status.restart_required){location.assign('/#app=updates');return null;}
        if(status.job.error){result.replaceChildren(el('p',status.job.error+' ['+status.job.error_code+']'));await refreshChannel();return null;}
        const value=status.job.result||{};result.replaceChildren(el('p',local('Operation completed.','Vorgang abgeschlossen.')));
        for(const item of value.components||[])result.append(el('p',`${item.id} · ${item.version} · ${item.type}`));
        for(const item of value.blocked||[])result.append(el('p',`${item.id} · ${item.reason}`));
        if(value.bundle)result.append(el('p',value.bundle));
        if(value.restart_required)result.append(button(local('Restart interface','Oberfläche neu starten'),restart));
        await refreshStatus();await refreshChannel();return value;
      }
    }
    const online=card(local('Updates from GitHub','Updates von GitHub'));view.append(online);
    function select(label,values,current){const wrap=el('label',label),input=el('select');input.setAttribute('aria-label',label);for(const [value,title] of values){const option=el('option',title);option.value=value;option.selected=value===current;input.append(option);}wrap.append(input);return {wrap,input};}
    async function refreshChannel(){
      const current=await api('/api/components/policy'),policy=current.policy,saved=current.state;
      online.replaceChildren(el('h2',local('Updates from GitHub','Updates von GitHub')));
      const names={not_checked:local('Not checked yet','Noch nicht geprüft'),available:local('Updates available','Updates verfügbar'),current:local('No newer compatible versions found','Keine neueren kompatiblen Versionen gefunden'),ready:local('Verified updates downloaded','Geprüfte Updates heruntergeladen'),downloading:local('Downloading','Download läuft'),waiting:local('Waiting for the next retry','Wartet auf den nächsten Versuch'),restart_required:local('Restart required','Neustart erforderlich')};
      online.append(el('p',names[saved.phase]||saved.phase));
      if(saved.last_check_at)online.append(el('p',local('Last check: ','Letzte Prüfung: ')+new Date(saved.last_check_at*1000).toLocaleString(ctx.language)));
      if(saved.last_error)online.append(el('p',local('Last attempt: ','Letzter Versuch: ')+saved.last_error));
      for(const item of saved.available||[])online.append(el('p',`${item.id} · ${item.version} · ${item.type}`));
      for(const item of saved.blocked||[])online.append(el('p',`${item.id} · ${local('blocked','gesperrt')}: ${item.reason}`));
      const actions=el('div',undefined,'actions'),check=button(local('Check for updates','Nach Updates suchen'),()=>run('check')),download=button(local('Download updates','Updates herunterladen'),()=>run('download')),install=button(local('Install available updates','Verfügbare Updates installieren'),()=>run('install-latest'));
      check.disabled=state.trust!=='configured';download.disabled=install.disabled=state.trust!=='configured'||!(saved.available||[]).length;
      actions.append(check,download,install);online.append(actions);
      const channel=select(local('Release channel','Veröffentlichungskanal'),[['stable',local('Stable','Stabil')],['preview',local('Preview','Vorschau')]],policy.channel);
      const mode=select(local('Automatic updates','Automatische Aktualisierung'),[['manual',local('Only when I check','Nur wenn ich prüfe')],['check',local('Check automatically','Automatisch prüfen')],['download',local('Check and download','Prüfen und herunterladen')],['auto-content',local('Automatically update approved content','Freigegebene Inhalte automatisch aktualisieren')]],policy.mode);
      const interval=field(local('Check interval in hours','Prüfintervall in Stunden'),'number',policy.interval_hours);interval.input.min='1';interval.input.max='168';
      online.append(channel.wrap,mode.wrap,interval.wrap,button(local('Save update settings','Updateeinstellungen speichern'),async()=>{await api('/api/components/policy',{channel:channel.input.value,mode:mode.input.value,interval_hours:Number(interval.input.value)});await refreshChannel();}));
      online.append(el('p',local('Checks resume after login while the data drive is connected. Downloads and content activation can run automatically. Software always requires your installation action and the administrator prompt. Offline operation does not require a successful update check.','Prüfungen laufen nach der Anmeldung weiter, solange die Datenplatte angeschlossen ist. Downloads und Inhaltsaktivierung können automatisch laufen. Software benötigt immer deine Installationsaktion und den Administrator-Dialog. Offline-Betrieb setzt keine erfolgreiche Updateprüfung voraus.')));
      const source=el('details');source.append(el('summary',local('Release source','Veröffentlichungsquelle')),el('p',current.catalog_url));online.append(source);
    }
    await refreshChannel();
    await renderNativeUpdates(k,view);
    const status=card(local('Installed components','Installierte Komponenten'));
    if(!state.installed.length)status.append(el('p',local('No independently installed components recorded. Existing collections remain managed in their collection settings.','Keine unabhängig installierten Komponenten verzeichnet. Bestehende Sammlungen bleiben in ihrer Sammlungsverwaltung.')));
    for(const item of state.installed)status.append(el('p',`${item.id} · ${item.version} · ${item.type}`+(item.withdrawn?local(' · WITHDRAWN',' · ZURÜCKGEZOGEN'):'')));
    if(state.restart_required)status.append(el('p',local('Restart the interface before using updated code.','Starte die Oberfläche neu, bevor du aktualisierten Code verwendest.')),button(local('Restart interface','Oberfläche neu starten'),restart));view.append(status);
    const bundle=field(local('Absolute bundle directory','Absolutes Paketverzeichnis')),apply=button(local('Apply verified bundle','Geprüftes Paket anwenden'),()=>run('apply',{bundle:bundle.input.value}));apply.disabled=true;
    bundle.input.addEventListener('input',()=>apply.disabled=true);
    const inspect=button(local('Inspect without installing','Ohne Installation prüfen'),async()=>{apply.disabled=true;const value=await run('inspect',{bundle:bundle.input.value});apply.disabled=!value?.ok;});
    const offline=card(local('Offline update from USB','Offline-Update von USB'));offline.append(bundle.wrap,inspect,apply);view.append(offline);
    const advanced=el('details');advanced.append(el('summary',local('Download a specific signed release','Bestimmte signierte Veröffentlichung laden')));
    const url=field(local('Approved catalog HTTPS URL','Freigegebene HTTPS-Katalogadresse'));
    advanced.append(url.wrap,button(local('Download to data drive','Auf Datenplatte herunterladen'),async()=>{const value=await run('fetch',{url:url.input.value});if(value?.bundle){bundle.input.value=value.bundle;apply.disabled=true;}}));view.append(advanced);
    if(state.pending&&!['completed','cancelled'].includes(state.pending.stage)){const recovery=card(local('Interrupted transaction','Unterbrochener Vorgang'));recovery.append(el('p',state.pending.id||state.pending.transaction||''),button(local('Resume verified transaction','Geprüften Vorgang fortsetzen'),()=>run('recover')));const id=field(local('Exact transaction ID to abandon','Genaue Vorgangskennung zum Abbrechen'));recovery.append(id.wrap,button(local('Abandon remaining steps','Verbleibende Schritte abbrechen'),()=>run('cancel',{transaction:id.input.value}),true));view.append(recovery);}
    view.append(result);
  });
}
