// Backup & Restore JavaScript

document.addEventListener('DOMContentLoaded', function() {
    const backupFileInput = document.getElementById('backupFile');
    const restoreButton = document.getElementById('restoreButton');
    const restoreForm = document.getElementById('restoreForm');

    backupFileInput.addEventListener('change', function() {
        restoreButton.disabled = !this.files.length;
    });

    restoreButton.addEventListener('click', function() {
        const file = backupFileInput.files[0];

        if (!file) {
            showMessage('Bitte wählen Sie eine Backup-Datei aus.', 'warning');
            return;
        }

        if (!file.name.endsWith('.db')) {
            showMessage('Bitte wählen Sie eine gültige .db-Datei aus.', 'warning');
            return;
        }

        if (!confirm(`Möchten Sie die Datenbank wirklich mit "${file.name}" überschreiben?\n\nAlle aktuellen Daten werden ersetzt!\nEin automatisches Backup wird erstellt.`)) {
            return;
        }

        const loadingModal = new bootstrap.Modal(document.getElementById('loadingModal'));
        loadingModal.show();

        const formData = new FormData();
        formData.append('backup_file', file);

        fetch('/restore_backup', {
            method: 'POST',
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            loadingModal.hide();

            if (data.success) {
                showMessage(data.message || 'Backup erfolgreich wiederhergestellt!', 'success');
                restoreForm.reset();
                restoreButton.disabled = true;
                setTimeout(() => {
                    window.location.href = '/';
                }, 2000);
            } else {
                showMessage(data.message || 'Fehler beim Wiederherstellen des Backups', 'danger');
            }
        })
        .catch(error => {
            loadingModal.hide();
            console.error('Error:', error);
            showMessage('Netzwerkfehler beim Wiederherstellen', 'danger');
        });
    });

    const dropZone = document.querySelector('.card-body');

    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, highlight, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, unhighlight, false);
    });

    function highlight() {
        dropZone.classList.add('drag-over');
    }

    function unhighlight() {
        dropZone.classList.remove('drag-over');
    }

    dropZone.addEventListener('drop', handleDrop, false);

    function handleDrop(e) {
        const dt = e.dataTransfer;
        const files = dt.files;

        if (files.length > 0) {
            const file = files[0];
            if (file.name.endsWith('.db')) {
                backupFileInput.files = files;
                restoreButton.disabled = false;
                showMessage(`Datei "${file.name}" ausgewählt. Klicken Sie auf "Wiederherstellen".`, 'info');
            } else {
                showMessage('Nur .db-Dateien sind erlaubt.', 'warning');
            }
        }
    }

    setupAutoBackupUi();
    setupSystemUpdateUi();
});

