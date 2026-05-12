// script.js — Enhanced frontend logic for GThinker ProMax Ultra
document.addEventListener('DOMContentLoaded', function() {
  // DOM Elements
  const chatMessages = document.getElementById('chat-messages');
  const userInput = document.getElementById('user-input');
  const sendBtn = document.getElementById('send-btn');
  const voiceBtn = document.getElementById('voice-btn');
  const clearBtn = document.getElementById('clear-btn');
  const fileUpload = document.getElementById('file-upload');
  const pdfUpload = document.getElementById('pdf-upload');
  const languageSelect = document.getElementById('language-select');
  const aiModelSelect = document.getElementById('ai-model');
  const navItems = document.querySelectorAll('.nav-item');
  const chatTitle = document.querySelector('.chat-title');

  // Tool buttons - safely check if they exist
  const analyzePdfBtn = document.getElementById('analyze-pdf-btn');
  const uploadBtn = document.getElementById('upload-btn');
  const generateImageBtn = document.getElementById('generate-image-btn');
  const imagePrompt = document.getElementById('image-prompt');
  const generatedImageDiv = document.getElementById('generated-image');
  const translateBtn = document.getElementById('translate-btn');
  const translateText = document.getElementById('translate-text');
  const targetLang = document.getElementById('target-lang');
  const analyzeSentimentBtn = document.getElementById('analyze-sentiment-btn');
  const sentimentText = document.getElementById('sentiment-text');
  const playTtsBtn = document.getElementById('play-tts');
  const ttsVoiceSelect = document.getElementById('tts-voice');
  const startVoiceListenBtn = document.getElementById('start-voice-listen');
  const clearSessionBtn = document.getElementById('clear-session-btn');
  const sessionIdInput = document.getElementById('session-id');

  // App state
  let currentFeature = 'chat';
  let isRecording = false;
  let recognition = null;
  let synth = window.speechSynthesis;
  let voices = [];
  let currentSessionId = generateSessionId();

  // Initialize session ID
  if (sessionIdInput) {
    sessionIdInput.value = currentSessionId;
  }

  // Generate a unique session ID
  function generateSessionId() {
    return 'session_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
  }

  // SETUP: populate TTS voices
  function populateVoices() {
    try {
      voices = synth.getVoices() || [];
      if (!ttsVoiceSelect) return;
      
      ttsVoiceSelect.innerHTML = '';
      voices.forEach((v, i) => {
        const opt = document.createElement('option');
        opt.value = i;
        opt.textContent = `${v.name} (${v.lang})`;
        ttsVoiceSelect.appendChild(opt);
      });
      
      // Set default voice if available
      if (voices.length > 0) {
        ttsVoiceSelect.value = 0;
      }
    } catch (error) {
      console.warn('Voice population error:', error);
    }
  }
  
  if (synth) {
    // Some browsers load voices asynchronously
    if (synth.getVoices().length > 0) {
      populateVoices();
    } else {
      synth.onvoiceschanged = populateVoices;
    }
  }

  // Utility: add chat message with enhanced formatting
  function addMessage(sender, text, className = 'bot-message', metadata = {}) {
    const messageDiv = document.createElement('div');
    const formatted = className === 'bot-message' ? formatMessage(text) : escapeHtml(text);
    
    messageDiv.className = `message ${className}`;
    if (metadata.personality) {
      messageDiv.classList.add(`personality-${metadata.personality}`);
    }
    
    const time = new Date().toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
    messageDiv.innerHTML = `
      <div class="message-content">${formatted}</div>
      <div class="message-meta">
        <span class="message-time">${time}</span>
        ${metadata.model ? `<span class="message-model">${metadata.model}</span>` : ''}
        ${metadata.personality ? `<span class="personality-badge">${metadata.personality}</span>` : ''}
      </div>
    `;
    
    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    
    // Add smooth scroll animation
    messageDiv.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    
    return messageDiv;
  }

  // Enhanced message formatting
  function formatMessage(text) {
    return text
      .replace(/\n/g, '<br>')
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.*?)\*/g, '<em>$1</em>')
      .replace(/`(.*?)`/g, '<code>$1</code>')
      .replace(/\[(.*?)\]\((.*?)\)/g, '<a href="$2" target="_blank">$1</a>');
  }

  function escapeHtml(s) { 
    return s.replace(/[&<>"']/g, (m) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[m]); 
  }

  // Enhanced loading indicator
  function showLoading(message = 'Thinking...') {
    const id = 'loading-' + Date.now();
    const div = document.createElement('div');
    div.className = 'message loading-message';
    div.id = id;
    div.innerHTML = `
      <div class="message-content">
        <div class="loading-spinner">
          <div class="spinner"></div>
          <span>${message}</span>
        </div>
      </div>
    `;
    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return div;
  }
  
  function removeLoading(div) { 
    if (div && chatMessages.contains(div)) {
      div.classList.add('fade-out');
      setTimeout(() => {
        if (chatMessages.contains(div)) {
          chatMessages.removeChild(div);
        }
      }, 300);
    }
  }

  // API base - with fallback
  const API_BASE = window.location.origin || 'http://localhost:5000';

  // Enhanced error handling
  function handleApiError(error, context = 'operation') {
    console.error(`${context} error:`, error);
    
    if (error.name === 'TypeError' && error.message.includes('fetch')) {
      return `Network error: Unable to connect to server. Please check if the backend is running on ${API_BASE}`;
    }
    
    return `Error during ${context}: ${error.message}`;
  }

  // Enhanced SEND MESSAGE with personality support
  async function sendMessage() {
    const message = userInput.value.trim();
    if (!message) return;
    
    addMessage('You', message, 'user-message');
    userInput.value = '';
    resetTextareaHeight();
    
    const loading = showLoading('Processing your message...');

    try {
      const personalitySelect = document.getElementById('personality-select');
      const selectedPersonality = personalitySelect ? personalitySelect.value : 'friendly';
      
      const requestBody = { 
        message, 
        model: aiModelSelect ? aiModelSelect.value : 'gpt-3.5-turbo',
        session_id: currentSessionId,
        persona: selectedPersonality
      };

      const res = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(requestBody)
      });
      
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}: ${res.statusText}`);
      }
      
      const data = await res.json();
      
      if (data.success) {
        addMessage('GThinker', data.response, 'bot-message', {
          model: data.model_used,
          personality: data.persona_used || selectedPersonality
        });
      } else {
        addMessage('System', `API Error: ${data.error}`, 'error-message');
      }
    } catch (err) {
      const errorMessage = handleApiError(err, 'sending message');
      addMessage('System', errorMessage, 'error-message');
    } finally {
      removeLoading(loading);
    }
  }

  // Enhanced file upload handling
  async function handleFileUpload(event) {
    const file = event.target.files[0];
    if (!file) return;

    // Validate file size (10MB limit)
    const maxSize = 10 * 1024 * 1024; // 10MB in bytes
    if (file.size > maxSize) {
      addMessage('System', `File too large: ${file.name} is ${(file.size / (1024 * 1024)).toFixed(2)}MB. Maximum size is 10MB.`, 'error-message');
      event.target.value = '';
      return;
    }

    addMessage('You', `Uploading file: ${file.name} (${(file.size / 1024).toFixed(1)}KB)`, 'user-message');
    const loading = showLoading(`Analyzing ${file.name}...`);

    try {
      const formData = new FormData();
      formData.append('file', file);
      
      const extension = file.name.split('.').pop().toLowerCase();
      const isPdf = extension === 'pdf';
      const url = isPdf ? `${API_BASE}/api/analyze-pdf` : `${API_BASE}/api/process-file`;
      
      const res = await fetch(url, { 
        method: 'POST', 
        body: formData 
      });
      
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}: ${res.statusText}`);
      }
      
      const data = await res.json();
      
      if (data.success) {
        let content = '';
        if (data.summary) {
          content = `**Summary:** ${data.summary}\n\n**Keywords:** ${data.keywords.join(', ')}`;
        } else if (data.analysis) {
          content = data.analysis;
        }
        
        addMessage('GThinker', `**File Analysis for ${file.name}:**\n\n${content}`, 'bot-message');
      } else {
        addMessage('System', `Analysis failed: ${data.error}`, 'error-message');
      }
    } catch (err) {
      const errorMessage = handleApiError(err, 'file upload');
      addMessage('System', errorMessage, 'error-message');
    } finally {
      removeLoading(loading);
      event.target.value = '';
    }
  }

  // Enhanced image generation with vision analysis
  async function handleImageGeneration() {
    const prompt = imagePrompt ? imagePrompt.value.trim() : '';
    if (!prompt) { 
      addMessage('System', 'Please enter an image description', 'error-message'); 
      return; 
    }
    
    addMessage('You', `Image prompt: ${prompt}`, 'user-message');
    const loading = showLoading('Generating image...');
    
    try {
      const imageSize = document.getElementById('image-size') ? document.getElementById('image-size').value : '1024x1024';
      const imageModel = document.getElementById('image-model') ? document.getElementById('image-model').value : 'dall-e-3';
      
      const res = await fetch(`${API_BASE}/api/generate-image`, {
        method: 'POST', 
        headers: {'Content-Type': 'application/json'}, 
        body: JSON.stringify({ 
          prompt, 
          size: imageSize,
          method: imageModel
        })
      });
      
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}: ${res.statusText}`);
      }
      
      const data = await res.json();
      
      if (data.success) {
        const imageUrl = data.image_url || data.url;
        if (generatedImageDiv) {
          generatedImageDiv.innerHTML = `
            <div class="generated-image-container">
              <img src="${imageUrl}" alt="Generated Image" class="generated-image">
              <div class="image-actions">
                <button class="btn outline" onclick="downloadImage('${imageUrl}', '${prompt.replace(/[^a-z0-9]/gi, '_')}')">
                  <i class="fas fa-download"></i> Download
                </button>
              </div>
            </div>
          `;
        }
        addMessage('GThinker', `**Image generated successfully!**\n\nModel: ${data.model_used || imageModel}`, 'bot-message');
      } else {
        addMessage('System', `Image generation failed: ${data.error}`, 'error-message');
      }
    } catch (err) {
      const errorMessage = handleApiError(err, 'image generation');
      addMessage('System', errorMessage, 'error-message');
    } finally { 
      removeLoading(loading); 
    }
  }

  // Enhanced voice recognition
  function toggleVoiceRecognition() {
    if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
      addMessage('System', 'Speech recognition is not supported in your browser. Please use Chrome or Edge.', 'error-message');
      return;
    }
    
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    
    if (!recognition) {
      recognition = new SpeechRecognition();
      recognition.continuous = false;
      recognition.interimResults = false;
      recognition.maxAlternatives = 1;
    }

    if (!isRecording) {
      recognition.lang = languageSelect ? languageSelect.value : 'en-US';

      recognition.onstart = () => { 
        addMessage('System', '🎤 Listening... Speak now', 'bot-message'); 
        if (voiceBtn) voiceBtn.classList.add('recording');
        if (startVoiceListenBtn) startVoiceListenBtn.classList.add('recording');
        isRecording = true;
      };
      
      recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        userInput.value = transcript;
        // Auto-send after speech
        setTimeout(sendMessage, 500);
      };
      
      recognition.onerror = (event) => { 
        let errorMessage = 'Speech recognition error: ';
        switch(event.error) {
          case 'no-speech':
            errorMessage += 'No speech detected';
            break;
          case 'audio-capture':
            errorMessage += 'No microphone found';
            break;
          case 'not-allowed':
            errorMessage += 'Microphone permission denied';
            break;
          default:
            errorMessage += event.error;
        }
        addMessage('System', errorMessage, 'error-message');
      };
      
      recognition.onend = () => { 
        isRecording = false; 
        if (voiceBtn) voiceBtn.classList.remove('recording');
        if (startVoiceListenBtn) startVoiceListenBtn.classList.remove('recording');
      };
      
      try {
        recognition.start();
      } catch (error) {
        addMessage('System', 'Failed to start voice recognition', 'error-message');
      }
    } else {
      recognition.stop();
    }
  }

  // Enhanced TTS with error handling
  function speakText(text) {
    if (!synth) {
      addMessage('System', 'Text-to-speech not supported in your browser', 'error-message');
      return;
    }
    
    if (!text || text.trim().length === 0) {
      addMessage('System', 'No text to speak', 'error-message');
      return;
    }
    
    // Stop any ongoing speech
    synth.cancel();
    
    const utterance = new SpeechSynthesisUtterance(text.substring(0, 300)); // Limit length
    
    // Set voice if available
    if (ttsVoiceSelect && voices.length > 0) {
      const voiceIndex = parseInt(ttsVoiceSelect.value);
      if (voices[voiceIndex]) {
        utterance.voice = voices[voiceIndex];
      }
    }
    
    utterance.rate = 0.9;
    utterance.pitch = 1.0;
    utterance.volume = 0.8;
    
    utterance.onstart = () => {
      if (playTtsBtn) playTtsBtn.classList.add('playing');
    };
    
    utterance.onend = () => {
      if (playTtsBtn) playTtsBtn.classList.remove('playing');
    };
    
    utterance.onerror = (event) => {
      console.error('TTS Error:', event);
      if (playTtsBtn) playTtsBtn.classList.remove('playing');
      addMessage('System', 'Text-to-speech failed', 'error-message');
    };
    
    synth.speak(utterance);
  }

  // Play last AI message as TTS
  function playLastAiMessage() {
    const aiMessages = chatMessages.querySelectorAll('.bot-message');
    if (aiMessages.length > 0) {
      const lastMessage = aiMessages[aiMessages.length - 1];
      const text = lastMessage.querySelector('.message-content').textContent;
      speakText(text);
    } else {
      addMessage('System', 'No AI messages to play', 'error-message');
    }
  }

  // Enhanced session management
  async function clearSession() {
    try {
      const res = await fetch(`${API_BASE}/api/reset-session`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ session_id: currentSessionId })
      });
      
      const data = await res.json();
      if (data.success) {
        currentSessionId = generateSessionId();
        if (sessionIdInput) {
          sessionIdInput.value = currentSessionId;
        }
        addMessage('System', '🔄 Session cleared successfully. New session started.', 'bot-message');
      } else {
        addMessage('System', `Error clearing session: ${data.error}`, 'error-message');
      }
    } catch (err) {
      const errorMessage = handleApiError(err, 'clearing session');
      addMessage('System', errorMessage, 'error-message');
    }
  }

  // Feature navigation with enhanced UI
  function updateActiveNav() {
    navItems.forEach(btn => {
      const feature = btn.dataset.feature;
      btn.classList.toggle('active', feature === currentFeature);
    });
    
    // Update title based on current feature
    const featureTitles = {
      chat: 'AI Chat Assistant',
      personality: 'Personality Settings',
      vision: 'Vision Analysis',
      translate: 'Translation Tool',
      sentiment: 'Sentiment Analysis',
      voice: 'Voice Assistant',
      files: 'File Analysis',
      image: 'Image Generator',
      tools: 'Advanced Tools'
    };
    
    if (chatTitle) {
      chatTitle.textContent = featureTitles[currentFeature] || 'GThinker ProMax';
    }
  }

  // Textarea auto-resize
  function resetTextareaHeight() {
    userInput.style.height = 'auto';
  }

  // Event Listeners setup
  function initializeEventListeners() {
    // Send message
    if (sendBtn) sendBtn.addEventListener('click', sendMessage);
    
    // Enter key to send
    if (userInput) {
      userInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          sendMessage();
        }
      });
      
      // Auto-resize
      userInput.addEventListener('input', () => {
        userInput.style.height = 'auto';
        userInput.style.height = Math.min(userInput.scrollHeight, 120) + 'px';
      });
    }

    // File uploads
    if (fileUpload) fileUpload.addEventListener('change', handleFileUpload);
    if (pdfUpload) pdfUpload.addEventListener('change', handleFileUpload);
    
    if (uploadBtn) {
      uploadBtn.addEventListener('click', () => fileUpload && fileUpload.click());
    }

    // Image generation
    if (generateImageBtn) {
      generateImageBtn.addEventListener('click', handleImageGeneration);
    }

    // Voice recognition
    if (voiceBtn) voiceBtn.addEventListener('click', toggleVoiceRecognition);
    if (startVoiceListenBtn) startVoiceListenBtn.addEventListener('click', toggleVoiceRecognition);

    // TTS
    if (playTtsBtn) playTtsBtn.addEventListener('click', playLastAiMessage);

    // Clear buttons
    if (clearBtn) {
      clearBtn.addEventListener('click', () => {
        chatMessages.innerHTML = '';
        addMessage('GThinker', '💬 Chat cleared. How can I help you today?', 'bot-message');
      });
    }
    
    if (clearSessionBtn) clearSessionBtn.addEventListener('click', clearSession);

    // Navigation
    navItems.forEach(btn => {
      btn.addEventListener('click', () => {
        const feature = btn.dataset.feature;
        if (feature === currentFeature) return;
        
        currentFeature = feature;
        updateActiveNav();
        addMessage('GThinker', `🔄 Switched to **${feature}** mode. How can I assist you?`, 'bot-message');
      });
    });

    // Personality system
    const personalitySelect = document.getElementById('personality-select');
    if (personalitySelect) {
      personalitySelect.addEventListener('change', function() {
        const personality = this.value;
        const personalityName = this.options[this.selectedIndex].text;
        
        fetch(`${API_BASE}/api/personality/set`, {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({
            persona: personality,
            session_id: currentSessionId
          })
        }).then(response => response.json())
          .then(data => {
            if (data.success) {
              addMessage('System', `🎭 Personality changed to: **${personalityName}**`, 'bot-message');
            }
          })
          .catch(error => {
            console.error('Personality change error:', error);
          });
      });
    }

    // Vision analysis
    const analyzeImageBtn = document.getElementById('analyze-image-btn');
    const visionUpload = document.getElementById('vision-upload');
    
    if (analyzeImageBtn && visionUpload) {
      analyzeImageBtn.addEventListener('click', async () => {
        const file = visionUpload.files[0];
        if (!file) {
          addMessage('System', 'Please select an image first', 'error-message');
          return;
        }

        const prompt = document.getElementById('vision-prompt') ? 
          document.getElementById('vision-prompt').value : 'What\'s in this image? Describe it in detail.';

        addMessage('You', `Analyzing image: ${file.name}`, 'user-message');
        const loading = showLoading('Analyzing image with AI vision...');

        try {
          const formData = new FormData();
          formData.append('image', file);
          formData.append('prompt', prompt);

          const res = await fetch(`${API_BASE}/api/vision/analyze`, {
            method: 'POST',
            body: formData
          });

          const data = await res.json();
          
          if (data.success) {
            addMessage('GThinker', `**Vision Analysis:**\n\n${data.analysis}`, 'bot-message', {
              model: data.model_used
            });
          } else {
            addMessage('System', `Vision analysis failed: ${data.error}`, 'error-message');
          }
        } catch (err) {
          const errorMessage = handleApiError(err, 'vision analysis');
          addMessage('System', errorMessage, 'error-message');
        } finally {
          removeLoading(loading);
        }
      });
    }
  }

  // Global helper functions
  window.downloadImage = function(url, filename) {
    const a = document.createElement('a');
    a.href = url;
    a.download = filename || 'gthinker-generated-image.png';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  // Initialize the application
  function init() {
    initializeEventListeners();
    updateActiveNav();
    
    // Welcome message
    addMessage('GThinker', 
      `**Welcome to GThinker ProMax!** 🚀

I'm your advanced AI assistant with multiple personalities, vision analysis, and powerful tools.

**Available Features:**
• 💬 **AI Chat** with different personalities
• 🎭 **Personality System** - change how I respond
• 👁️ **Vision Analysis** - upload and analyze images
• 🌐 **Translation** between multiple languages
• 📊 **Sentiment Analysis** - understand text emotions
• 🎤 **Voice Commands** - speak instead of type
• 📁 **File Analysis** - PDFs, documents, and more
• 🎨 **Image Generation** - create images with AI

Choose a feature from the sidebar or start chatting!`, 
      'bot-message'
    );

    // Check backend connectivity
    checkBackendStatus();
  }

  // Backend status check
  async function checkBackendStatus() {
    try {
      const res = await fetch(`${API_BASE}/api/check-model-access`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ model: 'gpt-3.5-turbo' })
      });
      
      if (res.ok) {
        console.log('✅ Backend connected successfully');
      } else {
        addMessage('System', '⚠️ Backend connection issue detected', 'error-message');
      }
    } catch (error) {
      console.warn('Backend status check failed:', error);
    }
  }

  // Start the application
  init();
});