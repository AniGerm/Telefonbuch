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
            showDeleteModal(fachrichtungId, fachrichtungName);
        }
    });
    
    // Delete Modal Confirm
    document.getElementById('confirmDeleteFachrichtung').addEventListener('click', function() {
        const fachrichtungId = this.dataset.fachrichtungId;
        deleteFachrichtung(fachrichtungId);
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

function showDeleteModal(fachrichtungId, fachrichtungName) {
    document.getElementById('deleteFachrichtungName').textContent = fachrichtungName;
    document.getElementById('confirmDeleteFachrichtung').dataset.fachrichtungId = fachrichtungId;
    
    const modal = new bootstrap.Modal(document.getElementById('deleteFachrichtungModal'));
    modal.show();
}

function deleteFachrichtung(fachrichtungId) {
    fetch(`/delete_fachrichtung/${fachrichtungId}`, {
        method: 'DELETE'
    })
    .then(response => response.json())
    .then(data => {
        const modal = bootstrap.Modal.getInstance(document.getElementById('deleteFachrichtungModal'));
        modal.hide();
        
        if (data.success) {
            showMessage('Fachrichtung erfolgreich gelöscht!', 'success');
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
