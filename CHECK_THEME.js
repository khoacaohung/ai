// QUICK FIX: Check Chainlit theme mechanism
// Run in Console (F12):

// 1. Check body classes
console.log('Body classes:', document.body.className);

// 2. Check for dark mode class
console.log('Has dark class:', document.body.classList.contains('dark'));

// 3. Check all data attributes
console.log('All data attrs:', Array.from(document.body.attributes).filter(a => a.name.startsWith('data-')));

// 4. Force set data-theme for testing
document.body.setAttribute('data-theme', 'dark');
console.log('Forced theme, modal should be dark now!');
