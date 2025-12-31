# HƯỚNG DẪN DEBUG DARK MODE

## Bài toán

Dark mode CSS đã hoàn chỉnh NHƯNG chưa apply vì không biết Chainlit set theme ở đâu.

## Bạn cần làm

### Bước 1: Mở Console (F12) trên https://ai.oshima.vn/

### Bước 2: Chạy script này (TRƯỚC khi bật dark mode):

```javascript
console.log('=== BEFORE DARK MODE ===');
console.log('Body classes:', document.body.className);
console.log('Body data-theme:', document.body.getAttribute('data-theme'));
console.log('HTML classes:', document.documentElement.className);
console.log('HTML data-theme:', document.documentElement.getAttribute('data-theme'));
console.log('localStorage theme:', localStorage.getItem('theme'));
console.log('localStorage chainlit-theme:', localStorage.getItem('chainlit-theme'));
```

### Bước 3: Click icon 🌙 để BẬT DARK MODE

### Bước 4: Chạy lại script (SAU khi bật dark mode):

```javascript
console.log('\n=== AFTER DARK MODE ===');
console.log('Body classes:', document.body.className);
console.log('Body data-theme:', document.body.getAttribute('data-theme'));
console.log('HTML classes:', document.documentElement.className);
console.log('HTML data-theme:', document.documentElement.getAttribute('data-theme'));
console.log('localStorage theme:', localStorage.getItem('theme'));
console.log('localStorage chainlit-theme:', localStorage.getItem('chainlit-theme'));
```

### Bước 5: Cho tôi biết OUTPUT cả 2 lần

Đặc biệt chú ý:
- Có class `.dark` xuất hiện không?
- Có attribute `data-theme="dark"` không?
- localStorage có thay đổi không?

## Mục đích

Tìm CHÍNH XÁC selector mà Chainlit dùng để tô sẽ update CSS cho đúng!
