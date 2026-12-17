// Telefonbuch (ehem. BSNR-Checker) Management Functionality
let editingRow = null;
let currentSuggestionIndex = -1;

document.addEventListener('DOMContentLoaded', function() {
    const addForm = document.getElementById('addDoctorForm');
    const resetBtn = document.getElementById('resetForm');
    const successModal = new bootstrap.Modal(document.getElementById('successModal'));
    const addAnotherBtn = document.getElementById('addAnotherBtn');

    // Setup autocomplete for Fachrichtung
    setupAutocomplete();
    setupContactTypeToggle();

    // Enter-Navigation durch alle Felder
    setupEnterNavigation();

    // Add Doctor Form
    addForm.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const formData = {
            typ: document.getElementById('newTyp').value,
            name: document.getElementById('newName').value.trim(),
            fachrichtung: canonicalCategory(document.getElementById('newFachrichtung').value, currentContactType()),
            bsnr: document.getElementById('newBsnr').value.trim(),
            adresse: document.getElementById('newAdresse').value.trim(),
            telefon: document.getElementById('newTelefon').value.trim(),
            fax: document.getElementById('newFax').value.trim(),
            email: document.getElementById('newEmail').value.trim()
        };

        try {
            const response = await fetch('/add_doctor', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(formData)
            });

            const result = await response.json();
            
            if (result.success) {
                formData.fachrichtung = result.fachrichtung || formData.fachrichtung;
                formData.typ = result.typ || formData.typ;
                addRowToTable(result.id, formData);
                
                // Show success modal
                document.getElementById('modalMessage').textContent = 'Kontakt erfolgreich hinzugefügt!';
                document.getElementById('modalSubMessage').textContent = 'Drücken Sie Enter oder klicken Sie "Weiteren hinzufügen" für den nächsten Kontakt.';
                successModal.show();
                
                // Reset form und fokussiere erstes Feld
                addForm.reset();
                
                // Nach Modal-Schließung fokussieren
                setTimeout(() => {
                    document.getElementById('newName').focus();
                }, 100);
            }
        } catch (error) {
            alert('Fehler beim Hinzufügen des Kontakts!');
            console.error(error);
        }
    });

    // Reset Form
    resetBtn.addEventListener('click', function() {
        addForm.reset();
        document.getElementById('newName').focus();
    });

    // Add Another Button
    addAnotherBtn.addEventListener('click', function() {
        successModal.hide();
        // Reset form und fokussiere erstes Feld
        addForm.reset();
        document.getElementById('newName').focus();
    });

    // Enter-Taste Unterstützung nach erfolgreichem Hinzufügen
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Enter' && document.querySelector('.modal.show')) {
            e.preventDefault();
            addAnotherBtn.click();
        }
    });

    // Setup table editing
    setupTableEditing();

    // Focus first input
    document.getElementById('newName').focus();
});

function setupEnterNavigation() {
    const formFields = ['newTyp', 'newName', 'newFachrichtung', 'newBsnr', 'newAdresse', 'newTelefon', 'newFax', 'newEmail'];
    
    formFields.forEach((fieldId, index) => {
        const field = document.getElementById(fieldId);
        
        field.addEventListener('keydown', function(e) {
            if (e.key === 'Enter') {
                // Prüfen ob Autocomplete-Suggestions sichtbar sind
                const suggestionsDiv = document.getElementById('fachrichtungSuggestions');
                if (fieldId === 'newFachrichtung' && 
                    suggestionsDiv && 
                    suggestionsDiv.style.display === 'block' && 
                    currentSuggestionIndex >= 0) {
                    // Autocomplete-Auswahl bestätigen
                    const suggestions = suggestionsDiv.querySelectorAll('.suggestion-item');
                    if (suggestions[currentSuggestionIndex]) {
                        const value = suggestions[currentSuggestionIndex].textContent;
                        this.value = value;
                        hideSuggestions();
                    }
                }
                
                e.preventDefault();
                
                // Wenn wir beim letzten Feld sind, Form abschicken
                if (index === formFields.length - 1) {
                    // Nur submitten wenn alle Pflichtfelder ausgefüllt sind
                    const name = document.getElementById('newName').value.trim();
                    const fachrichtung = document.getElementById('newFachrichtung').value.trim();
                    const bsnr = document.getElementById('newBsnr').value.trim(); // optional
                    
                    if (name && fachrichtung) { // Hinweis (bsnr) nicht mehr zwingend
                        document.getElementById('addDoctorForm').dispatchEvent(new Event('submit'));
                    }
                } else {
                    // Zum nächsten Feld springen
                    const nextField = document.getElementById(formFields[index + 1]);
                    nextField.focus();
                }
            }
        });
    });
}

