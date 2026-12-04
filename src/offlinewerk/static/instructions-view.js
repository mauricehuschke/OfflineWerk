/* Data-only learning packs. Text, controls and notes work without WebGL. */
export default function registerInstructions(kit) {
  const {register,api,ctx,local,el,field,card,button,notice,showError}=kit;
  const apps=['preparedness','outdoors','repair','first-aid','nature'];
  const language=()=>ctx.language;
  const query=values=>new URLSearchParams(values).toString();
  async function waitInstall(){
    if(kit.waitJob)return kit.waitJob();
    for(let n=0;n<120;n++){const {job}=await api('/api/status');if(job.kind!=='instruction-install')return;if(!job.running){if(job.error){const error=new Error(job.error);error.code=job.error_code;throw error;}return;}await new Promise(resolve=>setTimeout(resolve,500));}
    notice(local('Installation is still running. Refresh the view after it finishes.','Die Installation läuft noch. Aktualisiere die Ansicht nach ihrem Ende.'));
  }
  const sourceLink=(title,url)=>{const a=el('a',title);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;};
  const reviewName=value=>({
    'original-practice-guide':local('Original practice guide; independent specialist review pending.','Eigene Übungsanleitung; unabhängige Fachprüfung steht aus.'),
    'review-due':local('Review due; check the current source and equipment instructions before practising.','Prüfung fällig; vor der Übung aktuelle Quelle und Geräteanleitung prüfen.'),
    'independently-approved':local('Exact edition has current independent clinical, editorial and translation approvals.','Diese genaue Ausgabe besitzt aktuelle unabhängige medizinische, redaktionelle und Übersetzungsfreigaben.')
  })[value]||value;
  const reasonName=value=>({
    clinical_review_required:local('Independent approvals are missing, incomplete, expired or no longer trusted.','Unabhängige Freigaben fehlen, sind unvollständig, abgelaufen oder nicht mehr vertrauenswürdig.'),
    clinical_review_expired:local('Clinical review is due; this edition is unavailable.','Die medizinische Prüfung ist fällig; diese Ausgabe ist nicht verfügbar.'),
    component_revoked:local('This edition has been withdrawn.','Diese Ausgabe wurde zurückgezogen.'),
    artifact_integrity:local('Content integrity failed; this edition is unavailable.','Die Inhaltsprüfung ist fehlgeschlagen; diese Ausgabe ist nicht verfügbar.'),
    clock_invalid:local('Correct the system clock before checking review dates.','Korrigiere vor der Prüfung von Freigabedaten die Systemzeit.')
  })[value]||value;

  async function scene(container,sceneId,stepId) {
    const host=el('div');container.replaceChildren(host);
    try {
      const {mountScene}=await import('/scene3d-view.js');
      if(!host.isConnected)return null;
      return await mountScene(host,{sceneId,stepId,language:language(),api,start3D:true});
    } catch (error) {
      if(error.name==='AbortError'||!host.isConnected)return null;
      container.append(el('p',local('The optional 3D view is unavailable. Use the complete written steps below.','Die optionale 3D-Ansicht ist nicht verfügbar. Nutze die vollständigen Textschritte darunter.')));
      return null;
    }
  }

  for(const appId of apps) register(appId,async view=>{
    const fragment=new URLSearchParams(location.hash.slice(1));
    const mode=appId==='first-aid'&&fragment.get('mode')==='emergency'?'emergency':'learning';
    function openLesson(component,id,selectedMode=mode) {
      location.hash=query({app:appId,guide:component,lesson:id,mode:selectedMode});
    }
    function back(selectedMode=mode){location.hash=query({app:appId,mode:selectedMode});}
    if (appId === 'nature') {
      view.append(card(local('Observing European species','Arten in Europa beobachten'),
        local('Twelve studies cover herbs, fruits, fungi and medicinal plants. Record the whole organism, habitat, date and missing features. Regional flora and dangerous lookalikes extend beyond this selection. Do not eat or use a specimen medicinally on the strength of a model.',
        'Zwölf Feldstudien behandeln Wildkräuter, Früchte, Pilze und Heilpflanzen. Dokumentiere den ganzen Organismus, Standort, Datum und fehlende Merkmale. Die regionale Artenvielfalt und gefährliche Doppelgänger reichen über diese Auswahl hinaus. Ein Modellvergleich erlaubt weder Verzehr noch medizinische Anwendung.')));
    }
    if(appId==='first-aid') {
      const tabs=el('nav');tabs.setAttribute('aria-label',local('First-aid view','Erste-Hilfe-Ansicht'));
      tabs.append(button(local('Learning','Lernen'),()=>back('learning'),mode!=='learning'),button(local('Emergency information','Notfallinformationen'),()=>back('emergency'),mode!=='emergency'));
      view.append(tabs);
      const emergency=await api('/api/instructions/emergency?lang='+language());
      const help=card(emergency.title,emergency.text);help.append(el('strong',local('EU emergency number: 112','EU-Notruf: 112')),el('p',local('This computer does not replace a working telephone or emergency services.','Dieser Rechner ersetzt kein funktionierendes Telefon und keine Rettungsdienste.')),sourceLink(local('Source: European Commission (online)','Quelle: Europäische Kommission (online)'),emergency.source));
      if(mode==='emergency')help.setAttribute('role','note');view.append(help);
      view.append(el('p',local('No approved clinical pack is bundled. Installed editions remain unavailable until independent review evidence and integrity checks pass.','Es wird kein freigegebenes medizinisches Paket mitgeliefert. Installierte Ausgaben bleiben bis zu bestandenen unabhängigen Freigabe- und Inhaltsprüfungen gesperrt.')));
      if(mode==='learning') {
        view.append(el('p', local('Seven adult first-aid drafts await independent review. Explore the anatomical and equipment models in Local 3D illustrations for orientation. They cannot establish injury type or severity.',
          'Sieben Erste-Hilfe-Entwürfe für Erwachsene warten auf unabhängige Prüfung. Die Anatomie- und Ausrüstungsmodelle unter den lokalen 3D-Abbildungen dienen zur Orientierung. Verletzungsart und Schweregrad lassen sich damit nicht feststellen.')));
        const atlas = el('a', local('Open first-aid models', 'Erste-Hilfe-Modelle öffnen'));
        atlas.href = '#app=three&scene=severe-bleeding';
        if (ctx.modules.three) view.append(atlas);
        const body=el('div');let controller=null,loading=false;
        view.append(button(local('Explore the schematic body orientation','Schematische Körperorientierung erkunden'),async()=>{if(loading)return;loading=true;try{if(controller){controller.dispose();controller=null;body.replaceChildren();}else controller=await scene(body,'body-orientation','overview');}finally{loading=false;}},true),body);
      }
    } else {
      const intro=card(local('Learn, practise and keep your own notes','Lernen, üben und eigene Notizen behalten'),local('Steps, checklists and knowledge checks are saved per content edition. A completed exercise is a personal record, not a practical qualification or permission for today’s conditions.','Schritte, Checklisten und Kontrollfragen werden je Inhaltsausgabe gespeichert. Eine fertige Übung ist ein persönlicher Eintrag, kein Befähigungsnachweis und keine Erlaubnis für heutige Bedingungen.'));
      intro.append(button(local('Install bundled practice guides','Mitgelieferte Übungsanleitungen installieren'),async()=>{await api('/api/instructions/install-bundled',{});notice(local('Guide installation started. Personal records remain separate.','Installation der Anleitungen gestartet. Persönliche Einträge bleiben getrennt.'));await waitInstall();await kit.render();},true));view.append(intro);
    }
    if (appId !== 'first-aid') {
      const reading = el('a', local('Read the offline fieldbook', 'Offline-Feldbuch lesen'));
      reading.href = '/guide/FIELD_GUIDES' + (language() === 'de' ? '.de' : '') + '.html';
      const index = await api('/api/help/index').catch(() => null);
      if (index?.pages?.some(page => page.url === reading.getAttribute('href'))) view.append(reading);
    }
    if(!ctx.platform?.ready){view.append(el('p',local('Connect the registered data drive and prepare application data to open guides or save notes.','Verbinde die registrierte Datenplatte und bereite Anwendungsdaten vor, um Anleitungen zu öffnen oder Notizen zu speichern.')));return;}
    const component=fragment.get('guide'),lessonId=fragment.get('lesson');
    if(component&&lessonId) {
      view.append(button(local('All guides','Alle Anleitungen'),()=>back(),true));
      try {await showLesson(view,component,lessonId,mode);}catch(error){showError(error);view.append(el('p',reasonName(error.code)));}
      return;
    }
    const search=el('form',undefined,'search'),input=el('input');input.type='search';input.maxLength=256;input.placeholder=local('Search offline lessons','Offline-Anleitungen durchsuchen');input.setAttribute('aria-label',input.placeholder);
    const submit=el('button',local('Search','Suchen'));submit.type='submit';search.append(input,submit);
    const listing=el('div',undefined,'stack');view.append(search,listing);
    async function load(){
      listing.replaceChildren();const state=await api('/api/instructions/catalog?'+query({app:appId,lang:language(),q:input.value}));
      if(!state.packs.length)listing.append(el('p',appId==='first-aid'?local('No independently approved clinical edition is available.','Es ist keine unabhängig freigegebene medizinische Ausgabe verfügbar.'):local('No guide is available yet. Install the bundled practice guides on this drive.','Noch keine Anleitung verfügbar. Installiere die mitgelieferten Übungsanleitungen auf dieser Platte.')));
      let matches=0;
      for(const pack of state.packs){
        const section=card(pack.title,pack.summary);section.append(el('p',pack.version+' · '+reviewName(pack.review.status)));
        for(const lesson of pack.lessons.filter(item=>item.mode===mode)){
          matches++;const c=card(lesson.title,lesson.summary);c.append(el('small',local(`${lesson.steps} practical steps`,`${lesson.steps} praktische Schritte`)),button(local('Open lesson','Anleitung öffnen'),()=>openLesson(pack.id,lesson.id,lesson.mode)));section.append(c);
        }listing.append(section);
      }
      if(state.packs.length&&!matches)listing.append(el('p',local('No lesson matches this search and mode.','Keine Anleitung passt zu Suche und Modus.')));
      for(const item of state.unavailable)listing.append(card(item.id+' · '+item.version,reasonName(item.reason)));
    }
    search.addEventListener('submit',async event=>{event.preventDefault();try{await load();}catch(error){showError(error);}});
    const history=el('details'),historyTitle=el('summary',local('Saved notes and earlier practice records','Gespeicherte Notizen und frühere Übungen')),records=el('div');history.append(historyTitle,records);
    history.addEventListener('toggle',async()=>{if(!history.open)return;try{records.replaceChildren();const data=await api('/api/instructions/history?app='+appId);if(!data.records.length)records.append(el('p',local('No practice records saved yet.','Noch keine Übungen gespeichert.')));for(const row of data.records){const c=card(row.data.title||row.data.lesson_id,local('Personal record for edition ','Persönlicher Eintrag zu Ausgabe ')+row.data.version);if(row.data.note)c.append(el('p',row.data.note));c.append(el('small',row.updated_at));records.append(c);}}catch(error){showError(error);}});
    view.append(history);await load();
  });

  async function showLesson(view,component,lessonId,mode) {
    const lesson=await api('/api/instructions/lesson?'+query({component,lesson:lessonId,lang:language(),mode}));
    view.append(el('h2',lesson.title),el('p',lesson.summary),el('p',reviewName(lesson.review.status)),el('p',lesson.review_note));
    if(lesson.clinical_context){const scope=card(local('Approved scope','Freigegebener Umfang'));for(const [key,en,de] of [['audience','Intended reader','Zielgruppe'],['jurisdiction','Region','Region'],['population','People covered and exclusions','Einbezogene Personen und Ausschlüsse'],['source_edition','Clinical source edition','Medizinische Quellenausgabe']])scope.append(el('p',local(en,de)+': '+lesson.clinical_context[key]));view.append(scope);}
    const safety=card(local('Before you practise','Vor der Übung'),lesson.safety);safety.setAttribute('role','note');view.append(safety);
    if(lesson.supplies.length){const supplies=el('ul');for(const item of lesson.supplies)supplies.append(el('li',item.text));view.append(el('h3',local('You need','Du brauchst')),supplies);}
    if (lesson.illustration_id) {
      const figure = el('figure', undefined, 'field-study');
      const picture = el('img');
      picture.src = '/field/' + lesson.illustration_id + '.jpg';
      picture.loading = 'lazy'; picture.width = 1600; picture.height = 1200;
      picture.alt = lesson.title;
      const caption = el('figcaption', local('Blender study model. Dimensions and colours vary.',
        'Blender-Studienmodell. Maße und Farben variieren.'));
      if (lesson.illustration_credit) caption.textContent = lesson.illustration_credit;
      figure.append(picture, caption);
      if (ctx.modules.three) {
        const panel = el('div');
        let opened = false;
        const toggle = button(local('Inspect the model in 3D', 'Modell in 3D untersuchen'), async () => {
          opened = !opened;
          toggle.setAttribute('aria-expanded', String(opened));
          if (opened) await scene(panel, lesson.illustration_id, 'overview');
          else panel.replaceChildren();
        }, true);
        toggle.setAttribute('aria-expanded', 'false');
        figure.append(toggle, panel);
      }
      view.append(figure);
      if (lesson.plate) {
        const plate = el('details'), label = el('summary', local('Compare historical botanical plate', 'Historische Naturtafel vergleichen'));
        const original = el('img');
        original.src = '/field/plate-' + lesson.plate.id + '.jpg';
        original.alt = lesson.plate.caption; original.loading = 'lazy';
        const study = el('figure', undefined, 'field-study');
        study.append(original, el('figcaption', lesson.plate.caption + ' · Edward Step, Wayside and Woodland Blossoms (1895).'));
        plate.append(label, study);
        view.append(plate);
      }
    }
    let controller=null,sceneLoading=false;const graphic=el('div');
    async function focusScene(stepId){if(sceneLoading)return;sceneLoading=true;try{if(controller){if(stepId)controller.setStep(stepId);else{controller.dispose();controller=null;graphic.replaceChildren();}}else controller=await scene(graphic,lesson.scene_id,stepId);}finally{sceneLoading=false;}}
    if(lesson.scene_id){view.append(button(local('Show optional 3D illustration','Optionale 3D-Abbildung zeigen'),()=>focusScene(),true),graphic);}
    const form=el('form',undefined,'stack'),saved=el('p',local('Changes are saved only when you choose Save practice record.','Änderungen werden erst mit Übung speichern gesichert.'));saved.setAttribute('role','status');saved.setAttribute('aria-live','polite');
    const state=lesson.progress.data;let revision=lesson.progress.revision;
    const completed=new Set(state.completed_steps||[]),checked=new Set(state.checked_items||[]),answers={...(state.answers||{})};
    const stepList=el('ol');
    for(const step of lesson.steps){
      const row=el('li');row.append(el('h3',step.title),el('p',step.text));
      if(mode==='learning'){const done=field(local('I practised this step','Ich habe diesen Schritt geübt'),'checkbox');done.input.checked=completed.has(step.id);done.input.addEventListener('change',()=>done.input.checked?completed.add(step.id):completed.delete(step.id));row.append(done.wrap);}
      if(step.scene_step)row.append(button(local('Focus illustration','Abbildung fokussieren'),()=>focusScene(step.scene_step),true));
      stepList.append(row);
    }form.append(stepList);
    if(mode==='learning'){
      const checks=el('fieldset');checks.append(el('legend',local('Check your practice','Deine Übung prüfen')));
      for(const item of lesson.checklist){const check=field(item.text,'checkbox');check.input.checked=checked.has(item.id);check.input.addEventListener('change',()=>check.input.checked?checked.add(item.id):checked.delete(item.id));checks.append(check.wrap);}form.append(checks);
      for(const q of lesson.questions){const group=el('fieldset'),feedback=el('p');feedback.setAttribute('aria-live','polite');group.append(el('legend',q.prompt));
        for(const option of q.options){const wrap=el('label'),radio=el('input');radio.type='radio';radio.name='question-'+q.id;radio.value=option.id;radio.checked=answers[q.id]===option.id;radio.addEventListener('change',()=>{answers[q.id]=option.id;feedback.textContent=(option.id===q.answer?local('Correct. ','Richtig. '):local('Review this point. ','Prüfe diesen Punkt. '))+q.explanation;});wrap.append(radio,document.createTextNode(option.text));group.append(wrap);}group.append(feedback);form.append(group);
      }
    }
    const note=field(local('Your personal note','Deine persönliche Notiz'),'textarea',state.note||'');note.input.maxLength=12000;
    form.append(note.wrap,saved);const save=el('button',local('Save practice record','Übung speichern'));save.type='submit';form.append(save);
    form.addEventListener('input',()=>{saved.textContent=local('Unsaved changes. Save before changing view or language.','Ungespeicherte Änderungen. Vor Ansichts- oder Sprachwechsel speichern.');});
    form.addEventListener('submit',async event=>{event.preventDefault();save.disabled=true;try{const result=await api('/api/instructions/progress',{component,lesson:lessonId,lang:language(),expected_revision:revision,data:{completed_steps:[...completed],checked_items:[...checked],answers,note:note.input.value}});revision=result.revision;saved.textContent=local('Saved on your data drive.','Auf deiner Datenplatte gespeichert.')+(result.data.practice_complete?local(' Practice checklist completed.',' Übungscheckliste abgeschlossen.'):'');notice(local('Practice record saved.','Übung gespeichert.'));}catch(error){showError(error);}finally{save.disabled=false;}});
    view.append(form);
    const sources=el('details'),summary=el('summary',local('Edition, sources and reuse rights','Ausgabe, Quellen und Nutzungsrechte'));sources.append(summary,el('p',component+' · '+lesson.version),el('p',lesson.provenance.note),el('p',lesson.license.attribution),el('p',lesson.license.spdx),sourceLink(local('License source (online)','Lizenzquelle (online)'),lesson.license.url));
    for(const source of lesson.source_details){const p=el('p');p.append(sourceLink(source.title,source.url),document.createTextNode(' · '+source.checked_at));sources.append(p);}sources.append(el('pre',lesson.license.notice));view.append(sources);
  }
}
