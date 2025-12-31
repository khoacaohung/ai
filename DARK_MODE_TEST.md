# HƯỚNG DẪN TEST DARK MODE

Bạn đang ở trang https://ai.oshima.vn/

## Bước 1: Mở Console (F12)

## Bước 2: Copy & Paste code này vào Console và Enter:

```javascript
// Set dark mode
document.body.setAttribute('data-theme', 'dark');
console.log('✅ Dark mode enabled manually!');
console.log('Theme attribute:', document.body.getAttribute('data-theme'));
```

## Bước 3: Kiểm tra

Sau khi chạy code trên, bạn sẽ thấy:
- Background modal chuyển sang MÀU TỐI ngay lập tức
- Text chuyển sang màu sáng
- Table có nền tối

## Nếu VẪN KHÔNG THAY ĐỔI:

Chạy tiếp code này để kiểm tra CSS có load không:

```javascript
// Check if dark mode CSS is loaded
const styles = Array.from(document.styleSheets);
const hasDarkMode = styles.some(sheet => {
  try {
    const rules = Array.from(sheet.cssRules || []);
    return rules.some(rule => rule.selectorText && rule.selectorText.includes('data-theme="dark"'));
  } catch(e) { return false; }
});

console.log('Dark mode CSS loaded:', hasDarkMode ? 'YES ✅' : 'NO ❌');
```

Cho tôi biết kết quả!
