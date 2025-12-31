// Quick Dark Mode Toggle Script
// Copy và paste vào Browser Console (F12 > Console tab)

// Step 1: Set dark mode
document.body.setAttribute('data-theme', 'dark');

// Step 2: Verify
console.log('Current theme:', document.body.getAttribute('data-theme'));

// Step 3: Check if CSS is applied
const table = document.querySelector('.tg-table');
if (table) {
    const bgColor = window.getComputedStyle(table).backgroundColor;
    console.log('Table background color:', bgColor);
    console.log('Should be dark (rgb(45, 45, 45)) if working');
}

// Step 4: Force refresh styles
const links = document.querySelectorAll('link[rel="stylesheet"]');
links.forEach(link => {
    const href = link.href;
    link.href = '';
    setTimeout(() => link.href = href, 10);
});

console.log('✅ Dark mode applied! If still white, hard refresh (Ctrl+Shift+R)');
