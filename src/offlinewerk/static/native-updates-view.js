export async function renderNativeUpdates(k, view) {
  const {local,el,button,card,api}=k;
  const box=card(local('System and native applications','System und native Anwendungen'));
  const result=el('div'); view.append(box);
  async function run(action,planId) {
    const body=planId?{plan_id:planId}:{};
    await api('/api/native-updates/'+action,body);
    result.replaceChildren(el('p',local('Administrator authorization may appear. Maintenance runs independently of the desktop session.','Möglicherweise erscheint die Administrator-Abfrage. Die Wartung läuft unabhängig von der Desktopsitzung.')));
    for (;;) {
      await new Promise(resolve=>setTimeout(resolve,900));
      const current=await api('/api/status');
      if (current.job.running) continue;
      if (current.restart_required) { location.assign('/dashboard#app=updates'); return; }
      result.replaceChildren(el('p',current.job.error||local('Maintenance check completed.','Wartungsprüfung abgeschlossen.')));
      await refresh(); return;
    }
  }
  async function refresh() {
    const state=await api('/api/native-updates/status'),plan=state.plan;
    box.replaceChildren(el('h2',local('System and native applications','System und native Anwendungen')));
    box.append(el('p',local('Debian updates maintain VLC, Kiwix, the browser and the operating-system packages within Debian 13. CoMaps uses the exact application/runtime version shipped in the signed maps component. These actions require administrator authorization.','Debian-Updates warten VLC, Kiwix, Browser und Betriebssystempakete innerhalb von Debian 13. CoMaps verwendet die genaue App-/Runtime-Version aus der signierten Kartenkomponente. Diese Vorgänge benötigen Administrator-Authentifizierung.')));
    box.append(button(local('Check system and CoMaps','System und CoMaps prüfen'),()=>run('check')));
    const labels={not_checked:local('Not checked','Noch nicht geprüft'),running:local('Maintenance running','Wartung läuft'),checked:local('Plan available','Plan vorhanden'),completed:local('Completed','Abgeschlossen'),failed:local('Maintenance failed','Wartung fehlgeschlagen'),unavailable:local('Status unavailable','Status nicht verfügbar')};
    box.append(el('p',labels[state.state]||state.state));
    if (state.error_code) box.append(el('p',state.error_code));
    if (plan) {
      box.append(el('p',local('Debian package changes: ','Debian-Paketänderungen: ')+plan.system.length));
      const list=el('details'); list.append(el('summary',local('Show package changes','Paketänderungen anzeigen')));
      for (const item of plan.system) list.append(el('p',`${item.package}: ${item.installed_version||'—'} → ${item.candidate_version}`));
      box.append(list,el('p',`CoMaps: ${plan.maps.installed_version||'—'} → ${plan.maps.version||'—'}`));
      const system=button(local('Install Debian updates','Debian-Updates installieren'),()=>run('apply-system',plan.id));
      const maps=button(local('Update CoMaps and runtimes','CoMaps und Runtimes aktualisieren'),()=>run('apply-maps',plan.id));
      system.disabled=plan.expired||!plan.system.length||state.state==='running';
      maps.disabled=plan.expired||!plan.maps.available||state.state==='running';
      box.append(system,maps);
      if (plan.expired) box.append(el('p',local('The plan expired. Check again before installing.','Der Plan ist abgelaufen. Prüfe vor der Installation erneut.')));
    }
    if (state.reboot_required) box.append(el('p',local('The operating system requests a computer restart. Save your work and restart from the desktop when convenient.','Das Betriebssystem fordert einen Rechnerneustart an. Sichere deine Arbeit und starte den Rechner über den Desktop neu.')));
    box.append(el('p',local('This does not change the Debian major release. OfflineWerk packages use their separate signed channel; personal data stays on the data drive.','Die Debian-Hauptversion bleibt erhalten. OfflineWerk-Pakete verwenden ihren eigenen signierten Kanal; persönliche Daten bleiben auf der Datenplatte.')),result);
  }
  await refresh();
  const observation=card(local('Check this installation','Diese Installation prüfen'));
  const evidence=el('div');
  observation.append(el('p',local('Read-only checks inspect installed package files, data-drive identity, databases and the local service. Hardware, complete collection downloads and independent content reviews remain separate checks.','Nur lesende Prüfungen erfassen installierte Paketdateien, Datenplattenidentität, Datenbanken und den lokalen Dienst. Hardware, vollständige Sammlungsdownloads und unabhängige Inhaltsfreigaben bleiben gesonderte Prüfungen.')));
  const check=button(local('Create installation report','Installationsbericht erstellen'),async()=>{
    check.disabled=true;
    evidence.replaceChildren(el('p',local('Checking the installed system…','Installiertes System wird geprüft…')));
    try {
      const report=await api('/api/acceptance/report');
      evidence.replaceChildren(el('p',report.automated_checks_passed?local('All automated observations passed. Independent acceptance remains open.','Alle automatischen Beobachtungen bestanden. Unabhängige Abnahmen bleiben offen.'):local('Some checks failed, were unavailable or have not been performed.','Einige Prüfungen sind fehlgeschlagen, waren nicht verfügbar oder wurden nicht durchgeführt.')));
      const names={passed:local('Passed','Bestanden'),failed:local('Failed','Fehlgeschlagen'),unavailable:local('Unavailable','Nicht verfügbar'),'not-run':local('Not performed','Nicht durchgeführt')};
      const titles={
        'host-identity':local('Computer and operating system','Rechner und Betriebssystem'),
        'installed-components':local('Installed OfflineWerk versions','Installierte OfflineWerk-Versionen'),
        'package-byte-integrity':local('Installed program file integrity','Integrität installierter Programmdateien'),
        'debian-package-audit':local('Debian package consistency','Konsistenz der Debian-Pakete'),
        'private-memory':local('Memory protection','Speicherschutz'),
        'update-trust':local('Approved update publishers','Freigegebene Update-Herausgeber'),
        'external-volume-identity':local('Registered data drive','Registrierte Datenplatte'),
        'application-databases':local('Application databases','App-Datenbanken'),
        'desktop-service':local('Desktop service','Desktopdienst'),
        'local-interface':local('Running local interface','Laufende lokale Oberfläche'),
        'image-boot-install':local('Physical boot and installation','Physischer Start und Installation'),
        'cold-offline-workflows':local('Cold start without a network','Kaltstart ohne Netzwerk'),
        'physical-volume-failure':local('Physical drive failure and recovery','Physischer Datenträgerausfall und Wiederherstellung'),
        'restore-second-host':local('Restore on another computer','Wiederherstellung auf einem anderen Rechner'),
        'native-graphics-media':local('Actual graphics and media playback','Tatsächliche Grafik- und Medienwiedergabe'),
        'world-and-knowledge':local('Complete offline collections','Vollständige Offline-Sammlungen'),
        'gnss-navigation':local('Satellite receiver and navigation','Satellitenempfänger und Navigation'),
        'provider-imports':local('Real cloud and NAS imports','Echte Cloud- und NAS-Importe'),
        'clinical-content':local('Independent first-aid review','Unabhängige Erste-Hilfe-Prüfung'),
        'source-and-release':local('Source and release review','Quell- und Veröffentlichungsprüfung'),
        'power-suspend':local('Power and suspend behavior','Energie- und Standby-Verhalten')
      };
      for (const item of report.checks) evidence.append(el('p',(titles[item.id]||item.id)+' · '+names[item.result]+(item.code?' · '+item.code:'')));
      evidence.append(el('p',local('The report includes versions, hardware and memory facts, and a hash of the volume identity. It omits access tokens and personal file contents. Review it before sharing.','Der Bericht enthält Versionen, Hardware- und Speicherangaben sowie einen Hash der Datenträgeridentität. Zugangstoken und persönliche Dateiinhalte fehlen. Prüfe ihn vor einer Weitergabe.')));
      evidence.append(button(local('Download report as JSON','Bericht als JSON herunterladen'),()=>{
        const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)+'\n'],{type:'application/json'}));
        const download=el('a');download.href=url;download.download='offlinewerk-installation-report.json';download.click();
        setTimeout(()=>URL.revokeObjectURL(url),1000);
      },true));
    } finally {check.disabled=false;}
  });
  observation.append(check,evidence);view.append(observation);
}