function currentContactType() {
    const field = document.getElementById('newTyp');
    return field && field.value === 'arzt' ? 'arzt' : 'sonstiges';
}

function categoryList(kind) {
    const all = Array.isArray(typeof CATEGORIES !== 'undefined' ? CATEGORIES : null) ? CATEGORIES : [];
    const fromObjects = all
        .map(item => (item && typeof item === 'object' ? item.name : item))
        .filter(Boolean);
    const fallback = (typeof FACHRICHTUNGEN !== 'undefined' ? FACHRICHTUNGEN : []).slice();
    const names = fromObjects.length ? fromObjects : fallback;
    if (!kind) {
        return names;
    }
    const preferred = all
        .filter(item => item && item.kind === kind)
        .map(item => item.name)
        .filter(Boolean);
    const rest = names.filter(name => !preferred.includes(name));
    return preferred.concat(rest);
}

function canonicalCategory(value, kind) {
    const typed = (value || '').trim();
    if (!typed) return '';
    const pool = categoryList(kind).concat(categoryList());
    const match = pool.find(name => name.toLowerCase() === typed.toLowerCase());
    return match || typed;
}

function setupContactTypeToggle() {
    const typ = document.getElementById('newTyp');
    if (!typ) return;
    typ.addEventListener('change', function() {
        updateBsnrLabel();
        hideSuggestions();
    });
    updateBsnrLabel();
}

function updateBsnrLabel() {
    const label = document.getElementById('newBsnrLabel');
    const input = document.getElementById('newBsnr');
    if (!label || !input) return;
    if (currentContactType() === 'arzt') {
        label.textContent = 'BSNR';
        input.placeholder = '9-stellige Betriebsstättennummer';
    } else {
        label.textContent = 'Hinweise';
        input.placeholder = 'optional (z.B. 24h, Notdienst)';
    }
}

function setupAutocomplete() {
    const fachrichtungInput = document.getElementById('newFachrichtung');
    const suggestionsDiv = document.getElementById('fachrichtungSuggestions');

    fachrichtungInput.addEventListener('input', function() {
        const value = this.value.toLowerCase();
        if (value.length < 1) {
            hideSuggestions();
            return;
        }
        const preferred = categoryList(currentContactType());
        const matches = [...new Set(preferred.filter(fach => fach.toLowerCase().includes(value)))];
        showSuggestions(matches, suggestionsDiv);
    });

    fachrichtungInput.addEventListener('keydown', function(e) {
        const suggestions = suggestionsDiv.querySelectorAll('.suggestion-item');
        
        if (e.key === 'ArrowDown') {
            e.preventDefault();
            currentSuggestionIndex = Math.min(currentSuggestionIndex + 1, suggestions.length - 1);
            updateSuggestionSelection(suggestions);
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            currentSuggestionIndex = Math.max(currentSuggestionIndex - 1, -1);
            updateSuggestionSelection(suggestions);
        } else if (e.key === 'Enter') {
            const hasVisible = suggestionsDiv.style.display === 'block' && suggestions.length;
            if (hasVisible && currentSuggestionIndex >= 0 && suggestions[currentSuggestionIndex]) {
                e.preventDefault();
                e.stopImmediatePropagation();
                selectSuggestion(suggestions[currentSuggestionIndex].dataset.value || suggestions[currentSuggestionIndex].textContent);
                return;
            }
            const value = fachrichtungInput.value.trim();
            const canonical = canonicalCategory(value, currentContactType());
            if (value && canonical.toLowerCase() === value.toLowerCase() && categoryList().some(f => f.toLowerCase() === value.toLowerCase())) {
                fachrichtungInput.value = canonical;
                return;
            }
            if (value && !categoryList().some(f => f.toLowerCase() === value.toLowerCase())) {
                e.preventDefault();
                e.stopImmediatePropagation();
                if (confirm(`Kategorie "${value}" hinzufügen?`)) {
                    addInlineCategory(value).then(okName => {
                        if (okName) {
                            selectSuggestion(okName);
                        }
                    });
                }
            }
        } else if (e.key === 'Tab') {
            hideSuggestions();
        }
    });
}

