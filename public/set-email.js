// set-email.js - Script riêng để lấy và set user email
// Chainlit sẽ load script này từ on_chat_start

(function() {
  // Email sẽ được inject bởi Chainlit khi gọi set_email.js?email=xxx
  const urlParams = new URLSearchParams(window.location.search);
  const email = urlParams.get('email');
  
  if (email) {
    window.__chainlit_user_email = email;
    localStorage.setItem('user_email', email);
    console.log('[set-email.js] Set user email:', email);
  }
})();
