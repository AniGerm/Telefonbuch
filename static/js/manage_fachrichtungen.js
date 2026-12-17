// Fachrichtungen Management JavaScript

document.addEventListener('DOMContentLoaded', function() {
    // Neue Fachrichtung hinzufügen
    document.getElementById('addFachrichtungForm').addEventListener('submit', function(e) {
        e.preventDefault();
        
        const name = document.getElementById('newFachrichtungName').value.trim();
        
        if (!name) {
            showMessage('Bitte geben Sie eine Fachrichtung ein.', 'warning');
            return;
        }
        
        fetch('/add_fachrichtung', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ name: name, kind: document.getElementById('newFachrichtungKind').value })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                showMessage('Fachrichtung erfolgreich hinzugefügt!', 'success');
                setTimeout(() => {
                    location.reload();
                }, 1000);
            } else {
                showMessage(data.message || 'Fehler beim Hinzufügen der Fachrichtung', 'danger');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            showMessage('Netzwerkfehler beim Hinzufügen', 'danger');
        });
    });
    
    // Form zurücksetzen
    document.getElementById('resetFachrichtungForm').addEventListener('click', function() {
        document.getElementById('addFachrichtungForm').reset();
        document.getElementById('newFachrichtungName').focus();
    });
    
    // Bearbeiten/Speichern/Abbrechen
    document.addEventListener('click', function(e) {
        const row = e.target.closest('tr');
        if (!row) return;
        
        const fachrichtungId = row.dataset.id;
        
        // Bearbeiten
        if (e.target.closest('.edit-fachrichtung')) {
            startEditFachrichtung(row);
        }
        
        // Speichern
        else if (e.target.closest('.save-fachrichtung')) {
            saveFachrichtung(row, fachrichtungId);
        }
        
        // Abbrechen
        else if (e.target.closest('.cancel-fachrichtung')) {
            cancelEditFachrichtung(row);
        }
        
        // Löschen
        else if (e.target.closest('.delete-fachrichtung')) {
            const fachrichtungName = row.querySelector('.fachrichtung-name').textContent;
            const btn = e.target.closest('.delete-fachrichtung');
            const contactCount = Number(btn?.dataset.contactCount || 0);
            showDeleteModal(fachrichtungId, fachrichtungName, contactCount);
        }
    });
    
    // Delete Modal Confirm
    document.getElementById('confirmDeleteFachrichtung').addEventListener('click', function() {
        const fachrichtungId = this.dataset.fachrichtungId;
        const deleteContacts = this.dataset.deleteContacts === '1';
        deleteFachrichtung(fachrichtungId, deleteContacts);
    });
});

function startEditFachrichtung(row) {
    const nameSpan = row.querySelector('.fachrichtung-name');
    const nameInput = row.querySelector('.fachrichtung-edit');
    const editBtn = row.querySelector('.edit-fachrichtung');
    const saveBtn = row.querySelector('.save-fachrichtung');
    const cancelBtn = row.querySelector('.cancel-fachrichtung');
    const deleteBtn = row.querySelector('.delete-fachrichtung');
    
    // Speichere ursprünglichen Wert
    nameInput.dataset.originalValue = nameSpan.textContent;
    
    // UI umschalten
    nameSpan.style.display = 'none';
    nameInput.style.display = 'block';
    nameInput.focus();
    
    editBtn.style.display = 'none';
    saveBtn.style.display = 'inline-block';
    cancelBtn.style.display = 'inline-block';
    deleteBtn.style.display = 'none';
}