async function addInlineCategory(name) {
    try {
        const res = await fetch('/add_category_inline', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({name, kind: currentContactType()})
        });
        const data = await res.json();
        if (data.success) {
            if (data.created) {
                FACHRICHTUNGEN.push(data.name);
                if (typeof CATEGORIES !== 'undefined') {
                    CATEGORIES.push({name: data.name, kind: currentContactType()});
                }
                showTemporarySuccess(`Kategorie "${data.name}" hinzugefügt`);
            }
            return data.name;
        }
    } catch (e) { console.error(e); }
    alert('Kategorie konnte nicht hinzugefügt werden');
    return '';
}

function showSuggestions(matches, container) {
    if (matches.length === 0) {
        hideSuggestions();
        return;
    }

    const html = matches.map((match, index) => `
        <div class="suggestion-item ${index === 0 ? 'active' : ''}" data-value="${escapeHtml(match)}">
            ${escapeHtml(match)}
        </div>
    `).join('');

    container.innerHTML = html;
    container.style.display = 'block';
    currentSuggestionIndex = 0;
    container.querySelectorAll('.suggestion-item').forEach(item => {
        item.addEventListener('mousedown', function(e) {
            e.preventDefault();
            selectSuggestion(this.dataset.value);
        });
    });
}

function hideSuggestions() {
    const suggestionsDiv = document.getElementById('fachrichtungSuggestions');
    suggestionsDiv.style.display = 'none';
    currentSuggestionIndex = -1;
}

function updateSuggestionSelection(suggestions) {
    suggestions.forEach((item, index) => {
        item.classList.toggle('active', index === currentSuggestionIndex);
    });
}

function selectSuggestion(value) {
    document.getElementById('newFachrichtung').value = value;
    hideSuggestions();
    // Fokus jetzt korrekt auf Hinweis-Feld (optional, aber nächstes logisches Feld)
    document.getElementById('newBsnr').focus();
}

function setupTableEditing() {
    // Edit buttons
    document.querySelectorAll('.edit-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const doctorId = this.dataset.id;
            const row = this.closest('tr');
            toggleEdit(row, doctorId);
        });
    });

    // Deep-Link aus Kategorien-Popup: /manage?edit=123
    const params = new URLSearchParams(window.location.search);
    const editId = params.get('edit');
    if (editId) {
        const row = document.querySelector(`#doctorsTable tr[data-id="${editId}"]`);
        const btn = row && row.querySelector(`.edit-btn[data-id="${editId}"]`);
        if (row && btn) {
            row.scrollIntoView({behavior: 'smooth', block: 'center'});
            toggleEdit(row, editId);
            params.delete('edit');
            const next = params.toString();
            window.history.replaceState({}, '', next ? `/manage?${next}` : '/manage');
        }
    }

    // Delete buttons
    document.querySelectorAll('.delete-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const doctorId = this.dataset.id;
            const doctorName = this.closest('tr').querySelector('[data-field="name"]').textContent;
            
            if (confirm(`Möchten Sie ${doctorName} wirklich löschen?`)) {
                deleteDoctor(doctorId, this.closest('tr'));
            }
        });
    });
}