function setupAutoBackupUi() {
    const form = document.getElementById('autoBackupForm');
    const listEl = document.getElementById('backupList');
    const hintEl = document.getElementById('backupStatusHint');
    const btnNow = document.getElementById('btnBackupNow');
    if (!form || !listEl) return;

    const enabledEl = document.getElementById('backupEnabled');
    const dirEl = document.getElementById('backupDir');
    const keepEl = document.getElementById('backupKeep');
    const intervalEl = document.getElementById('backupInterval');

    function formatBytes(n) {
        const v = Number(n) || 0;
        if (v < 1024) return `${v} B`;
        if (v < 1024 * 1024) return `${(v / 1024).toFixed(1)} KB`;
        return `${(v / (1024 * 1024)).toFixed(1)} MB`;
    }

    function renderList(data) {
        const backups = (data && data.backups) || [];
        const settings = (data && data.settings) || {};
        if (hintEl) {
            let scheduleHint = '–';
            if (settings.enabled) {
                if (!backups.length || data.overdue) {
                    scheduleHint = 'nächstes Auto-Backup: jetzt fällig (beim nächsten Prüflauf)';
                } else if (data.next_due_at) {
                    scheduleHint = `nächstes Auto-Backup ca. ${new Date(data.next_due_at * 1000).toLocaleString('de-DE')}`;
                }
            } else {
                scheduleHint = 'Auto-Backup aus';
            }
            hintEl.textContent = `${backups.length} Datei(en) · ${scheduleHint}`;
        }
        if (!backups.length) {
            listEl.innerHTML = '<p class="text-muted mb-0">Noch keine Backups im Verzeichnis.</p>';
            return;
        }
        const rows = backups.slice(0, 20).map((b) => {
            const when = b.mtime_iso ? new Date(b.mtime * 1000).toLocaleString('de-DE') : '';
            return `<tr><td class="font-monospace">${escapeHtml(b.name)}</td><td>${escapeHtml(when)}</td><td>${formatBytes(b.size)}</td></tr>`;
        }).join('');
        listEl.innerHTML = `<div class="table-responsive"><table class="table table-sm table-striped mb-0"><thead><tr><th>Datei</th><th>Datum</th><th>Größe</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    }

    function escapeHtml(value) {
        return String(value || '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    async function loadStatus() {
        try {
            const res = await fetch('/api/backup/status');
            const data = await res.json();
            const s = data.settings || {};
            if (enabledEl) enabledEl.checked = !!s.enabled;
            if (dirEl) dirEl.value = s.backup_dir || '';
            if (keepEl) keepEl.value = s.keep_count || 10;
            if (intervalEl) intervalEl.value = s.interval_hours || 24;
            renderList(data);
        } catch (err) {
            listEl.innerHTML = '<div class="alert alert-danger mb-0">Backup-Status konnte nicht geladen werden.</div>';
        }
    }

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        try {
            const res = await fetch('/api/backup/settings', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    enabled: enabledEl ? enabledEl.checked : true,
                    backup_dir: dirEl ? dirEl.value.trim() : '',
                    keep_count: keepEl ? Number(keepEl.value) : 10,
                    interval_hours: intervalEl ? Number(intervalEl.value) : 24,
                }),
            });
            const data = await res.json();
            if (!res.ok || !data.success) {
                showMessage(data.message || 'Speichern fehlgeschlagen', 'danger');
                return;
            }
            const removed = (data.removed || []).length;
            showMessage(
                removed
                    ? `Einstellungen gespeichert. ${removed} ältere Backup(s) entfernt.`
                    : 'Einstellungen gespeichert.',
                'success'
            );
            await loadStatus();
        } catch (err) {
            showMessage('Netzwerkfehler beim Speichern', 'danger');
        }
    });

    if (btnNow) {
        btnNow.addEventListener('click', async () => {
            btnNow.disabled = true;
            try {
                const res = await fetch('/api/backup/run', {method: 'POST'});
                const data = await res.json();
                if (!res.ok || data.success === false) {
                    showMessage(data.message || 'Backup fehlgeschlagen', 'danger');
                } else {
                    showMessage(`Backup erstellt: ${data.name || ''}`, 'success');
                    await loadStatus();
                }
            } catch (err) {
                showMessage('Netzwerkfehler beim Backup', 'danger');
            } finally {
                btnNow.disabled = false;
            }
        });
    }

    loadStatus();
}

function setupSystemUpdateUi() {
    const container = document.getElementById('systemUpdateContainer');
    const channelSel = document.getElementById('updateChannel');
    const btnCheck = document.getElementById('btnCheckUpdate');
    const btnApply = document.getElementById('btnApplyUpdate');
    const btnRestart = document.getElementById('btnRestartService');
    if (!container || !btnCheck) return;

    let lastStatus = null;

    async function loadStatus(fetchRemote) {
        const channel = channelSel ? channelSel.value : 'stable';
        container.innerHTML = '<span class="text-muted">Prüfe…</span>';
        try {
            const res = await fetch(`/api/system/update/status?channel=${encodeURIComponent(channel)}&fetch=${fetchRemote ? '1' : '0'}`);
            const data = await res.json();
            lastStatus = data;
            renderStatus(data);
        } catch (err) {
            container.innerHTML = '<div class="alert alert-danger mb-0">Status konnte nicht geladen werden.</div>';
            if (btnApply) btnApply.disabled = true;
        }
    }

    function renderStatus(data) {
        const mode = data.mode || (data.is_git_repo ? 'git' : 'deb');
        if (mode === 'git' && data.is_git_repo === false) {
            container.innerHTML = `<div class="alert alert-info mb-0">${escapeHtml(data.error || 'Git-Updates brauchen eine Git-Installation.')}</div>`;
            if (btnApply) btnApply.disabled = true;
            return;
        }

        const current = data.current || {};
        const target = data.target || {};
        let html = `<p class="mb-2">Installierte Version: <strong class="font-monospace">${escapeHtml(current.version || '–')}</strong>`;
        if (current.exact_tag) html += ` <span class="badge bg-secondary">${escapeHtml(current.exact_tag)}</span>`;
        if (mode === 'deb') html += ' <span class="badge bg-primary">.deb</span>';
        if (current.is_dirty) html += ' <span class="badge bg-warning text-dark">dirty</span>';
        html += '</p>';

        if (data.error) {
            html += `<div class="alert alert-warning py-2">${escapeHtml(data.error)}</div>`;
        }

        if (data.update_available && target) {
            const label = target.tag || target.branch || target.short || '';
            html += `<div class="alert alert-warning mb-2" style="background:#fef3c7;border-color:#f59e0b;">
                <strong>Neue Version verfügbar:</strong> <code>${escapeHtml(label)}</code>
                <div class="small text-muted mt-1">${escapeHtml(target.message || '')}</div>
            </div>`;
            if (btnApply) btnApply.disabled = false;
        } else if (!data.error) {
            html += '<div class="alert alert-success py-2 mb-0">Sie sind auf dem neuesten Stand.</div>';
            if (btnApply) btnApply.disabled = true;
        } else if (btnApply) {
            btnApply.disabled = true;
        }

        if (mode === 'deb' && data.packaged === false) {
            html += '<p class="small text-muted mt-2 mb-0">Tipp: Mit dem <code>.deb</code>-Paket installieren, dann klappt Einspielen inkl. Dienst-Neustart am einfachsten.</p>';
        }
        container.innerHTML = html;
    }

    function escapeHtml(value) {
        return String(value || '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    btnCheck.addEventListener('click', () => loadStatus(true));
    if (channelSel) channelSel.addEventListener('change', () => loadStatus(false));

    function dismissLoadingModal(loadingModal) {
        try {
            if (loadingModal) loadingModal.hide();
        } catch (e) { /* ignore */ }
        document.querySelectorAll('.modal-backdrop').forEach((el) => el.remove());
        document.body.classList.remove('modal-open');
        document.body.style.removeProperty('overflow');
        document.body.style.removeProperty('padding-right');
    }

    if (btnApply) {
        btnApply.addEventListener('click', async () => {
            if (!confirm('Software-Update jetzt einspielen? Der Dienst wird danach neu gestartet.')) return;
            btnApply.disabled = true;
            const loadingEl = document.getElementById('loadingModal');
            const loadingText = document.getElementById('loadingText');
            let loadingModal = null;
            if (loadingEl && window.bootstrap) {
                if (loadingText) loadingText.textContent = 'Update wird heruntergeladen und installiert…';
                loadingModal = bootstrap.Modal.getOrCreateInstance(loadingEl);
                loadingModal.show();
            }
            container.innerHTML = '<div class="alert alert-info mb-0">Update läuft — bitte warten…</div>';
            try {
                const body = {
                    channel: channelSel ? channelSel.value : 'stable',
                    target_tag: (lastStatus && lastStatus.target && lastStatus.target.tag) || null,
                };
                const res = await fetch('/api/system/update/apply', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(body),
                });
                let data = {};
                try {
                    data = await res.json();
                } catch (parseErr) {
                    data = {success: false, message: 'Ungültige Server-Antwort'};
                }
                if (!res.ok || !data.success) {
                    const msg = data.message || 'Update fehlgeschlagen';
                    container.innerHTML = `<div class="alert alert-danger mb-0">${escapeHtml(msg)}</div>`;
                    showMessage(msg, 'danger');
                    btnApply.disabled = false;
                    await loadStatus(false);
                    return;
                }
                const okMsg = data.message || `Update auf ${data.new_version || 'neue Version'} — Dienst startet neu…`;
                showMessage(okMsg, 'success');
                container.innerHTML = `<div class="alert alert-success mb-0">${escapeHtml(okMsg)} Seite wird gleich neu geladen…</div>`;
                // Dienst-Neustart abwarten, dann UI mit neuer Version laden
                setTimeout(() => {
                    window.location.reload();
                }, 3500);
            } catch (err) {
                const msg = 'Update-Anfrage fehlgeschlagen (ggf. Neustart läuft oder Zeitüberschreitung).';
                container.innerHTML = `<div class="alert alert-warning mb-0">${escapeHtml(msg)}</div>`;
                showMessage(msg, 'warning');
                btnApply.disabled = false;
                // Nach Verbindungsabbruch durch Neustart: kurz warten und neu laden
                setTimeout(() => {
                    window.location.reload();
                }, 4000);
            } finally {
                dismissLoadingModal(loadingModal);
            }
        });
    }

    if (btnRestart) {
        btnRestart.addEventListener('click', async () => {
            if (!confirm('Telefonbuch-Dienst jetzt neu starten?')) return;
            try {
                const res = await fetch('/api/system/restart', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({}),
                });
                const data = await res.json();
                if (!res.ok || !data.success) {
                    showMessage(data.message || 'Neustart fehlgeschlagen', 'danger');
                    return;
                }
                showMessage('Neustart ausgelöst…', 'success');
            } catch (err) {
                showMessage('Neustart ausgelöst (Verbindung unterbrochen).', 'info');
            }
        });
    }

    loadStatus(false);
}

function showMessage(message, type) {
    const container = document.getElementById('messageContainer');
    const alertClass = type === 'success' ? 'alert-success' :
                     type === 'warning' ? 'alert-warning' :
                     type === 'danger' ? 'alert-danger' : 'alert-info';

    const icon = type === 'success' ? 'fa-check-circle' :
                type === 'warning' ? 'fa-exclamation-triangle' :
                type === 'danger' ? 'fa-times-circle' : 'fa-info-circle';

    container.innerHTML = `
        <div class="row justify-content-center mb-3">
            <div class="col-lg-8">
                <div class="alert ${alertClass} alert-dismissible fade show" role="alert">
                    <i class="fas ${icon}"></i> ${message}
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                </div>
            </div>
        </div>
    `;

    if (type === 'success' || type === 'info') {
        setTimeout(() => {
            const alert = container.querySelector('.alert');
            if (alert) {
                bootstrap.Alert.getOrCreateInstance(alert).close();
            }
        }, 3000);
    }
}
