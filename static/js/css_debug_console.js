// CSS DEBUG TOOL für Offline-Version - Konsolen-Output
document.addEventListener('DOMContentLoaded', function() {
    console.log('🔧 CSS Debug Tool gestartet...');
    console.log('📋 Verwende checkCSS() um CSS-Status zu prüfen');
    
    // Globale Debug-Funktion
    window.checkCSS = function() {
        console.log('=== 🔍 CSS DATEIEN STATUS ===');
        
        const cssLinks = document.querySelectorAll('link[rel="stylesheet"]');
        cssLinks.forEach((link, index) => {
            const href = link.href;
            const filename = href.split('/').pop();
            console.log(`${index + 1}. ${filename}`);
            console.log(`   📄 URL: ${href}`);
            console.log(`   ✅ Geladen: ${link.sheet ? 'JA' : 'NEIN'}`);
            
            if (link.sheet) {
                try {
                    console.log(`   📐 CSS-Regeln: ${link.sheet.cssRules.length}`);
                    
                    // Zeige erste paar Regeln
                    for (let i = 0; i < Math.min(3, link.sheet.cssRules.length); i++) {
                        const rule = link.sheet.cssRules[i];
                        if (rule.selectorText) {
                            console.log(`      - ${rule.selectorText}`);
                        }
                    }
                } catch (e) {
                    console.log(`   ❌ CSS-Regeln: CORS-Fehler`);
                }
            }
            console.log('');
        });
        
        // Search Input prüfen
        console.log('=== 🔍 SEARCH INPUT ELEMENT ===');
        const searchInput = document.getElementById('searchInput');
        if (searchInput) {
            console.log('✅ Element gefunden');
            console.log('📝 Klassen:', searchInput.className);
            
            const computedStyle = window.getComputedStyle(searchInput);
            console.log('🎨 Computed Styles:');
            console.log('   padding-left:', computedStyle.paddingLeft);
            console.log('   padding-right:', computedStyle.paddingRight);
            console.log('   border-radius:', computedStyle.borderRadius);
            console.log('   position:', computedStyle.position);
            
            // Parent Container prüfen
            const wrapper = searchInput.closest('.search-input-wrapper');
            if (wrapper) {
                console.log('✅ Wrapper gefunden:', wrapper.className);
                const wrapperStyle = window.getComputedStyle(wrapper);
                console.log('   Wrapper position:', wrapperStyle.position);
            }
            
            // Clear Button prüfen
            const clearBtn = document.getElementById('clearSearch');
            if (clearBtn) {
                console.log('✅ Clear Button gefunden');
                console.log('📝 Clear Klassen:', clearBtn.className);
                const clearStyle = window.getComputedStyle(clearBtn);
                console.log('🎨 Clear Button Styles:');
                console.log('   right:', clearStyle.right);
                console.log('   position:', clearStyle.position);
                console.log('   z-index:', clearStyle.zIndex);
                console.log('   display:', clearStyle.display);
            } else {
                console.log('❌ Clear Button NICHT GEFUNDEN');
            }
            
            // Search Icon prüfen
            const searchIcon = document.querySelector('.search-icon-left');
            if (searchIcon) {
                console.log('✅ Search Icon gefunden');
                const iconStyle = window.getComputedStyle(searchIcon);
                console.log('🎨 Search Icon Styles:');
                console.log('   left:', iconStyle.left);
                console.log('   position:', iconStyle.position);
                console.log('   z-index:', iconStyle.zIndex);
            } else {
                console.log('❌ Search Icon NICHT GEFUNDEN');
            }
        } else {
            console.log('❌ Search Input Element NICHT GEFUNDEN');
        }
        
        console.log('=== 🎯 HILFREICHE BEFEHLE ===');
        console.log('checkCSS() - Diese Diagnose wiederholen');
        console.log('document.getElementById("searchInput") - Search Input Element');
        console.log('document.getElementById("clearSearch") - Clear Button Element');
        console.log('getComputedStyle(element) - CSS-Styles eines Elements');
    };
    
    // Automatischer Check beim Start
    setTimeout(() => {
        console.log('🚀 Automatische CSS-Diagnose:');
        window.checkCSS();
    }, 1000);
    
    console.log('✅ CSS Debug Tool bereit! Tippe checkCSS() in die Konsole.');
});