function toggleEdit(row, doctorId) {
    if (editingRow && editingRow !== row) {
        // Cancel other edit
        cancelEdit(editingRow);
    }

    const editables = row.querySelectorAll('.editable');
    const editBtn = row.querySelector('.edit-btn');
    
    if (row.classList.contains('editing')) {
        // Save changes
        saveEdit(row, doctorId);
    } else {
        // Start editing
        editingRow = row;
        row.classList.add('editing');
        
        editables.forEach(cell => {
            const value = cell.textContent;
            const field = cell.dataset.field;
            
            if (field === 'typ') {
                const select = document.createElement('select');
                select.className = 'form-select form-select-sm';
                const current = row.dataset.typ === 'arzt' ? 'arzt' : 'sonstiges';
                select.innerHTML = `
                    <option value="sonstiges" ${current === 'sonstiges' ? 'selected' : ''}>Sonstiges</option>
                    <option value="arzt" ${current === 'arzt' ? 'selected' : ''}>Arzt</option>
                `;
                cell.innerHTML = '';
                cell.appendChild(select);
            } else if (field === 'fachrichtung') {
                const select = document.createElement('select');
                select.className = 'form-select form-select-sm';
                const options = [];
                const seen = new Set();
                [value.trim(), ...FACHRICHTUNGEN].forEach(fach => {
                    if (!fach || seen.has(fach.toLowerCase())) return;
                    seen.add(fach.toLowerCase());
                    options.push(fach);
                });
                select.innerHTML = options.map(fach =>
                    `<option value="${escapeHtml(fach)}" ${fach.toLowerCase() === value.trim().toLowerCase() ? 'selected' : ''}>${escapeHtml(fach)}</option>`
                ).join('');
                cell.innerHTML = '';
                cell.appendChild(select);
            } else {
                const input = document.createElement('input');
                input.type = 'text';
                input.className = 'form-control form-control-sm';
                input.value = value;
                cell.innerHTML = '';
                cell.appendChild(input);
            }
        });
        
        editBtn.innerHTML = '<i class="fas fa-save"></i>';
        editBtn.className = 'btn btn-sm btn-success edit-btn';
    }
}

