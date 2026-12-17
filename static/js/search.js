// Telefonbuch (ehem. BSNR-Checker) Search Functionality
let searchTimeout;
let currentFocus = -1;

document.addEventListener('DOMContentLoaded', function() {
    const searchInput = document.getElementById('searchInput');
    const searchResults = document.getElementById('searchResults');
    const clearBtn = document.getElementById('clearSearch'); // Korrigiert: clearSearch wie im HTML
    const successMessage = document.getElementById('successMessage');
    const loadingSpinner = document.getElementById('loadingSpinner');

    // Search Input Event
    searchInput.addEventListener('input', function() {
        const query = this.value.trim();
        
        if (query.length < 2) {
            searchResults.innerHTML = '';
            searchResults.style.display = 'none';
            // Management-Buttons wieder normal machen
            const managementButtons = document.querySelector('.management-buttons');
            if (managementButtons) {
                managementButtons.classList.remove('search-active');
            }
            return;
        }

        // Debounce search
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(() => {
            performSearch(query);
        }, 300);
    });

    // Clear Search
    if (clearBtn) {
        clearBtn.addEventListener('click', function() {
            searchInput.value = '';
            searchResults.innerHTML = '';
            searchResults.style.display = 'none';
            searchInput.focus();
            
            // Management-Buttons wieder normal machen
            const managementButtons = document.querySelector('.management-buttons');
            if (managementButtons) {
                managementButtons.classList.remove('search-active');
            }
        });
    }

    // Keyboard Navigation
    searchInput.addEventListener('keydown', function(e) {
        const items = searchResults.querySelectorAll('.search-result-item');
        
        if (e.key === 'ArrowDown') {
            e.preventDefault();
            currentFocus++;
            if (currentFocus >= items.length) currentFocus = 0;
            setActive(items);
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            currentFocus--;
            if (currentFocus < 0) currentFocus = items.length - 1;
            setActive(items);
        } else if (e.key === 'Enter') {
            e.preventDefault();
            if (currentFocus >= 0 && items[currentFocus]) {
                const item = items[currentFocus];
                copyToClipboard(item.dataset.copy || '', item.dataset.copyLabel || '');
            }
        } else if (e.key === 'Escape') {
            searchResults.style.display = 'none';
            currentFocus = -1;
            // Management-Buttons wieder normal machen
            const managementButtons = document.querySelector('.management-buttons');
            if (managementButtons) {
                managementButtons.classList.remove('search-active');
            }
        }
    });

    // Click outside to close
    document.addEventListener('click', function(e) {
        if (!searchInput.contains(e.target) && !searchResults.contains(e.target)) {
            searchResults.style.display = 'none';
            currentFocus = -1;
            // Management-Buttons wieder normal machen
            const managementButtons = document.querySelector('.management-buttons');
            if (managementButtons) {
                managementButtons.classList.remove('search-active');
            }
        }
    });

    function performSearch(query) {
        showLoading(true);
        
        fetch(`/search?q=${encodeURIComponent(query)}`)
            .then(response => response.json())
            .then(data => {
                displayResults(data);
                showLoading(false);
            })
            .catch(error => {
                console.error('Search error:', error);
                showLoading(false);
                searchResults.innerHTML = '<div class="search-result-item text-center text-danger">Fehler bei der Suche</div>';
                searchResults.style.display = 'block';
            });
    }

    function displayResults(doctors) {
        let managementButtons = document.querySelector('.management-buttons');
        
        if (doctors.length === 0) {
            searchResults.innerHTML = `
                <div class="search-result-item text-center text-muted">
                    <i class="fas fa-search"></i>
                    <div>Keine Ergebnisse gefunden</div>
                    <small>Versuchen Sie einen anderen Suchbegriff</small>
                </div>
            `;
            searchResults.style.display = 'block';
            // Management-Buttons minimieren bei aktiver Suche
            if (managementButtons) {
                managementButtons.classList.add('search-active');
            }
            return;
        }

        // Prüfen ob es sich um eine Fachrichtung-Suche handelt
        const query = searchInput.value.trim();
        const isFachrichtungSearch = doctors.length > 1 && doctors.every(doc => 
            doc.fachrichtung.toLowerCase().includes(query.toLowerCase())
        );
        const isSinglePersonSearch = doctors.length === 1;

        let printButtonHTML = '';
        if (isFachrichtungSearch) {
            // Wir nehmen den tatsächlichen Fachrichtungsnamen (erster Datensatz) statt des Suchbegriffs,
            // damit 'urol' -> 'Urologie' und nicht Neurologie mit ausgedruckt wird.
            const fachForPrint = doctors[0].fachrichtung;
            printButtonHTML = `
                <div class="print-action-container">
                    <button class="btn btn-outline-primary btn-sm" onclick="printList('${fachForPrint.replace(/'/g, "\\'")}')">
                        <i class="fas fa-print"></i> Liste drucken
                    </button>
                </div>
            `;
        } else if (isSinglePersonSearch) {
            printButtonHTML = `
                <div class="print-action-container">
                    <button class="btn btn-outline-primary btn-sm" onclick="printContact(${doctors[0].id})">
                        <i class="fas fa-print"></i> Kontaktdaten drucken
                    </button>
                </div>
            `;
        }

        const aerzte = doctors.filter(doc => doc.is_arzt);
        const andere = doctors.filter(doc => !doc.is_arzt);
        const renderGroup = (title, rows) => {
            if (!rows.length) return '';
            const heading = (aerzte.length && andere.length)
                ? `<div class="search-group-title px-3 pt-2 pb-1 text-muted small">${title}</div>`
                : '';
            return heading + rows.map(doctor => {
                const copyValue = doctor.copy_value || (doctor.is_arzt ? doctor.bsnr : doctor.telefon) || '';
                const copyLabel = doctor.copy_label || (doctor.is_arzt ? 'BSNR' : 'Telefonnummer');
                const copyAttr = escapeHtml(copyValue);
                return `
            <div class="search-result-item" data-copy="${copyAttr}" data-copy-label="${copyLabel}">
                <div class="d-flex justify-content-between align-items-start">
                    <div class="flex-grow-1">
                        <div class="doctor-name">${escapeHtml(doctor.name)}
                            ${doctor.is_arzt ? '<span class="badge bg-primary ms-2">Arzt</span>' : ''}
                        </div>
                        <div class="doctor-info">
                            <i class="fas ${doctor.is_arzt ? 'fa-user-md' : 'fa-tag'}"></i> ${escapeHtml(doctor.fachrichtung)}
                        </div>
                        ${doctor.adresse ? `
                            <div class="doctor-info">
                                <i class="fas fa-map-marker-alt"></i> ${escapeHtml(doctor.adresse)}
                            </div>
                        ` : ''}
                        ${doctor.telefon ? `
                            <div class="doctor-info">
                                <i class="fas fa-phone"></i> ${escapeHtml(doctor.telefon)}
                            </div>
                        ` : ''}
                        ${doctor.fax ? `
                            <div class="doctor-info">
                                <i class="fas fa-fax"></i> ${escapeHtml(doctor.fax)}
                            </div>
                        ` : ''}
                        ${doctor.email ? `
                            <div class="doctor-info">
                                <i class="fas fa-envelope"></i> ${escapeHtml(doctor.email)}
                            </div>
                        ` : ''}
                        <div class="bsnr-number mt-2">
                            ${doctor.is_arzt
                                ? `<i class="fas fa-id-card"></i> BSNR: ${escapeHtml(doctor.bsnr || '—')}`
                                : `<i class="fas fa-phone"></i> Telefonnummer: ${escapeHtml(doctor.telefon || '—')}`}
                        </div>
                        ${(!doctor.is_arzt && doctor.bsnr) ? `<div class="bsnr-number mt-1"><i class="fas fa-info-circle"></i> Hinweis: ${escapeHtml(doctor.bsnr)}</div>` : ''}
                    </div>
                    <button class="btn btn-sm btn-outline-success copy-btn" type="button">
                        <i class="fas fa-copy"></i>
                    </button>
                </div>
            </div>`;
            }).join('');
        };

        const resultsHTML = renderGroup('Ärzte', aerzte) + renderGroup('Andere Kontakte', andere);

        searchResults.innerHTML = printButtonHTML + resultsHTML;
        searchResults.style.display = 'block';
        currentFocus = -1;
        searchResults.querySelectorAll('.search-result-item').forEach(item => {
            item.addEventListener('click', function() {
                copyToClipboard(this.dataset.copy || '', this.dataset.copyLabel || '');
            });
            const copyBtn = item.querySelector('.copy-btn');
            if (copyBtn) {
                copyBtn.addEventListener('click', function(e) {
                    e.stopPropagation();
                    copyToClipboard(item.dataset.copy || '', item.dataset.copyLabel || '');
                });
            }
        });
        
        // Management-Buttons minimieren bei aktiven Suchresultaten
        if (managementButtons) {
            managementButtons.classList.add('search-active');
        }
    }

    function setActive(items) {
        // Remove active class from all items
        items.forEach(item => item.classList.remove('active'));
        
        // Add active class to current item
        if (currentFocus >= 0 && currentFocus < items.length) {
            items[currentFocus].classList.add('active');
            items[currentFocus].scrollIntoView({ block: 'nearest' });
        }
    }

    function showLoading(show) {
        if (show) {
            loadingSpinner.style.display = 'flex';
        } else {
            loadingSpinner.style.display = 'none';
        }
    }

    function escapeHtml(unsafe) {
        return unsafe
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // Focus search input on page load
    searchInput.focus();
});

// Global function for copying to clipboard
async function copyToClipboard(text, label) {
    const kind = label || 'Telefonnummer';
    const empty = kind === 'BSNR' ? 'Keine BSNR vorhanden' : 'Kein Telefon vorhanden';
    try {
        await navigator.clipboard.writeText(text);
        showSuccessMessage(text ? `${kind} kopiert` : empty);
    } catch (err) {
        const textArea = document.createElement('textarea');
        textArea.value = text;
        document.body.appendChild(textArea);
        textArea.select();
        document.execCommand('copy');
        document.body.removeChild(textArea);
        showSuccessMessage(text ? `${kind} kopiert` : empty);
    }
}

function showSuccessMessage(message) {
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

// Print Funktionen
function printList(fachrichtung) {
    window.open(`/print_list/${encodeURIComponent(fachrichtung)}`, '_blank');
}

function printContact(doctorId) {
    window.open(`/print_contact/${doctorId}`, '_blank');
}
