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
    
    // Bearbeiten/Speichern/Abbrechen / Kontakte-Popup
    document.addEventListener('click', function(e) {
        const contactsBtn = e.target.closest('.category-contacts-btn');
        if (contactsBtn) {
            e.preventDefault();
            openCategoryContactsModal(
                Number(contactsBtn.dataset.categoryId),
                contactsBtn.dataset.categoryName || ''
            );
            return;
        }

        const row = e.target.closest('#fachrichtungenTable tr');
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

    const contactsBody = document.getElementById('categoryContactsBody');
    if (contactsBody) {
        contactsBody.addEventListener('click', function(e) {
            const delBtn = e.target.closest('.category-contact-delete');
            if (!delBtn) return;
            const contactId = Number(delBtn.dataset.id);
            const contactName = delBtn.dataset.name || 'Kontakt';
            const categoryId = Number(document.getElementById('categoryContactsModal').dataset.categoryId || 0);
            if (!contactId || !confirm(`Kontakt „${contactName}“ wirklich löschen?`)) return;
            deleteCategoryContact(contactId, categoryId);
        });
    }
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

function escapeHtml(value) {
    return String(value || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

function openCategoryContactsModal(categoryId, categoryName) {
    const modalEl = document.getElementById('categoryContactsModal');
    if (!modalEl || !categoryId) return;
    modalEl.dataset.categoryId = String(categoryId);
    document.getElementById('categoryContactsTitle').textContent = categoryName || '';
    document.getElementById('categoryContactsLoading').classList.remove('d-none');
    document.getElementById('categoryContactsEmpty').classList.add('d-none');
    document.getElementById('categoryContactsTableWrap').classList.add('d-none');
    document.getElementById('categoryContactsBody').innerHTML = '';
    const manageLink = document.getElementById('categoryContactsManageLink');
    if (manageLink) manageLink.href = '/manage';

    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    modal.show();
    loadCategoryContacts(categoryId);
}

function loadCategoryContacts(categoryId) {
    fetch(`/api/fachrichtung/${categoryId}/contacts`)
        .then((res) => res.json())
        .then((data) => {
            document.getElementById('categoryContactsLoading').classList.add('d-none');
            if (!data.success) {
                showMessage(data.message || 'Kontakte konnten nicht geladen werden', 'danger');
                return;
            }
            document.getElementById('categoryContactsTitle').textContent = data.category_name || '';
            const contacts = data.contacts || [];
            const emptyEl = document.getElementById('categoryContactsEmpty');
            const wrapEl = document.getElementById('categoryContactsTableWrap');
            const body = document.getElementById('categoryContactsBody');
            if (!contacts.length) {
                emptyEl.classList.remove('d-none');
                wrapEl.classList.add('d-none');
                body.innerHTML = '';
                updateCategoryContactBadge(categoryId, 0);
                return;
            }
            emptyEl.classList.add('d-none');
            wrapEl.classList.remove('d-none');
            body.innerHTML = contacts.map((c) => {
                const name = escapeHtml(c.name || '');
                const tel = escapeHtml(c.telefon || '–');
                const fax = escapeHtml(c.fax || '–');
                const hint = escapeHtml(c.bsnr || '–');
                const id = Number(c.id);
                return `<tr data-contact-id="${id}">
                    <td>${name}</td>
                    <td>${tel}</td>
                    <td>${fax}</td>
                    <td class="small text-muted">${hint}</td>
                    <td>
                        <div class="btn-group btn-group-sm">
                            <a class="btn btn-outline-primary" href="/manage?edit=${id}" title="Bearbeiten">
                                <i class="fas fa-edit"></i>
                            </a>
                            <button type="button" class="btn btn-outline-danger category-contact-delete"
                                data-id="${id}" data-name="${name}" title="Löschen">
                                <i class="fas fa-trash"></i>
                            </button>
                        </div>
                    </td>
                </tr>`;
            }).join('');
            updateCategoryContactBadge(categoryId, contacts.length);
        })
        .catch((err) => {
            console.error(err);
            document.getElementById('categoryContactsLoading').classList.add('d-none');
            showMessage('Netzwerkfehler beim Laden der Kontakte', 'danger');
        });
}

function deleteCategoryContact(contactId, categoryId) {
    fetch(`/delete_doctor/${contactId}`, {method: 'DELETE'})
        .then((res) => res.json())
        .then((data) => {
            if (!data.success) {
                showMessage(data.message || 'Löschen fehlgeschlagen', 'danger');
                return;
            }
            showMessage('Kontakt gelöscht.', 'success');
            if (categoryId) loadCategoryContacts(categoryId);
            else location.reload();
        })
        .catch((err) => {
            console.error(err);
            showMessage('Netzwerkfehler beim Löschen', 'danger');
        });
}

function updateCategoryContactBadge(categoryId, count) {
    const btn = document.querySelector(`.category-contacts-btn[data-category-id="${categoryId}"]`);
    const row = document.querySelector(`#fachrichtungenTable tr[data-id="${categoryId}"]`);
    if (!row) return;
    const cell = row.children[2];
    if (!cell) return;
    if (count <= 0) {
        cell.innerHTML = '<span class="badge bg-secondary">Unverwendet</span>';
        const delBtn = row.querySelector('.delete-fachrichtung');
        if (delBtn) {
            delBtn.dataset.contactCount = '0';
            delBtn.classList.remove('btn-outline-warning');
            delBtn.classList.add('btn-outline-danger');
            delBtn.title = 'Löschen';
            delBtn.innerHTML = '<i class="fas fa-trash"></i>';
        }
        return;
    }
    const label = count === 1 ? '1 Kontakt' : `${count} Kontakte`;
    const name = (btn && btn.dataset.categoryName) || (row.querySelector('.fachrichtung-name')?.textContent || '');
    const printHref = `/print_list/${encodeURIComponent(name)}`;
    cell.innerHTML = `
        <button type="button" class="btn btn-sm btn-primary category-contacts-btn"
            title="Kontakte in dieser Kategorie anzeigen"
            data-category-id="${categoryId}"
            data-category-name="${escapeHtml(name)}"
            data-contact-count="${count}">
            <i class="fas fa-users"></i> ${label}
        </button>
        <a href="${printHref}" class="btn btn-sm btn-outline-info ms-1" title="Liste drucken" target="_blank">
            <i class="fas fa-print"></i>
        </a>`;
    const delBtn = row.querySelector('.delete-fachrichtung');
    if (delBtn) {
        delBtn.dataset.contactCount = String(count);
        delBtn.classList.add('btn-outline-warning');
        delBtn.classList.remove('btn-outline-danger');
        delBtn.title = `Löschen (${count} Kontakte)`;
        delBtn.innerHTML = '<i class="fas fa-exclamation-triangle"></i>';
    }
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
