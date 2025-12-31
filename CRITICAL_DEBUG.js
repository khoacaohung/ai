// CRITICAL DEBUG - Run in Console F12

// 1. Check body classes
console.log('=== BODY INFO ===');
console.log('Body classes:', document.body.className);
console.log('Body classList:', Array.from(document.body.classList));
console.log('data-theme:', document.body.getAttribute('data-theme'));

// 2. Check HTML element (Chainlit might set theme here)
console.log('\n=== HTML INFO ===');
console.log('HTML classes:', document.documentElement.className);
console.log('HTML data-theme:', document.documentElement.getAttribute('data-theme'));

// 3. Find the modal element
console.log('\n=== MODAL INFO ===');
const modals = document.querySelectorAll('[class*="modal"], [class*="Modal"]');
console.log('Found modals:', modals.length);
modals.forEach((m, i) => {
    console.log(`Modal ${i}:`, m.className);
    console.log('  Background:', window.getComputedStyle(m).backgroundColor);
});

// 4. Check if ChainlitCustomElement exists
console.log('\n=== CUSTOM ELEMENT ===');
const customEl = document.querySelector('[class*="CustomElement"], [class*="custom"]');
if (customEl) {
    console.log('CustomElement found:', customEl);
    console.log('  Classes:', customEl.className);
}

// 5. Check Chainlit theme config
console.log('\n=== CHAINLIT CONFIG ===');
console.log('window.theme:', window.theme);
console.log('localStorage theme:', localStorage.getItem('theme'));
console.log('localStorage chainlit-theme:', localStorage.getItem('chainlit-theme'));

// EXPECTED: One of these should show "dark" when dark mode is enabled!
