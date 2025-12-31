# DEBUG DARK MODE - Chạy trong Browser Console

1. Kiểm tra theme attribute:
```javascript
console.log('Theme:', document.body.getAttribute('data-theme'));
```

2. Kiểm tra CSS có load không:
```javascript
const styles = Array.from(document.styleSheets);
const darkCSS = styles.filter(s => {
  try {
    return s.href && (s.href.includes('dark-mode.css') || s.href.includes('TaskGrid.jsx'));
  } catch(e) { return false; }
});
console.log('Dark CSS files:', darkCSS.map(s => s.href));
```

3. Kiểm tra notify.js có chạy không:
```javascript
// Phải thấy log "[notify.js] 🎨 Current theme: ..."
```

4. FORCE dark mode để test CSS:
```javascript
document.body.setAttribute('data-theme', 'dark');
// Modal có chuyển dark không?
```

5. Nếu vẫn trắng, kiểm tra modal element:
```javascript
const modal = document.querySelector('[class*="modal"]');
if (modal) {
  console.log('Modal styles:', window.getComputedStyle(modal).background);
}
```

## Kết quả mong đợi:

- Theme phải là "dark"
- Phải có dark-mode.css hoặc login.css trong styleSheets
- Modal phải có background: #2d2d2d

Cho tôi biết kết quả từng bước!
