// CSS DEBUG TOOL für Offline-Version
document.addEventListener('DOMContentLoaded', function() {
    console.log('🔧 CSS Debug Tool gestartet...');
    
    // Debug Panel erstellen
    const debugPanel = document.createElement('div');
    debugPanel.id = 'cssDebugPanel';
    debugPanel.style.cssText = `
        position: fixed;
        top: 10px;
        right: 10px;
        background: rgba(0,0,0,0.9);
        color: white;
        padding: 15px;
        border-radius: 8px;
        font-family: monospace;
        font-size: 12px;
        z-index: 9999;
        max-width: 400px;
        max-height: 300px;
        overflow-y: auto;
        display: none;
    `;
    
    // Toggle Button
    const toggleBtn = document.createElement('button');
    toggleBtn.innerHTML = '🔧 CSS Debug';
    toggleBtn.style.cssText = `
        position: fixed;
        top: 10px;
        right: 10px;
        background: #dc3545;
        color: white;
        border: none;
        padding: 8px 12px;
        border-radius: 4px;
        cursor: pointer;
        z-index: 10000;
        font-size: 12px;
    `;
    
    // CSS-Dateien prüfen
    function checkCSS() {
        const results = [];
        results.push('=== CSS DATEIEN STATUS ===');
        
        const cssLinks = document.querySelectorAll('link[rel="stylesheet"]');
        cssLinks.forEach((link, index) => {
            const href = link.href;
            const filename = href.split('/').pop();
            results.push(`${index + 1}. ${filename}`);
            results.push(`   URL: ${href}`);
            results.push(`   Geladen: ${link.sheet ? '✅ JA' : '❌ NEIN'}`);
            
            if (link.sheet) {
                try {
                    results.push(`   Regeln: ${link.sheet.cssRules.length}`);
                } catch (e) {
                    results.push(`   Regeln: ❌ CORS-Fehler`);
                }
            }
            results.push('');
        });
        
        // Search Input prüfen
        results.push('=== SEARCH INPUT ELEMENT ===');
        const searchInput = document.getElementById('searchInput');
        if (searchInput) {
            results.push(`Element gefunden: ✅`);
            results.push(`Klassen: ${searchInput.className}`);
            
            const computedStyle = window.getComputedStyle(searchInput);
            results.push(`Padding-left: ${computedStyle.paddingLeft}`);
            results.push(`Padding-right: ${computedStyle.paddingRight}`);
            results.push(`Border-radius: ${computedStyle.borderRadius}`);
            
            // Clear Button prüfen
            const clearBtn = document.getElementById('clearSearch');
            if (clearBtn) {
                results.push(`Clear Button: ✅`);
                results.push(`Clear Klassen: ${clearBtn.className}`);
                const clearStyle = window.getComputedStyle(clearBtn);
                results.push(`Clear Right: ${clearStyle.right}`);
                results.push(`Clear Position: ${clearStyle.position}`);
            } else {
                results.push(`Clear Button: ❌ FEHLT`);
            }
        } else {
            results.push(`Element: ❌ NICHT GEFUNDEN`);
        }
        
        return results.join('\\n');
    }
    
    // Event Listener
    toggleBtn.addEventListener('click', function() {
        if (debugPanel.style.display === 'none') {
            debugPanel.innerHTML = '<pre>' + checkCSS() + '</pre>';
            debugPanel.style.display = 'block';
            toggleBtn.innerHTML = '❌ Schließen';
        } else {
            debugPanel.style.display = 'none';
            toggleBtn.innerHTML = '🔧 CSS Debug';
        }
    });
    
    // In DOM einfügen
    document.body.appendChild(debugPanel);
    document.body.appendChild(toggleBtn);
    
    console.log('🔧 CSS Debug Tool bereit!');
});
