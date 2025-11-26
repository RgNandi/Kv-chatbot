// script.js: handles student chat UI, mic & speech, and displays welcome

// if on admin page, admin has its own inline scripts
(function(){
  // check if this page is the student chat (elements exist)
  const chatEl = document.getElementById('chat');
  const input = document.getElementById('input');
  const sendBtn = document.getElementById('send');
  const micBtn = document.getElementById('mic');
  const welcome = document.getElementById('welcome');

  if(!chatEl) return; // not student page

  // populate welcome from server-side session via an endpoint (simple)
  async function loadWelcome(){
    // we don't have an endpoint - but server set name into session and front-end can't access session directly
    // as a lightweight approach, call my_chats to see if 1st chat exists and fill name? Instead we'll request a small trick:
    // We'll use /api/my_chats which requires student; if unauthorized, page won't be accessible, so assume name present
    const res = await fetch('/api/my_chats');
    if(res.ok){
      // attempt to read first chat: not helpful for name. Just set a generic welcome.
      welcome.innerText = `Welcome, Student`;
    } else {
      welcome.innerText = '';
    }
  }
  loadWelcome();

  function appendMessage(text, cls='bot'){
    const d = document.createElement('div');
    d.className = 'msg ' + cls;
    d.innerText = text;
    chatEl.appendChild(d);
    chatEl.scrollTop = chatEl.scrollHeight;
  }

  async function sendMessage(msg){
    appendMessage(msg, 'user');
    try{
      const res = await fetch('/api/chat', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({message: msg})
      });
      const data = await res.json();
      appendMessage(data.reply, 'bot');
      // use speechSynthesis to speak reply
      speakText(data.reply);
    } catch(err){
      appendMessage('Server error. Try again later.', 'bot');
      console.error(err);
    }
  }

  sendBtn.addEventListener('click', ()=>{
    const v = input.value.trim();
    if(!v) return;
    sendMessage(v);
    input.value='';
  });

  input.addEventListener('keydown', (e)=>{
    if(e.key === 'Enter'){
      const v = input.value.trim();
      if(!v) return;
      sendMessage(v);
      input.value = '';
    }
  });

  // ----- Microphone using Web Speech API -----
  let recognition;
  if('webkitSpeechRecognition' in window || 'SpeechRecognition' in window){
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    recognition = new SpeechRecognition();
    recognition.lang = 'en-IN';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onresult = (ev) => {
      const text = ev.results[0][0].transcript;
      input.value = text;
      sendMessage(text);
    };
    recognition.onerror = (e) => {
      console.error('Speech error', e);
      alert('Speech recognition error');
    };
  } else {
    micBtn.disabled = true;
    micBtn.title = 'Microphone not supported in this browser';
  }

  micBtn.addEventListener('click', ()=>{
    if(!recognition) { alert('Speech recognition not available'); return; }
    try{
      recognition.start();
    } catch(e){ console.error(e); }
  });

  // ----- Text-to-Speech -----
  function speakText(text){
    if(!('speechSynthesis' in window)) return;
    const u = new SpeechSynthesisUtterance(text);
    u.lang = 'en-IN';
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(u);
  }

  // welcome message
  appendMessage("Hello!" );
})();