function saveFachrichtung(row, fachrichtungId) {
    const nameInput = row.querySelector('.fachrichtung-edit');
    const newName = nameInput.value.trim();
    
    if (!newName) {
        showMessage('Name darf nicht leer sein', 'warning');
        return;
    }
    
    fetch(`/update_fachrichtung/${fachrichtungId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ name: newName })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // UI aktualisieren
            const nameSpan = row.querySelector('.fachrichtung-name');
            nameSpan.textContent = newName;
            exitEditMode(row);
            showMessage('Fachrichtung erfolgreich aktualisiert!', 'success');
        } else {
            showMessage(data.message || 'Fehler beim Speichern', 'danger');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showMessage('Netzwerkfehler beim Speichern', 'danger');
    });
}

function cancelEditFachrichtung(row) {
    const nameInput = row.querySelector('.fachrichtung-edit');
    nameInput.value = nameInput.dataset.originalValue;
    exitEditMode(row);
}

function exitEditMode(row) {
    const nameSpan = row.querySelector('.fachrichtung-name');
    const nameInput = row.querySelector('.fachrichtung-edit');
    const editBtn = row.querySelector('.edit-fachrichtung');
    const saveBtn = row.querySelector('.save-fachrichtung');
    const cancelBtn = row.querySelector('.cancel-fachrichtung');
    const deleteBtn = row.querySelector('.delete-fachrichtung');
    
    nameSpan.style.display = 'block';
    nameInput.style.display = 'none';
    
    editBtn.style.display = 'inline-block';
    saveBtn.style.display = 'none';
    cancelBtn.style.display = 'none';
    deleteBtn.style.display = 'inline-block';
}

function showDeleteModal(fachrichtungId, fachrichtungName, contactCount, contactNames) {
    document.getElementById('deleteFachrichtungName').textContent = fachrichtungName;
    const confirmBtn = document.getElementById('confirmDeleteFachrichtung');
    confirmBtn.dataset.fachrichtungId = fachrichtungId;

    const emptyHint = document.getElementById('deleteFachrichtungEmptyHint');
    const contactsHint = document.getElementById('deleteFachrichtungContactsHint');
    const countEl = document.getElementById('deleteFachrichtungContactCount');
    const previewEl = document.getElementById('deleteFachrichtungContactPreview');
    const count = Number(contactCount || 0);

    if (count > 0) {
        emptyHint.classList.add('d-none');
        contactsHint.classList.remove('d-none');
        countEl.textContent = String(count);
        if (Array.isArray(contactNames) && contactNames.length) {
            const shown = contactNames.slice(0, 8).join(', ');
            previewEl.textContent = contactNames.length > 8
                ? `${shown} …`
                : shown;
        } else {
            previewEl.textContent = '';
        }
        confirmBtn.dataset.deleteContacts = '1';
        confirmBtn.innerHTML = '<i class="fas fa-trash"></i> Kategorie und alle Kontakte löschen';
    } else {
        emptyHint.classList.remove('d-none');
        contactsHint.classList.add('d-none');
        confirmBtn.dataset.deleteContacts = '0';
        confirmBtn.innerHTML = '<i class="fas fa-trash"></i> Löschen';
    }

    const modal = new bootstrap.Modal(document.getElementById('deleteFachrichtungModal'));
    modal.show();
}

function deleteFachrichtung(fachrichtungId, deleteContacts) {
    fetch(`/delete_fachrichtung/${fachrichtungId}`, {
        method: 'DELETE',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({delete_contacts: !!deleteContacts}),
    })
    .then(response => response.json())
    .then(data => {
        if (data.needs_confirm) {
            const name = document.getElementById('deleteFachrichtungName').textContent;
            showDeleteModal(fachrichtungId, name, data.contact_count, data.contacts || []);
            return;
        }

        const modal = bootstrap.Modal.getInstance(document.getElementById('deleteFachrichtungModal'));
        if (modal) modal.hide();

        if (data.success) {
            showMessage(data.message || 'Kategorie erfolgreich gelöscht!', 'success');
            setTimeout(() => {
                location.reload();
            }, 1000);
        } else {
            showMessage(data.message || 'Fehler beim Löschen', 'danger');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showMessage('Netzwerkfehler beim Löschen', 'danger');
    });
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
        <div class="row justify-content-center">
            <div class="col-lg-8">
                <div class="alert ${alertClass} alert-dismissible fade show" role="alert">
                    <i class="fas ${icon}"></i> ${message}
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                </div>
            </div>
        </div>
    `;
    
    // Auto-hide success messages
    if (type === 'success') {
        setTimeout(() => {
            const alert = container.querySelector('.alert');
            if (alert) {
                bootstrap.Alert.getOrCreateInstance(alert).close();
            }
        }, 3000);
    }
}