async function saveEdit(row, doctorId) {
    const editables = row.querySelectorAll('.editable');
    const data = {};
    
    editables.forEach(cell => {
        const field = cell.dataset.field;
        const input = cell.querySelector('input, select');
        data[field] = input.value;
    });
    if (data.typ === 'Arzt' || data.typ === 'arzt') {
        data.typ = 'arzt';
    } else {
        data.typ = 'sonstiges';
    }

    try {
        const response = await fetch(`/update_doctor/${doctorId}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data)
        });

        const result = await response.json();
        
        if (result.success) {
            // Update display
            editables.forEach(cell => {
                const field = cell.dataset.field;
                if (field === 'typ') {
                    cell.textContent = data[field] === 'arzt' ? 'Arzt' : 'Sonstiges';
                    row.dataset.typ = data[field];
                } else if (field === 'fachrichtung') {
                    cell.textContent = result.fachrichtung || data[field];
                } else {
                    cell.textContent = data[field];
                }
            });
            
            row.classList.remove('editing');
            const editBtn = row.querySelector('.edit-btn');
            editBtn.innerHTML = '<i class="fas fa-edit"></i>';
            editBtn.className = 'btn btn-sm btn-outline-primary edit-btn';
            editingRow = null;
            
            showTemporarySuccess('Änderungen gespeichert!');
        }
    } catch (error) {
        alert('Fehler beim Speichern!');
        console.error(error);
    }
}

function cancelEdit(row) {
    // Restore original values - would need to store them
    location.reload(); // Simple solution for now
}

async function deleteDoctor(doctorId, row) {
    try {
        const response = await fetch(`/delete_doctor/${doctorId}`, {
            method: 'DELETE'
        });

        const result = await response.json();
        
        if (result.success) {
            row.remove();
            showTemporarySuccess('Kontakt gelöscht!');
        }
    } catch (error) {
        alert('Fehler beim Löschen!');
        console.error(error);
    }
}

function addRowToTable(id, data) {
    const tbody = document.getElementById('doctorsTable');
    const newRow = document.createElement('tr');
    newRow.dataset.id = id;
    
    newRow.dataset.typ = data.typ === 'arzt' ? 'arzt' : 'sonstiges';
    newRow.innerHTML = `
        <td class="editable" data-field="typ">${data.typ === 'arzt' ? 'Arzt' : 'Sonstiges'}</td>
        <td class="editable" data-field="name">${escapeHtml(data.name)}</td>
        <td class="editable" data-field="fachrichtung">${escapeHtml(data.fachrichtung)}</td>
        <td class="editable" data-field="bsnr">${escapeHtml(data.bsnr)}</td>
        <td class="editable" data-field="adresse">${escapeHtml(data.adresse || '')}</td>
        <td class="editable" data-field="telefon">${escapeHtml(data.telefon || '')}</td>
        <td class="editable" data-field="fax">${escapeHtml(data.fax || '')}</td>
        <td class="editable" data-field="email">${escapeHtml(data.email || '')}</td>
        <td>
            <button class="btn btn-sm btn-outline-primary edit-btn" data-id="${id}">
                <i class="fas fa-edit"></i>
            </button>
            <a href="/export/contact/${id}.vcf" class="btn btn-sm btn-outline-secondary" title="vCard">
                <i class="fas fa-address-card"></i>
            </a>
            <button class="btn btn-sm btn-outline-danger delete-btn" data-id="${id}">
                <i class="fas fa-trash"></i>
            </button>
        </td>
    `;
    
    // Insert in alphabetical order
    const rows = Array.from(tbody.querySelectorAll('tr'));
    const insertIndex = rows.findIndex(row => {
        const name = row.querySelector('[data-field="name"]').textContent;
        return name.localeCompare(data.name) > 0;
    });
    
    if (insertIndex === -1) {
        tbody.appendChild(newRow);
    } else {
        tbody.insertBefore(newRow, rows[insertIndex]);
    }
    
    // Setup event listeners for new row
    setupRowEvents(newRow);
}

function setupRowEvents(row) {
    const editBtn = row.querySelector('.edit-btn');
    const deleteBtn = row.querySelector('.delete-btn');
    
    editBtn.addEventListener('click', function() {
        const doctorId = this.dataset.id;
        toggleEdit(row, doctorId);
    });
    
    deleteBtn.addEventListener('click', function() {
        const doctorId = this.dataset.id;
        const doctorName = row.querySelector('[data-field="name"]').textContent;
        
        if (confirm(`Möchten Sie ${doctorName} wirklich löschen?`)) {
            deleteDoctor(doctorId, row);
        }
    });
}

function showTemporarySuccess(message) {
    // Erstelle Toast-Container falls nicht vorhanden
    if (!document.querySelector('#toastContainer')) {
        const container = document.createElement('div');
        container.id = 'toastContainer';
        container.style.cssText = 'position: fixed; top: 20px; right: 20px; z-index: 10000; pointer-events: none;';
        document.body.appendChild(container);
    }
    
    // Erstelle Toast-Nachricht
    const toast = document.createElement('div');
    toast.className = 'toast-notification';
    toast.style.cssText = `
        background: #28a745;
        color: white;
        padding: 1rem 1.5rem;
        border-radius: 10px;
        margin-bottom: 10px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
        opacity: 0;
        transform: translateX(100%);
        transition: all 0.3s ease;
        pointer-events: auto;
        max-width: 350px;
        position: relative;
        border-left: 4px solid #1e7e34;
    `;
    
    toast.innerHTML = `
        <div style="display: flex; align-items: center; gap: 10px;">
            <i class="fas fa-check-circle"></i>
            <span>${message}</span>
        </div>
    `;
    
    document.getElementById('toastContainer').appendChild(toast);
    
    // Animiere Toast ein
    setTimeout(() => {
        toast.style.opacity = '1';
        toast.style.transform = 'translateX(0)';
    }, 100);
    
    // Auto-hide nach 3 Sekunden
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => {
            if (toast.parentElement) {
                toast.remove();
            }
        }, 300);
    }, 3000);
}

function escapeHtml(unsafe) {
    if (!unsafe) return '';
    return unsafe
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
