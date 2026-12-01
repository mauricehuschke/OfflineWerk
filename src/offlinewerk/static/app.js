/* OfflineWerk local manager. No external runtime, fonts, analytics or CDN. */
(function () {
  'use strict';

  var TOKEN_KEY = 'offlinewerk.token';
  var MAX_BROWSER_DOWNLOAD = 64 * 1024 * 1024;
  var FILE_ROOTS = ['work', 'cloud', 'knowledge', 'maps'];
  var state = {
    token: '',
    connected: false,
    status: null,
    sources: [],
    inventory: { items: [] },
    cloud: { profiles: [], config_present: false },
    world: null,
    worldError: '',
    worldLoading: false,
    worldFetchedAt: 0,
    volumes: [],
    selectedVolume: null,
    view: 'overview',
    filter: 'all',
    pending: 0,
    filePath: 'work/',
    localFilePath: '',
    pollTimer: null,
    polling: false,
    refreshing: false,
    health: null,
    sourcesError: '',
    cloudError: '',
    inventoryError: '',
    editingSource: null
  };
  var byId = function (id) { return document.getElementById(id); };
  var list = function (value) { return Array.isArray(value) ? value : []; };
  var text = function (value, fallback) {
    if (value === undefined || value === null || value === '') return fallback || '';
    if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') return String(value);
    if (typeof value.message === 'string') return value.message;
    return fallback || '';
  };
  var make = function (tag, className, value) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (value !== undefined) node.textContent = text(value);
    return node;
  };
  var setText = function (id, value) { byId(id).textContent = text(value); };

  function bytes(value) {
    if (value === undefined || value === null || value === '') return '—';
    var number = Number(value);
    if (!Number.isFinite(number) || number < 0) return '—';
    if (number === 0) return '0 B';
    var units = ['B', 'KiB', 'MiB', 'GiB', 'TiB'];
    var index = Math.min(Math.floor(Math.log(number) / Math.log(1024)), units.length - 1);
    return new Intl.NumberFormat('de-DE', { maximumFractionDigits: index > 1 ? 1 : 0 }).format(number / Math.pow(1024, index)) + ' ' + units[index];
  }

  function date(value, compact) {
    if (!value) return 'Noch keiner';
    var parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return text(value, 'Unbekannt');
    return new Intl.DateTimeFormat('de-DE', compact
      ? { day: '2-digit', month: '2-digit', year: 'numeric' }
      : { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }).format(parsed);
  }

  function setToken(value) {
    state.token = value.trim();
    try { sessionStorage.setItem(TOKEN_KEY, state.token); } catch (_) { /* Session works in memory as well. */ }
  }

  function bootstrapToken() {
    var fragment = new URLSearchParams(window.location.hash.slice(1));
    var supplied = fragment.get('token');
    if (supplied) {
      setToken(supplied);
      try { window.history.replaceState(null, '', window.location.pathname + window.location.search); } catch (_) { /* No navigation fallback that could leak the token. */ }
    } else {
      try { state.token = sessionStorage.getItem(TOKEN_KEY) || ''; } catch (_) { state.token = ''; }
    }
  }

  function notify(message, error) {
    var notice = byId('notice');
    setText('notice-message', message);
    notice.classList.toggle('error', !!error);
    notice.setAttribute('role', error ? 'alert' : 'status');
    notice.hidden = false;
  }

  function connection(connected, message) {
    state.connected = connected;
    byId('connection-stale').hidden = connected || !state.status;
    setText('connection-label', message || (connected ? 'Lokale Zentrale erreichbar' : 'Zentrale nicht erreichbar'));
    var dot = byId('connection-indicator');
    dot.classList.toggle('offline', !connected);
    dot.classList.remove('pending');
    applyControls();
  }

  function needAuthentication(message) {
    byId('auth-panel').hidden = false;
    byId('views').hidden = true;
    byId('job-panel').hidden = true;
    connection(false, 'Lokaler Zugang erforderlich');
    if (message) notify(message, true);
  }

  async function api(path, options) {
    options = options || {};
    if (!state.token) {
      var missing = new Error('Öffne OfflineWerk über den lokalen Starter.');
      missing.code = 'authentication_required';
      throw missing;
    }
    var controller = new AbortController();
    var timeout = setTimeout(function () { controller.abort(); }, 25000);
    var headers = { 'X-Offlinewerk-Token': state.token, 'Accept': 'application/json' };
    if (options.body !== undefined) headers['Content-Type'] = 'application/json';
    try {
      var response = await fetch(path, {
        method: options.method || 'GET',
        headers: headers,
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
        credentials: 'same-origin',
        cache: 'no-store',
        signal: controller.signal
      });
      var payload;
      try { payload = await response.json(); } catch (_) { payload = {}; }
      if (!response.ok) {
        var error = new Error(text(payload.error, 'Die Anfrage ist fehlgeschlagen (HTTP ' + response.status + ').'));
        error.code = text(payload.code, 'request_failed');
        error.status = response.status;
        if (response.status === 401 || payload.code === 'unauthorized' || payload.code === 'authentication_required') {
          state.token = '';
          try { sessionStorage.removeItem(TOKEN_KEY); } catch (_) { /* No stored token remains accessible to this session. */ }
          needAuthentication('Der lokale Zugang ist abgelaufen. Öffne die Zentrale erneut über den Desktop-Starter.');
        }
        throw error;
      }
      return payload;
    } catch (error) {
      if (error.name === 'AbortError') throw new Error('Die lokale Zentrale antwortet nicht rechtzeitig. Prüfe ihren Status und versuche es erneut.');
      throw error;
    } finally { clearTimeout(timeout); }
  }

  function available() {
    return !!(state.status && state.status.configured && state.status.storage && state.status.storage.available);
  }

  function running() {
    return !!(state.status && state.status.job && state.status.job.running);
  }

  function amount(value) {
    return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : null;
  }

  function count(value) {
    var number = amount(value);
    return number === null ? '—' : new Intl.NumberFormat('de-DE', { maximumFractionDigits: 0 }).format(number);
  }

  function worldReady() {
    return !!(state.world && state.world.ready === true && !state.worldError);
  }

  function applyControls() {
    var blocked = state.pending > 0 || running() || !state.connected;
    document.querySelectorAll('[data-storage-action]').forEach(function (button) {
      button.disabled = blocked || !available() || button.dataset.blocked === 'true';
    });
    document.querySelectorAll('[data-mutation-action]').forEach(function (button) {
      button.disabled = blocked || button.dataset.blocked === 'true';
    });
    byId('setup-submit').disabled = blocked || !state.selectedVolume || !byId('setup-confirm').checked;
    byId('run-health').disabled = state.pending > 0 || !state.connected;
    byId('scan-volumes').disabled = state.pending > 0 || !state.connected;
    byId('run-cloud').disabled = blocked || !available() || !state.cloud.config_present || !list(state.cloud.profiles).some(function (p) { return p.enabled; });
    byId('update-content').disabled = blocked || !available() || !state.sources.some(function (s) { return s.enabled && s.provider !== 'local'; });
    var world = state.world || {};
    byId('world-plan').disabled = blocked || !available();
    byId('world-update').disabled = blocked || !available() || !!state.worldError || !world.plan || !world.plan.version || !(amount(world.plan.file_count) > 0);
    byId('world-rollback').disabled = blocked || !available() || !!state.worldError || !world.previous_path;
    byId('world-open').disabled = blocked || !available() || !worldReady();
    var knowledgeAvailable = state.connected && available() && inventoryItems().some(function (item) { return item.kind === 'zim' && item.installed; });
    byId('open-knowledge').setAttribute('aria-disabled', String(!knowledgeAvailable));
    byId('open-knowledge').tabIndex = knowledgeAvailable ? 0 : -1;
    var mapAvailable = state.connected && available() && inventoryItems().some(function (item) { return item.kind === 'map' && item.installed; });
    byId('open-map').setAttribute('aria-disabled', String(!mapAvailable));
    byId('open-map').tabIndex = mapAvailable ? 0 : -1;
  }

  async function mutation(operation, success) {
    state.pending += 1;
    applyControls();
    try {
      var result = await operation();
      if (success) notify(typeof success === 'function' ? success(result) : success);
      return result;
    } catch (error) {
      notify(error.message || 'Die Aktion konnte nicht abgeschlossen werden.', true);
      return null;
    } finally {
      state.pending -= 1;
      applyControls();
    }
  }

  function inventoryItems() {
    var source = state.inventory || {};
    if (Array.isArray(source.items)) return source.items;
    if (source.content && Array.isArray(source.content.items)) return source.content.items;
    return [];
  }

  function sourceState(source) {
    var entry = inventoryItems().find(function (item) { return item.id === source.id; });
    return Object.assign({}, source, entry || {});
  }

  function badge(label, kind) { return make('span', 'badge badge-' + (kind || 'neutral'), label); }

  function renderStatus() {
    var status = state.status || {};
    var storage = status.storage || {};
    var configured = !!status.configured;
    setText('version-label', status.version ? 'Version ' + status.version + ' · Entwicklungsstand' : 'Entwicklungsstand');
    setText('stat-storage', storage.available ? 'Verbunden' : (configured ? 'Nicht verfügbar' : 'Nicht eingerichtet'));
    setText('stat-storage-detail', storage.available
      ? text(storage.mount_path, 'Registrierte Datenplatte')
      : text(storage.error, configured ? 'Datenplatte verbinden oder entsperren' : 'Externe Datenplatte registrieren'));
    setText('stat-free', storage.available ? bytes(storage.free_bytes) : '—');
    setText('stat-capacity', storage.available ? 'von ' + bytes(storage.total_bytes) + ' Gesamtkapazität' : 'Kein verfügbarer Datenträger');
    setText('stat-last', date(status.last_update || state.inventory.last_update, true));
    byId('overview-empty').hidden = configured;
    byId('registered-volume').hidden = !configured;
    setText('registered-description', text(storage.mount_path) + (storage.filesystem_uuid ? ' · UUID ' + storage.filesystem_uuid : '') + (storage.available ? ' · verfügbar' : ' · derzeit nicht verfügbar'));
    byId('step-volume').classList.toggle('done', configured);
    byId('step-volume').classList.toggle('current', !configured);
    byId('step-content').classList.toggle('current', configured);
    byId('library-unavailable').hidden = !!storage.available;
    setText('library-unavailable-text', text(storage.error, configured ? 'Verbinde und entsperre die registrierte Datenplatte.' : 'Verbinde und registriere zuerst deine Datenplatte.'));
    renderTools();
    renderJob();
    renderWorld();
    renderOverview();
    applyControls();
  }

  function renderTools() {
    var tools = list(state.status && state.status.tools);
    var container = byId('tools-list');
    container.replaceChildren();
    if (!tools.length) {
      container.appendChild(make('li', 'empty-note', 'Noch keine Werkzeugprüfung verfügbar.'));
      return;
    }
    tools.forEach(function (tool) {
      var row = make('li');
      row.append(make('span', '', text(tool.name, text(tool.id, 'Werkzeug'))), badge(tool.available ? 'Installiert' : 'Fehlt', tool.available ? 'good' : 'warning'));
      container.appendChild(row);
    });
    var navigation = state.status && state.status.navigation;
    if (navigation && typeof navigation === 'object' && !tools.some(function (tool) { return tool.id === 'navigation' || tool.id === 'comaps'; })) {
      var navigationRow = make('li');
      navigationRow.title = text(navigation.reason);
      navigationRow.append(make('span', '', 'CoMaps · Weltkarten'), badge(navigation.compatible === true ? 'Kompatibel' : (navigation.available ? 'Prüfen' : 'Fehlt'), navigation.compatible === true ? 'good' : 'warning'));
      container.appendChild(navigationRow);
    }
  }

  function hasJobFailures(result) {
    if (!result || typeof result !== 'object') return false;
    if (result.ok === false || result.success === false || result.error) return true;
    if (typeof result.failed === 'number' && result.failed > 0) return true;
    if (Array.isArray(result.failed) && result.failed.length) return true;
    if (Array.isArray(result.errors) && result.errors.length) return true;
    return list(result.results || result.items).some(function (item) { return item.error || item.ok === false || item.status === 'failed' || item.status === 'error'; });
  }

  function outcome(status) {
    var labels = { updated: 'Aktualisiert', current: 'Bereits aktuell', disabled: 'Nicht ausgewählt', failed: 'Fehlgeschlagen', error: 'Fehler', skipped: 'Übersprungen', local: 'Lokaler Import' };
    return labels[status] || text(status, 'Verarbeitet');
  }

  function renderJob() {
    var job = state.status && state.status.job || {};
    var panel = byId('job-panel');
    panel.hidden = !job.running && !job.result && !job.error;
    if (panel.hidden) return;
    var failed = !!job.error || hasJobFailures(job.result);
    panel.classList.toggle('failed', failed && !job.running);
    byId('job-spinner').hidden = !job.running;
    var kinds = { cloud: 'Cloud-Abzug', rollback: 'Versionswechsel', 'world-plan': 'Weltarchiv-Planprüfung', world_plan: 'Weltarchiv-Planprüfung', 'world-update': 'Weltarchiv-Download', world_update: 'Weltarchiv-Download', 'world-rollback': 'Weltarchiv-Versionswechsel', world_rollback: 'Weltarchiv-Versionswechsel' };
    var kind = kinds[job.kind] || 'Inhaltsaktualisierung';
    setText('job-title', kind + (job.running ? ' läuft' : (failed ? ': prüfen erforderlich' : ' abgeschlossen')));
    setText('job-description', job.running
      ? 'Die Aufgabe läuft lokal. Schließe die Datenplatte währenddessen nicht ab.'
      : text(job.error, text(job.result && job.result.summary, failed ? 'Mindestens eine Quelle konnte nicht erfolgreich verarbeitet werden.' : 'Der Lauf wurde beendet. Die Quellkarten zeigen den tatsächlich verfügbaren Bestand.')));
    setText('job-since', job.started_at ? 'Gestartet ' + date(job.started_at) : '');
    var results = byId('job-results');
    results.replaceChildren();
    var rows = list(job.result && (job.result.results || job.result.items));
    if (rows.length) {
      var ul = make('ul');
      rows.slice(0, 12).forEach(function (row) {
        ul.appendChild(make('li', '', text(row.id, text(row.title, 'Quelle')) + ': ' + text(row.error, text(row.message, row.ok === false ? 'Fehler' : outcome(row.status)))));
      });
      if (rows.length > 12) ul.appendChild(make('li', '', 'Weitere Ergebnisse stehen im lokalen Statusbericht.'));
      results.appendChild(ul);
    }
  }

  function renderOverview() {
    var items = inventoryItems().filter(function (item) { return item.installed; });
    var count = state.inventoryError ? '—' : items.length;
    setText('stat-content', available() ? String(count) : '—');
    setText('stat-selected', state.inventoryError || state.sources.filter(function (s) { return s.enabled && s.provider !== 'local'; }).length + ' Quellen für Updates ausgewählt');
    var container = byId('overview-content');
    container.replaceChildren();
    if (!available()) {
      container.appendChild(make('p', 'empty-note', 'Verbinde deine Datenplatte, um ihren Bestand zu prüfen.'));
      return;
    }
    if (state.inventoryError) {
      container.appendChild(make('p', 'empty-note', state.inventoryError));
      return;
    }
    var groups = [
      { kind: 'zim', icon: '▤', title: 'Wissensarchive', detail: 'Geprüfte ZIM-Dateien' },
      { kind: 'map', icon: '⌖', title: 'Kartenmaterial', detail: 'Lokal installierte Kartenquellen' },
      { kind: 'file', icon: '▱', title: 'Weitere Inhalte', detail: 'Verwaltete Dateien' }
    ];
    groups.forEach(function (group) {
      var selected = items.filter(function (item) { return item.kind === group.kind; });
      var total = selected.reduce(function (sum, item) { return sum + (Number(item.size_bytes) || 0); }, 0);
      var row = make('div', 'summary-row');
      var title = make('div');
      var labels = make('span');
      labels.append(make('strong', '', group.title), make('small', '', group.detail));
      title.append(make('span', 'summary-icon', group.icon), labels);
      var value = make('span', 'summary-value');
      value.append(make('strong', '', selected.length + ' verfügbar'), make('small', '', total ? bytes(total) : 'Noch kein Download'));
      row.append(title, value);
      container.appendChild(row);
    });
    var worldRow = make('div', 'summary-row');
    var worldTitle = make('div');
    var worldLabels = make('span');
    worldLabels.append(make('strong', '', 'Weltweite Navigation'), make('small', '', 'CoMaps · vollständiges Weltarchiv'));
    worldTitle.append(make('span', 'summary-icon', '◎'), worldLabels);
    var worldValue = make('span', 'summary-value');
    worldValue.append(make('strong', '', worldReady() ? 'Archiv bereit' : 'Noch nicht bereit'), make('small', '', worldReady() ? 'Ausgabe ' + text(state.world.version, 'bestätigt') : (state.worldError ? 'Status nicht verfügbar' : 'Wissen & Karten öffnen')));
    worldRow.append(worldTitle, worldValue);
    container.appendChild(worldRow);
  }

  function showView(name, focus) {
    if (!byId('view-' + name)) return;
    state.view = name;
    document.querySelectorAll('.view').forEach(function (view) {
      var active = view.id === 'view-' + name;
      view.hidden = !active;
      view.classList.toggle('active', active);
    });
    document.querySelectorAll('.nav-button').forEach(function (button) {
      var active = button.dataset.view === name;
      button.classList.toggle('active', active);
      if (active) button.setAttribute('aria-current', 'page'); else button.removeAttribute('aria-current');
    });
    if (focus) {
      var heading = byId(name + '-heading');
      if (heading) {
        heading.tabIndex = -1;
        heading.focus({ preventScroll: true });
        window.scrollTo({ top: 0, behavior: 'auto' });
      }
    }
    if (!state.connected) return;
    if (name === 'setup') loadVolumes();
    if (name === 'files') loadFiles(state.filePath);
    if (name === 'health' && !state.health) loadHealth();
    if (name === 'library' && Date.now() - state.worldFetchedAt > 10000) loadWorld();
    if (name === 'cloud') loadCloud();
  }

  function renderWorld() {
    var data = state.world || {};
    var plan = data.plan && typeof data.plan === 'object' && !Array.isArray(data.plan) ? data.plan : {};
    var ready = available() && worldReady();
    var hasActive = !!data.active_path;
    var hasPlan = !!plan.version;
    var status = byId('world-badge');
    var description;
    var label;
    if (!available()) {
      label = 'Datenplatte erforderlich';
      description = 'Verbinde und registriere die externe Datenplatte, um den gespeicherten Weltarchivstand zu prüfen.';
    } else if (state.worldError) {
      label = 'Status nicht verfügbar';
      description = state.worldError + ' Ein zuvor angezeigter Bestand ist damit nicht erneut bestätigt.';
    } else if (!state.world) {
      label = state.worldLoading ? 'Wird geprüft …' : 'Noch nicht geprüft';
      description = 'Der tatsächliche Archivstand wurde noch nicht abgefragt.';
    } else if (ready) {
      label = 'Weltarchiv bereit';
      description = 'Die aktivierte Ausgabe ist vollständig geprüft und zur installierten CoMaps-Version kompatibel. Ein neuer Downloadplan verändert diesen aktiven Bestand erst nach erfolgreicher Prüfung.';
    } else if (!hasActive) {
      label = hasPlan ? 'Download noch erforderlich' : 'Noch kein Weltarchiv';
      description = 'Noch kein vollständiges Weltarchiv ist aktiviert. Solange eine aktive Ausgabe fehlt, beziehen sich die gemeldeten Fehlbestände auf den Downloadplan. Vorbereitete Teildownloads stehen rechts separat.';
    } else {
      label = 'Noch nicht einsatzbereit';
      description = 'Eine Ausgabe ist eingetragen, ihre Vollständigkeit und passende Laufzeit sind aber noch nicht gemeinsam bestätigt. Die offenen Voraussetzungen stehen unten.';
    }
    status.textContent = label;
    status.className = 'badge badge-' + (ready ? 'good' : (state.worldError || hasActive ? 'warning' : 'neutral'));
    byId('world-panel').classList.toggle('world-ready', ready);
    setText('world-description', description);
    setText('world-active-heading', hasActive ? 'Ausgabe ' + text(data.version, 'unbekannt') : 'Noch keine Ausgabe aktiv');
    setText('world-active-count', count(data.count) + ' von ' + count(data.file_count));
    setText('world-present-bytes', bytes(data.present_bytes));
    setText('world-missing-count', count(data.missing_count));
    setText('world-missing-bytes', bytes(data.missing_bytes));
    setText('world-compatibility', data.compatible === true
      ? 'Installierte CoMaps-Laufzeit: mit dieser Datenserie kompatibel.'
      : text(data.compatibility_reason, 'Eine passende CoMaps-Version ist noch nicht bestätigt. Sie gehört zum OfflineWerk-Abbild für dein Gerät; prüfe die Hinweise zu deiner installierten Version.'));
    setText('world-plan-heading', hasPlan ? 'Ausgabe ' + text(plan.version) : 'Noch kein Plan geprüft');
    setText('world-plan-count', count(plan.file_count));
    setText('world-plan-bytes', bytes(plan.total_bytes));
    setText('world-plan-date', hasPlan
      ? 'Plan geprüft: ' + date(plan.created_at) + '. Die bisher aktive Fassung bleibt während des Downloads erhalten.'
      : '„Plan prüfen“ ermittelt Ausgabe, Dateiliste und benötigten Platz, bevor das vollständige Archiv geladen wird.');
    var prepared = amount(data.downloaded_count);
    var plannedCount = amount(plan.file_count);
    var showProgress = hasPlan && prepared !== null && plannedCount !== null && plannedCount > 0;
    byId('world-progress-wrap').hidden = !showProgress;
    if (showProgress) {
      byId('world-progress').max = plannedCount;
      byId('world-progress').value = Math.min(prepared, plannedCount);
      setText('world-progress-label', count(prepared) + ' von ' + count(plannedCount) + ' Dateien vorbereitet' + (amount(data.downloaded_bytes) !== null ? ' · ' + bytes(data.downloaded_bytes) : '') + '. Freigabe und Aktivierung werden getrennt geprüft.');
    }
    var blockers = [];
    if (!available()) blockers.push('Registrierte Datenplatte verbinden und entsperren.');
    else if (state.worldError) blockers.push('Archivstatus erneut abrufen, bevor du mit dem Bestand weiterarbeitest.');
    else if (!state.world) blockers.push('Der erste Statusabruf steht noch aus.');
    else if (!ready) {
      if (!hasPlan && !hasActive) blockers.push('Zuerst den vollständigen Downloadplan prüfen.');
      if (!hasActive) blockers.push('Es ist noch keine vollständige Weltarchiv-Ausgabe aktiviert.');
      if (amount(data.missing_count) > 0) blockers.push(count(data.missing_count) + ' erforderliche Dateien fehlen im gemeldeten Bestand.');
      if (data.compatible !== true) blockers.push(text(data.compatibility_reason, 'Eine passende CoMaps-Version ist noch nicht bestätigt. Prüfe, ob du das OfflineWerk-Abbild für dein Gerät verwendest.'));
      if (!blockers.length) blockers.push('Der Server hat dieses Archiv noch nicht als bereit bestätigt.');
    }
    byId('world-blockers-wrap').hidden = !blockers.length;
    var blockerList = byId('world-blockers');
    blockerList.replaceChildren();
    blockers.forEach(function (message) { blockerList.appendChild(make('li', '', message)); });
    byId('world-last-error').hidden = !data.last_error;
    setText('world-last-error', data.last_error ? 'Letzter Lauf: ' + text(data.last_error) : '');
    var details = byId('world-details');
    details.replaceChildren();
    sourceMeta(details, 'Anbieter / Datenserie', text(data.provider, 'CoMaps') + ' / ' + text(data.series, text(plan.series, 'Noch nicht bekannt')));
    sourceMeta(details, 'Aktives Verzeichnis', text(data.active_path, 'Keine aktive Ausgabe'));
    sourceMeta(details, 'Vorheriges Verzeichnis', text(data.previous_path, 'Keine Vorversion vorhanden'));
    sourceMeta(details, 'Letzter erfolgreicher Lauf', data.last_success ? date(data.last_success) : 'Noch keiner');
    sourceMeta(details, 'Prüfwert des Planmanifests', text(plan.manifest_sha256, 'Noch kein geprüftes Manifest'));
    applyControls();
  }

  async function loadWorld() {
    if (state.worldLoading) return;
    if (!available()) {
      state.world = null;
      state.worldError = '';
      state.worldFetchedAt = 0;
      renderWorld();
      renderOverview();
      return;
    }
    state.worldLoading = true;
    renderWorld();
    try {
      var payload = await api('/api/world');
      if (!payload || typeof payload !== 'object' || Array.isArray(payload)) throw new Error('Die lokale Zentrale hat keinen gültigen Weltarchivstatus geliefert.');
      state.world = payload;
      state.worldError = '';
    } catch (error) {
      state.worldError = text(error.message, 'Der Weltarchivstatus konnte nicht gelesen werden.');
    } finally {
      state.worldLoading = false;
      state.worldFetchedAt = Date.now();
      renderWorld();
      renderOverview();
    }
  }

  async function startWorld(action) {
    if (action !== 'plan' && action !== 'update') return;
    var message = action === 'plan'
      ? 'Die Weltarchiv-Planprüfung wurde angenommen. Ausgabe und tatsächlicher Umfang erscheinen nach ihrem Abschluss.'
      : 'Der vollständige Weltarchiv-Download wurde angenommen. Erst die abschließende Prüfung gibt die neue Fassung frei.';
    var result = await mutation(function () { return api('/api/world/' + action, { method: 'POST', body: {} }); }, message);
    if (result) {
      await refreshStatus();
      await loadWorld();
      schedulePoll(1200);
    }
  }

  async function rollbackWorld() {
    if (!window.confirm('Die vorherige geprüfte Weltarchiv-Ausgabe wieder aktivieren? Der Server prüft dabei auch ihre Kompatibilität mit CoMaps.')) return;
    var result = await mutation(function () { return api('/api/world/rollback', { method: 'POST', body: {} }); }, 'Die Prüfung der Vorversion wurde gestartet. Sie wird erst nach erfolgreicher Prüfung wieder aktiviert.');
    if (result) {
      await refreshAll();
      schedulePoll(1200);
    }
  }

  async function openNavigation() {
    if (!worldReady() || !available()) return;
    await mutation(function () { return api('/api/navigation/open', { method: 'POST', body: {} }); }, 'Der lokale Startauftrag wurde an CoMaps übergeben. Prüfe das App-Fenster auf dem Desktop.');
  }

  async function loadVolumes() {
    var container = byId('volumes-list');
    container.replaceChildren(make('p', 'empty-note', 'Datenträger werden geprüft …'));
    try {
      var payload = await api('/api/volumes');
      state.volumes = list(payload.volumes);
      if (state.selectedVolume) {
        state.selectedVolume = state.volumes.find(function (volume) {
          return volume.filesystem_uuid === state.selectedVolume.filesystem_uuid && volume.mount_path === state.selectedVolume.mount_path && eligible(volume);
        }) || null;
      }
      renderVolumes();
    } catch (error) {
      state.volumes = [];
      state.selectedVolume = null;
      container.replaceChildren(make('p', 'empty-note', error.message));
      applyControls();
    }
  }

  async function openDisks() {
    await mutation(function () { return api('/api/setup/open-disks', { method: 'POST', body: {} }); }, 'Der Startauftrag für die Laufwerksverwaltung wurde übergeben. Wähle dort deine externe Datenplatte und klicke anschließend hier auf „Neu suchen“.');
  }

  function eligible(volume) {
    return volume.eligible === true && volume.writable !== false && volume.fstype === 'ext4' && !!volume.mount_path && !!volume.filesystem_uuid;
  }

  function renderVolumes() {
    var container = byId('volumes-list');
    container.replaceChildren();
    if (!state.volumes.length) {
      container.appendChild(make('p', 'empty-note', 'Keine geeigneten eingehängten Datenträger gefunden. Schließe deine externe HDD oder SSD an, entsperre sie gegebenenfalls und hänge ihre ext4-Partition über die Laufwerksverwaltung ein.'));
    }
    state.volumes.forEach(function (volume, index) {
      var label = make('label', 'volume-card');
      var usable = eligible(volume);
      var selected = state.selectedVolume && state.selectedVolume.filesystem_uuid === volume.filesystem_uuid && state.selectedVolume.mount_path === volume.mount_path;
      label.classList.toggle('selected', !!selected);
      label.classList.toggle('ineligible', !usable);
      var input = make('input');
      input.type = 'radio';
      input.name = 'volume';
      input.value = String(index);
      input.checked = !!selected;
      input.disabled = !usable || running() || state.pending > 0;
      input.addEventListener('change', function () {
        state.selectedVolume = volume;
        byId('setup-confirm').checked = false;
        renderVolumes();
        applyControls();
      });
      var detail = make('span', 'volume-details');
      detail.append(make('strong', '', text(volume.label, 'Datenträger ' + (index + 1))), make('small', 'mono', text(volume.mount_path, 'Nicht eingehängt')), make('small', '', text(volume.fstype, 'Unbekanntes Dateisystem') + ' · UUID ' + text(volume.filesystem_uuid, 'unbekannt')));
      if (!usable) detail.appendChild(make('small', 'volume-reason', text(volume.reason, 'Dieser Datenträger erfüllt die Voraussetzungen nicht.')));
      var size = make('span', 'volume-size', bytes(volume.free_bytes) + ' frei');
      size.appendChild(make('small', '', ' / ' + bytes(volume.size_bytes)));
      label.append(input, detail, size);
      container.appendChild(label);
    });
    applyControls();
  }

  async function setup(event) {
    event.preventDefault();
    if (!state.selectedVolume || !byId('setup-confirm').checked || running()) return;
    var volume = state.selectedVolume;
    var result = await mutation(function () {
      return api('/api/setup', { method: 'POST', body: { mount_path: volume.mount_path, filesystem_uuid: volume.filesystem_uuid } });
    }, 'Die Datenplatte ist registriert. Wähle als Nächstes deine Wissens- und Kartenquellen.');
    if (result) {
      byId('setup-confirm').checked = false;
      await refreshAll();
      showView('library', true);
    }
  }

  function formatKind(kind) {
    return kind === 'zim' ? 'Wissensarchiv · ZIM' : (kind === 'map' ? 'Offline-Karte' : 'Datei');
  }

  function formatProvider(provider) {
    if (provider === 'local') return 'Lokaler Import';
    if (provider === 'kiwix') return 'Kiwix-Katalog';
    if (provider === 'https') return 'Direkter HTTPS-Download';
    return text(provider, 'Quelle');
  }

  function sourceMeta(container, label, value) {
    var block = make('div');
    block.append(make('dt', '', label), make('dd', '', value));
    container.appendChild(block);
  }

  function actionButton(label, action, blocked) {
    var button = make('button', 'button button-secondary', label);
    button.type = 'button';
    button.dataset.storageAction = '';
    button.dataset.blocked = String(!!blocked);
    button.addEventListener('click', action);
    return button;
  }

  function renderSources() {
    var container = byId('sources-list');
    container.replaceChildren();
    var filtered = state.sources.filter(function (source) {
      return state.filter === 'all' || (state.filter === 'map' ? source.kind === 'map' : source.kind !== 'map');
    });
    setText('sources-count', state.sources.length + ' Quellen · ' + state.sources.filter(function (source) { return source.enabled && source.provider !== 'local'; }).length + ' für Updates ausgewählt');
    if (!available() || !filtered.length || state.sourcesError) {
      var empty = make('div', 'empty-state');
      empty.append(make('h2', '', state.sourcesError ? 'Quellen nicht geladen' : (!available() ? 'Deine Datenplatte wird benötigt' : 'Keine Quellen in dieser Auswahl')));
      empty.append(make('p', '', state.sourcesError || (!available() ? 'Verbinde und entsperre die registrierte Datenplatte, um den gespeicherten Katalog zu öffnen.' : 'Du kannst eine andere Kategorie auswählen oder eine eigene geprüfte Quelle ergänzen.')));
      container.appendChild(empty);
      applyControls();
      return;
    }
    filtered.forEach(function (source) {
      var data = sourceState(source);
      var isLocal = source.provider === 'local';
      var activeRecord = list(data.versions).find(function (record) { return record.version === data.active_version; }) || {};
      var card = make('article', 'source-card');
      var heading = make('div', 'source-heading');
      var title = make('div', 'source-title');
      title.append(make('h3', '', text(source.title, source.id)), make('span', 'source-subtitle', formatKind(source.kind) + ' · ' + formatProvider(source.provider)));
      heading.append(title, badge(data.installed ? 'Offline verfügbar' : 'Noch nicht geladen', data.installed ? 'good' : 'neutral'));
      card.appendChild(heading);
      if (source.description) card.appendChild(make('p', '', source.description));
      var meta = make('dl', 'source-meta');
      sourceMeta(meta, 'Letzter Erfolg', data.last_success ? date(data.last_success) : 'Noch keiner');
      sourceMeta(meta, 'Lokaler Umfang', data.installed ? bytes(data.size_bytes) : '—');
      sourceMeta(meta, 'Inhaltsstand', activeRecord.published_at ? date(activeRecord.published_at, true) : text(activeRecord.version_label, data.installed ? 'Kein Quellendatum bekannt' : '—'));
      sourceMeta(meta, 'Dateiname', text(activeRecord.filename, '—'));
      sourceMeta(meta, 'Aktive Version', data.active_version ? String(data.active_version).slice(0, 16) : '—');
      sourceMeta(meta, 'Vorherige Version', data.previous_version ? String(data.previous_version).slice(0, 16) : 'Keine vorhanden');
      card.appendChild(meta);
      if (data.last_error) card.appendChild(make('p', 'source-error', text(data.last_error, 'Beim letzten Lauf ist ein Fehler aufgetreten.')));
      if (isLocal) card.appendChild(make('p', 'muted', 'Dieser Bestand stammt aus einem geprüften lokalen Import. Eine neue Ausgabe über den Importbefehl übernehmen; es gibt dafür keinen automatischen Online-Download.'));
      var actions = make('div', 'source-actions');
      if (!isLocal) {
        var select = make('label', 'checkbox-line');
        var checkbox = make('input');
        checkbox.type = 'checkbox';
        checkbox.checked = !!source.enabled;
        checkbox.dataset.storageAction = '';
        checkbox.setAttribute('aria-label', text(source.title, source.id) + ' für Updates auswählen');
        checkbox.addEventListener('change', async function () {
          var enabled = checkbox.checked;
          checkbox.checked = !!source.enabled;
          var result = await mutation(function () { return api('/api/sources', { method: 'POST', body: { id: source.id, enabled: enabled } }); }, enabled ? 'Quelle für Updates ausgewählt.' : 'Quelle von weiteren Updates ausgenommen.');
          if (result) await loadContent();
        });
        select.append(checkbox, make('span', '', 'Ausgewählt'));
        actions.append(select, actionButton('Jetzt laden', function () { startUpdate([source.id]); }, !source.enabled));
      }
      if (source.provider === 'https') actions.appendChild(actionButton('Quelle bearbeiten', function () { editSource(source); }));
      actions.appendChild(actionButton('Vorversion', function () { rollback(source.id, text(source.title, source.id)); }, !data.previous_version));
      card.appendChild(actions);
      container.appendChild(card);
    });
    applyControls();
  }

  async function loadContent() {
    if (!available()) {
      state.sources = [];
      state.inventory = { items: [] };
      state.sourcesError = '';
      state.inventoryError = '';
      renderSources();
      renderOverview();
      return;
    }
    var results = await Promise.allSettled([api('/api/catalog'), api('/api/inventory')]);
    if (results[0].status === 'fulfilled') {
      state.sources = list(results[0].value.sources);
      state.sourcesError = '';
    } else {
      state.sources = [];
      state.sourcesError = results[0].reason.message;
    }
    if (results[1].status === 'fulfilled') {
      state.inventory = results[1].value || { items: [] };
      state.inventoryError = '';
    } else {
      state.inventory = { items: [] };
      state.inventoryError = results[1].reason.message;
    }
    renderSources();
    renderOverview();
    renderStatus();
  }

  async function addSource(event) {
    event.preventDefault();
    var kind = byId('source-kind').value;
    var source = {
      id: byId('source-id').value.trim(),
      title: byId('source-title').value.trim(),
      kind: kind,
      provider: 'https',
      url: byId('source-url').value.trim(),
      sha256: byId('source-sha').value.trim().toLowerCase(),
      max_bytes: Math.round(Number(byId('source-max').value) * 1024 * 1024 * 1024),
      enabled: byId('source-enabled').checked,
      format: kind === 'zim' ? 'zim' : (kind === 'map' ? 'mbtiles' : 'file'),
      version: byId('source-version').value.trim()
    };
    if (!source.url.startsWith('https://') || !/^[a-f0-9]{64}$/.test(source.sha256) || !Number.isSafeInteger(source.max_bytes) || source.max_bytes < 1 || source.max_bytes > Math.pow(1024, 4)) {
      notify('Prüfe HTTPS-Adresse, SHA-256 und die maximale Dateigröße.', true);
      return;
    }
    if (state.sources.some(function (item) { return item.id === source.id; }) && state.editingSource !== source.id) {
      notify('Diese Kennung ist bereits vergeben. Bearbeite die vorhandene HTTPS-Quelle über ihre Quellkarte oder wähle eine neue Kennung.', true);
      return;
    }
    var result = await mutation(function () { return api('/api/sources', { method: 'POST', body: source }); }, 'Quelle gespeichert. Starte den Inhaltslauf, um diese Fassung herunterzuladen und zu prüfen.');
    if (result) {
      resetSourceForm();
      byId('source-details').open = false;
      await loadContent();
    }
  }

  function editSource(source) {
    state.editingSource = source.id;
    byId('source-id').value = source.id;
    byId('source-id').readOnly = true;
    byId('source-title').value = text(source.title, source.id);
    byId('source-kind').value = source.kind;
    byId('source-kind').disabled = true;
    byId('source-url').value = text(source.url);
    byId('source-sha').value = text(source.sha256);
    byId('source-version').value = text(source.version);
    byId('source-max').value = Math.max(0.01, Math.ceil(Number(source.max_bytes || 100 * Math.pow(1024, 3)) / Math.pow(1024, 3) * 100) / 100);
    byId('source-enabled').checked = !!source.enabled;
    byId('cancel-source-edit').hidden = false;
    setText('source-form-summary', 'Quelle bearbeiten: ' + text(source.title, source.id));
    byId('source-details').open = true;
    byId('source-url').focus();
  }

  function resetSourceForm() {
    state.editingSource = null;
    byId('source-form').reset();
    byId('source-id').readOnly = false;
    byId('source-kind').disabled = false;
    byId('cancel-source-edit').hidden = true;
    setText('source-form-summary', 'Eigene geprüfte Quelle hinzufügen');
  }

  async function startUpdate(ids) {
    var result = await mutation(function () { return api('/api/update', { method: 'POST', body: ids ? { ids: ids } : {} }); }, 'Der Inhaltslauf wurde angenommen. Sein tatsächlicher Stand erscheint oben.');
    if (result) {
      await refreshStatus();
      schedulePoll(1200);
    }
  }

  async function rollback(id, title) {
    if (!window.confirm('Für „' + title + '“ die vorherige geprüfte Version wieder aktivieren? Die neuere Version bleibt auf dem Datenträger erhalten.')) return;
    var result = await mutation(function () { return api('/api/rollback', { method: 'POST', body: { id: id } }); }, 'Die vorherige geprüfte Version wurde aktiviert.');
    if (result) await refreshAll();
  }

  function renderCloud() {
    var status = byId('cloud-config-status');
    status.replaceChildren();
    var intro = make('div');
    var configured = !!state.cloud.config_present && available();
    status.classList.toggle('callout-success', configured);
    intro.appendChild(make('h2', '', configured ? 'Bisherige Cloud-Konfiguration vorhanden' : 'Cloud-Verbindungen im Dashboard einrichten'));
    intro.appendChild(make('p', '', state.cloudError || (configured
      ? 'Bisherige rclone-Konfiguration erkannt. Sie wird durch den neuen Zugangstresor nicht automatisch verschlüsselt. Bestehende Aufträge bleiben hier verfügbar.'
      : 'Öffne Cloud2OfflineWerk im Dashboard für neue verschlüsselte Verbindungen, Erstsicherung und inkrementelle Abzüge.')));
    var modern = make('a', 'button secondary', 'Cloud2OfflineWerk öffnen'); modern.href='/dashboard#app=cloud'; intro.appendChild(modern);
    status.appendChild(intro);
    var container = byId('cloud-profiles');
    container.replaceChildren();
    var profiles = list(state.cloud.profiles);
    if (!available() || !profiles.length || state.cloudError) {
      var empty = make('div', 'empty-state');
      empty.append(make('h2', '', !available() ? 'Datenplatte erforderlich' : 'Noch keine Downloadaufträge'), make('p', '', state.cloudError || (!available() ? 'Cloud-Profile werden auf deiner externen Datenplatte gespeichert.' : 'Neue Verbindungen richtest du im Dashboard ein. Dieses Formular verwaltet vorhandene rclone-Konfigurationen.')));
      container.appendChild(empty);
    }
    profiles.forEach(function (profile) {
      var card = make('article', 'source-card');
      var heading = make('div', 'source-heading');
      var title = make('div', 'source-title');
      title.append(make('h3', '', text(profile.label, profile.id)), make('span', 'source-subtitle mono', profile.remote));
      heading.append(title, badge(profile.enabled ? 'Ausgewählt' : 'Pausiert', profile.enabled ? 'good' : 'neutral'));
      var meta = make('dl', 'source-meta');
      sourceMeta(meta, 'Letzter Erfolg', profile.last_success ? date(profile.last_success) : 'Noch keiner');
      sourceMeta(meta, 'Richtung', 'Cloud → Datenplatte');
      card.append(heading, meta);
      if (profile.last_error) card.appendChild(make('p', 'source-error', text(profile.last_error, 'Der letzte Abzug konnte nicht abgeschlossen werden.')));
      var actions = make('div', 'source-actions');
      var toggle = make('label', 'checkbox-line');
      var input = make('input');
      input.type = 'checkbox';
      input.checked = !!profile.enabled;
      input.dataset.storageAction = '';
      input.setAttribute('aria-label', text(profile.label, profile.id) + ' für Cloud-Abzüge auswählen');
      input.addEventListener('change', async function () {
        var enabled = input.checked;
        input.checked = !!profile.enabled;
        var body = { id: profile.id, label: profile.label, remote: profile.remote, enabled: enabled };
        var result = await mutation(function () { return api('/api/cloud', { method: 'POST', body: body }); }, enabled ? 'Downloadauftrag aktiviert.' : 'Downloadauftrag pausiert.');
        if (result) await loadCloud();
      });
      toggle.append(input, make('span', '', 'Ausgewählt'));
      actions.append(toggle, actionButton('Jetzt herunterladen', function () { runCloud([profile.id]); }, !profile.enabled || !configured));
      card.appendChild(actions);
      container.appendChild(card);
    });
    applyControls();
  }

  async function loadCloud() {
    if (!available()) {
      state.cloud = { profiles: [], config_present: false };
      state.cloudError = '';
      renderCloud();
      return;
    }
    try {
      state.cloud = await api('/api/cloud');
      state.cloudError = '';
    } catch (error) {
      state.cloud = { profiles: [], config_present: false };
      state.cloudError = error.message;
    }
    renderCloud();
  }

  async function addCloud(event) {
    event.preventDefault();
    var profile = {
      id: byId('cloud-id').value.trim(),
      label: byId('cloud-label').value.trim(),
      remote: byId('cloud-remote').value.trim(),
      enabled: byId('cloud-enabled').checked
    };
    if (!/^[a-zA-Z0-9][a-zA-Z0-9_.-]*:[^\r\n\0]*$/.test(profile.remote)) {
      notify('Gib eine benannte rclone-Quelle im Format zugang:Ordner ein.', true);
      return;
    }
    var result = await mutation(function () { return api('/api/cloud', { method: 'POST', body: profile }); }, 'Downloadauftrag gespeichert. Die Anmeldung wird beim tatsächlichen Abzug geprüft.');
    if (result) {
      byId('cloud-form').reset();
      await loadCloud();
    }
  }

  async function configureCloud() {
    await mutation(function () { return api('/api/cloud/configure', { method: 'POST', body: {} }); }, 'Der Startauftrag für den Cloud-Anmeldeassistenten wurde übergeben. Schließe die Anmeldung im geöffneten Fenster ab und aktualisiere danach den Status dieser Seite.');
  }

  async function runCloud(ids) {
    var result = await mutation(function () { return api('/api/cloud/run', { method: 'POST', body: ids ? { ids: ids } : {} }); }, 'Der Cloud-Abzug wurde angenommen. Sein tatsächlicher Stand erscheint oben.');
    if (result) {
      await refreshStatus();
      schedulePoll(1200);
    }
  }

  function safeFilePath(path) {
    if (typeof path !== 'string' || path.includes('\0') || path.includes('\\') || path.startsWith('/')) return false;
    var parts = path.split('/');
    return FILE_ROOTS.includes(parts[0]) && !parts.some(function (part) { return part === '..' || part === '.'; });
  }

  function filePathDisplay(path) {
    var mount = state.status && state.status.storage && state.status.storage.mount_path;
    return (mount ? mount.replace(/\/+$/, '') + '/offlinewerk/' : 'offlinewerk/') + path;
  }

  function renderBreadcrumb(path) {
    var container = byId('file-breadcrumb');
    container.replaceChildren();
    var parts = path.replace(/\/+$/, '').split('/');
    parts.forEach(function (part, index) {
      if (index) container.appendChild(make('span', '', '/'));
      var button = make('button', '', part);
      button.type = 'button';
      button.addEventListener('click', function () { loadFiles(parts.slice(0, index + 1).join('/') + '/'); });
      container.appendChild(button);
    });
  }

  async function loadFiles(path) {
    var table = byId('file-list');
    if (!safeFilePath(path)) {
      notify('Dieser Dateipfad ist nicht freigegeben.', true);
      return;
    }
    state.filePath = path;
    byId('file-root').value = path.split('/')[0];
    renderBreadcrumb(path);
    var placeholder = make('tr');
    var placeholderCell = make('td', 'empty-note', available() ? 'Verzeichnis wird gelesen …' : 'Verbinde deine registrierte Datenplatte, um lokale Dateien zu öffnen.');
    placeholderCell.colSpan = 4;
    placeholder.appendChild(placeholderCell);
    table.replaceChildren(placeholder);
    if (!available()) return;
    try {
      var response = await api('/api/files?path=' + encodeURIComponent(path));
      if (state.filePath !== path) return;
      var entries = list(response.entries);
      table.replaceChildren();
      if (response.truncated) notify('Dieser Ordner enthält mehr als 1.000 Einträge. Die Zentrale zeigt die ersten 1.000; der vollständige Bestand ist im Linux-Dateimanager verfügbar.');
      if (!entries.length) {
        placeholderCell.textContent = 'Dieser Ordner ist noch leer.';
        table.appendChild(placeholder);
        return;
      }
      entries.sort(function (a, b) { return Number(!!b.is_dir) - Number(!!a.is_dir) || text(a.name).localeCompare(text(b.name), 'de'); });
      entries.forEach(function (entry) {
        var row = make('tr');
        var nameCell = make('td', 'file-name');
        nameCell.appendChild(make('span', 'file-symbol', entry.is_dir ? '▱' : '·'));
        var entryPath = text(entry.path);
        if (!entryPath) entryPath = path.replace(/\/?$/, '/') + text(entry.name);
        if (entry.is_dir && safeFilePath(entryPath)) {
          var folder = make('button', '', entry.name);
          folder.type = 'button';
          folder.addEventListener('click', function () { loadFiles(entryPath.replace(/\/?$/, '/')); });
          nameCell.appendChild(folder);
        } else nameCell.appendChild(make('span', '', entry.name));
        row.append(nameCell, make('td', 'muted', entry.is_dir ? 'Ordner' : 'Datei'), make('td', 'align-right', entry.is_dir ? '—' : bytes(entry.size_bytes)));
        var actionCell = make('td');
        if (!entry.is_dir && safeFilePath(entryPath)) {
          var large = Number(entry.size_bytes) > MAX_BROWSER_DOWNLOAD;
          var action = make('button', 'text-button', large ? 'Lokalen Pfad zeigen' : 'Herunterladen ↓');
          action.type = 'button';
          action.addEventListener('click', function () {
            if (large) showLocalPath(entryPath); else downloadFile(entryPath, text(entry.name, 'datei'), action);
          });
          actionCell.appendChild(action);
        }
        row.appendChild(actionCell);
        table.appendChild(row);
      });
    } catch (error) {
      if (state.filePath !== path) return;
      placeholderCell.textContent = error.message;
      table.replaceChildren(placeholder);
    }
  }

  function showLocalPath(path) {
    state.localFilePath = filePathDisplay(path);
    setText('file-local-path-text', state.localFilePath);
    byId('file-local-path').hidden = false;
  }

  async function downloadFile(path, name, button) {
    if (!safeFilePath(path)) return;
    button.disabled = true;
    var originalLabel = button.textContent;
    button.textContent = 'Wird gelesen …';
    var controller = new AbortController();
    var timeout = setTimeout(function () { controller.abort(); }, 120000);
    try {
      var response = await fetch('/files/' + path.split('/').map(encodeURIComponent).join('/'), {
        headers: { 'X-Offlinewerk-Token': state.token },
        credentials: 'same-origin',
        cache: 'no-store',
        signal: controller.signal
      });
      if (!response.ok) {
        var payload;
        try { payload = await response.json(); } catch (_) { payload = {}; }
        throw new Error(text(payload.error, 'Die Datei konnte nicht gelesen werden.'));
      }
      var declaredSize = Number(response.headers.get('Content-Length'));
      if (declaredSize > MAX_BROWSER_DOWNLOAD) {
        if (response.body) await response.body.cancel();
        showLocalPath(path);
        throw new Error('Die Datei ist zu groß für den Browser-Download. Ihr lokaler Pfad wird unter der Dateiliste angezeigt.');
      }
      var chunks = [];
      var size = 0;
      if (!response.body) throw new Error('Der Browser unterstützt das begrenzte Lesen dieser Datei nicht. Öffne sie im lokalen Dateimanager.');
      var reader = response.body.getReader();
      while (true) {
        var part = await reader.read();
        if (part.done) break;
        size += part.value.length;
        if (size > MAX_BROWSER_DOWNLOAD) {
          await reader.cancel();
          showLocalPath(path);
          throw new Error('Der Browser-Download wurde wegen der Dateigröße beendet. Verwende den angezeigten lokalen Dateipfad.');
        }
        chunks.push(part.value);
      }
      var blob = new Blob(chunks, { type: 'application/octet-stream' });
      var url = URL.createObjectURL(blob);
      var link = make('a');
      link.href = url;
      link.download = name;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 60000);
    } catch (error) {
      notify(error.name === 'AbortError' ? 'Der Dateidownload hat zu lange gedauert. Öffne die Datei über den Dateimanager.' : error.message, true);
    } finally {
      clearTimeout(timeout);
      button.disabled = false;
      button.textContent = originalLabel;
    }
  }

  async function copyFilePath() {
    try {
      await navigator.clipboard.writeText(state.localFilePath);
      notify('Lokaler Dateipfad kopiert.');
    } catch (_) {
      notify('Der Browser erlaubt keinen Zwischenablagezugriff. Markiere und kopiere den angezeigten Pfad.');
    }
  }

  async function loadHealth() {
    byId('run-health').disabled = true;
    try {
      state.health = await api('/api/health');
      renderHealth();
    } catch (error) {
      state.health = { ready: false, summary: error.message, checks: [] };
      renderHealth();
    } finally { applyControls(); }
  }

  function renderHealth() {
    var data = state.health || {};
    var checks = list(data.checks);
    var summary = byId('health-summary');
    summary.classList.toggle('good', data.ready === true);
    summary.classList.toggle('warning', data.ready !== true);
    summary.replaceChildren();
    var body = make('div');
    body.append(make('h2', '', data.ready === true ? 'Technische Voraussetzungen erfüllt' : 'Es gibt noch offene Voraussetzungen'), make('p', '', text(data.summary, data.ready === true ? 'Die automatischen Prüfungen waren erfolgreich. Führe zusätzlich die praktische Offline-Abnahme durch.' : 'Die folgende Liste zeigt den aktuellen Stand. Fehlende Inhalte werden nicht als bereit gezählt.')));
    summary.append(make('span', 'health-symbol', data.ready === true ? '✓' : '!'), body);
    var container = byId('health-checks');
    container.replaceChildren();
    checks.forEach(function (check) {
      var good = check.ok === true || check.status === 'ok' || check.status === 'pass' || check.status === 'ready';
      var warning = check.status === 'warning' || check.status === 'skip' || check.status === 'unknown';
      var row = make('article', 'check-row');
      var description = make('div');
      description.append(make('strong', '', text(check.name, text(check.title, check.id))), make('p', '', text(check.message, text(check.detail))));
      row.append(description, badge(good ? 'Erfüllt' : (warning ? 'Prüfen' : 'Offen'), good ? 'good' : 'warning'));
      container.appendChild(row);
    });
    if (!checks.length) container.appendChild(make('p', 'empty-note', 'Keine einzelnen Prüfergebnisse verfügbar.'));
  }

  async function refreshStatus() {
    var previous = state.status;
    try {
      state.status = await api('/api/status');
      byId('auth-panel').hidden = true;
      byId('views').hidden = false;
      connection(true);
      renderStatus();
      var hadStorage = !!(previous && previous.storage && previous.storage.available);
      var hasStorage = available();
      var jobFinished = !!(previous && previous.job && previous.job.running && !running());
      if (previous && ((hadStorage !== hasStorage) || jobFinished)) {
        await Promise.allSettled([loadContent(), loadCloud(), loadWorld()]);
        if (state.view === 'files') await loadFiles(state.filePath);
        if (state.view === 'health') await loadHealth();
      } else if (hasStorage && ((running() && text(state.status.job.kind).startsWith('world-') && Date.now() - state.worldFetchedAt >= 5000) || (state.view === 'library' && Date.now() - state.worldFetchedAt >= 30000))) {
        await loadWorld();
      }
      return true;
    } catch (error) {
      connection(false);
      if (!state.token) needAuthentication();
      return false;
    }
  }

  async function refreshAll() {
    if (state.refreshing) return;
    state.refreshing = true;
    byId('refresh-all').disabled = true;
    try {
      var ok = await refreshStatus();
      if (!ok) {
        if (state.token) notify('Die lokale Zentrale ist nicht erreichbar. Starte OfflineWerk auf deinem Rechner und lade den Status erneut.', true);
        return;
      }
      await Promise.allSettled([loadContent(), loadCloud(), loadWorld()]);
      if (state.view === 'setup') await loadVolumes();
      if (state.view === 'files') await loadFiles(state.filePath);
      if (state.view === 'health') await loadHealth();
    } finally {
      state.refreshing = false;
      byId('refresh-all').disabled = false;
      applyControls();
    }
  }

  function schedulePoll(delay) {
    clearTimeout(state.pollTimer);
    state.pollTimer = setTimeout(poll, delay || 5000);
  }

  async function poll() {
    if (state.polling) return;
    state.polling = true;
    try {
      if (state.token && !state.refreshing && (!document.hidden || running())) await refreshStatus();
    } finally {
      state.polling = false;
      schedulePoll(running() ? 2500 : 7000);
    }
  }

  function bindEvents() {
    document.querySelectorAll('[data-view]').forEach(function (button) { button.addEventListener('click', function () { showView(button.dataset.view, true); }); });
    document.querySelectorAll('[data-go]').forEach(function (button) { button.addEventListener('click', function () { showView(button.dataset.go, true); }); });
    document.querySelectorAll('[data-filter]').forEach(function (button) {
      button.addEventListener('click', function () {
        state.filter = button.dataset.filter;
        document.querySelectorAll('[data-filter]').forEach(function (candidate) {
          candidate.classList.toggle('active', candidate === button);
          candidate.setAttribute('aria-pressed', String(candidate === button));
        });
        renderSources();
      });
    });
    byId('dismiss-notice').addEventListener('click', function () { byId('notice').hidden = true; });
    byId('refresh-all').addEventListener('click', refreshAll);
    byId('scan-volumes').addEventListener('click', loadVolumes);
    byId('open-disks').addEventListener('click', openDisks);
    byId('setup-confirm').addEventListener('change', applyControls);
    byId('setup-form').addEventListener('submit', setup);
    byId('source-form').addEventListener('submit', addSource);
    byId('cancel-source-edit').addEventListener('click', resetSourceForm);
    byId('cloud-form').addEventListener('submit', addCloud);
    byId('update-content').addEventListener('click', function () { startUpdate(); });
    byId('world-plan').addEventListener('click', function () { startWorld('plan'); });
    byId('world-update').addEventListener('click', function () { startWorld('update'); });
    byId('world-rollback').addEventListener('click', rollbackWorld);
    byId('world-open').addEventListener('click', openNavigation);
    byId('run-cloud').addEventListener('click', function () { runCloud(); });
    byId('configure-cloud').addEventListener('click', configureCloud);
    byId('file-root').addEventListener('change', function () { loadFiles(byId('file-root').value + '/'); });
    byId('refresh-files').addEventListener('click', function () { loadFiles(state.filePath); });
    byId('copy-file-path').addEventListener('click', copyFilePath);
    byId('run-health').addEventListener('click', loadHealth);
    byId('open-map').addEventListener('click', function (event) { if (byId('open-map').getAttribute('aria-disabled') === 'true') event.preventDefault(); });
    byId('open-knowledge').addEventListener('click', function (event) { if (byId('open-knowledge').getAttribute('aria-disabled') === 'true') event.preventDefault(); });
    byId('auth-form').addEventListener('submit', async function (event) {
      event.preventDefault();
      setToken(byId('auth-token').value);
      byId('auth-token').value = '';
      await refreshAll();
      if (state.connected && !state.status.configured) showView('setup', false);
      schedulePoll();
    });
    document.addEventListener('visibilitychange', function () { if (!document.hidden && state.token) schedulePoll(100); });
  }

  async function start() {
    bootstrapToken();
    bindEvents();
    applyControls();
    if (!state.token) { needAuthentication(); return; }
    await refreshAll();
    if (state.connected && !state.status.configured) showView('setup', false);
    schedulePoll();
  }

  start();
}());
