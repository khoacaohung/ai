// init-react.js - Load React, ReactDOM, and Babel for JSX Custom Elements

(function() {
  console.log('🔧 Loading React dependencies for JSX components...');
  
  // Load React
  const reactScript = document.createElement('script');
  reactScript.src = 'https://unpkg.com/react@18/umd/react.production.min.js';
  reactScript.crossOrigin = 'anonymous';
  
  // Load ReactDOM
  const reactDOMScript = document.createElement('script');
  reactDOMScript.src = 'https://unpkg.com/react-dom@18/umd/react-dom.production.min.js';
  reactDOMScript.crossOrigin = 'anonymous';
  
  // Load Babel Standalone
  const babelScript = document.createElement('script');
  babelScript.src = 'https://unpkg.com/@babel/standalone/babel.min.js';
  
  // Chain loading: React -> ReactDOM -> Babel
  reactScript.onload = function() {
    console.log('✅ React loaded');
    document.head.appendChild(reactDOMScript);
  };
  
  reactDOMScript.onload = function() {
    console.log('✅ ReactDOM loaded');
    document.head.appendChild(babelScript);
  };
  
  babelScript.onload = function() {
    console.log('✅ Babel loaded - JSX components ready');
    
    // Load notify.js after Babel
    const notifyScript = document.createElement('script');
    notifyScript.src = '/public/notify.js';
    document.head.appendChild(notifyScript);
  };
  
  // Start loading
  document.head.appendChild(reactScript);
})();
