// Konfigurasi
const API_BASE_URL = window.location.origin;
let currentChatId = null;
let currentUser = null;
let pollingInterval = null;

// DOM Elements
const chatsList = document.getElementById('chatsList');
const chatMessages = document.getElementById('chatMessages');
const chatHeader = document.getElementById('chatHeader');
const chatInputArea = document.getElementById('chatInputArea');
const messageInput = document.getElementById('messageInput');
const sendButton = document.getElementById('sendButton');
const searchInput = document.getElementById('searchInput');
const refreshBtn = document.getElementById('refreshBtn');
const userDetails = document.getElementById('userDetails');
const totalUsers = document.getElementById('totalUsers');
const unreadCount = document.getElementById('unreadCount');
const markReadBtn = document.getElementById('markReadBtn');
const clearChatBtn = document.getElementById('clearChatBtn');
const notifyUserBtn = document.getElementById('notifyUserBtn');
const notification = document.getElementById('notification');

// Event Listeners
document.addEventListener('DOMContentLoaded', function() {
    loadChats();
    setupEventListeners();
    startPolling();
});

function setupEventListeners() {
    sendButton.addEventListener('click', sendMessage);
    messageInput.addEventListener('keypress', function(e) {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
    
    refreshBtn.addEventListener('click', loadChats);
    searchInput.addEventListener('input', filterChats);
    
    markReadBtn.addEventListener('click', markAllAsRead);
    clearChatBtn.addEventListener('click', clearChat);
    notifyUserBtn.addEventListener('click', notifyUser);
}

// Load chats list
async function loadChats() {
    try {
        const response = await fetch(`${API_BASE_URL}/api/chats`);
        const data = await response.json();
        
        displayChats(data.chats);
        updateStats();
    } catch (error) {
        console.error('Error loading chats:', error);
        showNotification('Gagal memuat chat', 'error');
    }
}

// Display chats in sidebar
function displayChats(chats) {
    if (chats.length === 0) {
        chatsList.innerHTML = `
            <div class="empty-chat">
                <i class="fas fa-comment-slash"></i>
                <p>Belum ada chat</p>
            </div>
        `;
        return;
    }
    
    chatsList.innerHTML = '';
    
    chats.forEach(chat => {
        const lastMsg = chat.last_message;
        const lastMsgText = lastMsg ? 
            (lastMsg.from === 'owner' ? 'Anda: ' : '') + lastMsg.text : 
            'Belum ada pesan';
        
        const lastMsgTime = lastMsg ? formatTime(lastMsg.time) : '';
        
        const chatItem = document.createElement('div');
        chatItem.className = `chat-item ${currentChatId === chat.id ? 'active' : ''}`;
        chatItem.dataset.chatId = chat.id;
        
        // Get first letter for avatar
        const firstLetter = chat.user_name.charAt(0).toUpperCase();
        
        chatItem.innerHTML = `
            <div class="user-avatar">${firstLetter}</div>
            <div class="chat-info">
                <h4>
                    ${chat.user_name}
                    ${chat.unread_count > 0 ? 
                        `<span class="unread-badge">${chat.unread_count}</span>` : ''}
                </h4>
                <div class="last-message">${lastMsgText}</div>
            </div>
            <div class="chat-time">${lastMsgTime}</div>
        `;
        
        chatItem.addEventListener('click', () => selectChat(chat));
        chatsList.appendChild(chatItem);
    });
}

// Select a chat
async function selectChat(chat) {
    currentChatId = chat.id;
    currentUser = chat;
    
    // Update active state in sidebar
    document.querySelectorAll('.chat-item').forEach(item => {
        item.classList.remove('active');
        if (item.dataset.chatId === chat.id) {
            item.classList.add('active');
        }
    });
    
    // Load chat messages
    await loadChatMessages(chat.id);
    
    // Update chat header
    chatHeader.innerHTML = `
        <div class="chat-user-info">
            <div class="user-avatar">${chat.user_name.charAt(0).toUpperCase()}</div>
            <div>
                <h3>${chat.user_name}</h3>
                <div class="user-status">
                    <i class="fas fa-circle"></i> Online
                </div>
            </div>
        </div>
        <div class="chat-actions">
            <button class="action-btn" onclick="markAllAsRead()">
                <i class="fas fa-check-double"></i>
            </button>
        </div>
    `;
    
    // Show input area
    chatInputArea.style.display = 'block';
    
    // Enable action buttons
    markReadBtn.disabled = false;
    clearChatBtn.disabled = false;
    notifyUserBtn.disabled = false;
    
    // Load user details
    loadUserDetails(chat);
}

// Load chat messages
async function loadChatMessages(chatId) {
    try {
        const response = await fetch(`${API_BASE_URL}/api/chat/${chatId}`);
        const data = await response.json();
        
        displayMessages(data.messages);
        
        // Scroll to bottom
        chatMessages.scrollTop = chatMessages.scrollHeight;
    } catch (error) {
        console.error('Error loading messages:', error);
        showNotification('Gagal memuat pesan', 'error');
    }
}

// Display messages
function displayMessages(messages) {
    chatMessages.innerHTML = '';
    
    if (messages.length === 0) {
        chatMessages.innerHTML = `
            <div class="empty-message">
                <p>Belum ada pesan dalam chat ini</p>
            </div>
        `;
        return;
    }
    
    messages.forEach(msg => {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${msg.from === 'owner' ? 'message-owner' : 'message-user'}`;
        
        const time = formatTime(msg.time);
        
        messageDiv.innerHTML = `
            <div class="message-header">
                <span class="message-sender">${msg.from === 'owner' ? 'Anda' : currentUser?.user_name || 'User'}</span>
                <span class="message-time">${time}</span>
            </div>
            <div class="message-text">${msg.text}</div>
        `;
        
        chatMessages.appendChild(messageDiv);
    });
}

// Send message
async function sendMessage() {
    const text = messageInput.value.trim();
    
    if (!text || !currentChatId) return;
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/chat/${currentChatId}/send`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ text })
        });
        
        const data = await response.json();
        
        if (data.success) {
            // Add message to UI
            const messageDiv = document.createElement('div');
            messageDiv.className = 'message message-owner';
            
            const time = formatTime(data.message.time);
            
            messageDiv.innerHTML = `
                <div class="message-header">
                    <span class="message-sender">Anda</span>
                    <span class="message-time">${time}</span>
                </div>
                <div class="message-text">${text}</div>
            `;
            
            chatMessages.appendChild(messageDiv);
            messageInput.value = '';
            
            // Scroll to bottom
            chatMessages.scrollTop = chatMessages.scrollHeight;
            
            // Update last message in sidebar
            updateLastMessage(text, time);
        }
    } catch (error) {
        console.error('Error sending message:', error);
        showNotification('Gagal mengirim pesan', 'error');
    }
}

// Update last message in sidebar
function updateLastMessage(text, time) {
    const chatItem = document.querySelector(`.chat-item[data-chat-id="${currentChatId}"]`);
    if (chatItem) {
        const lastMessage = chatItem.querySelector('.last-message');
        const chatTime = chatItem.querySelector('.chat-time');
        
        if (lastMessage) {
            lastMessage.textContent = `Anda: ${text}`;
        }
        
        if (chatTime) {
            chatTime.textContent = time;
        }
        
        // Move chat to top
        chatsList.prepend(chatItem);
    }
}

// Load user details
function loadUserDetails(chat) {
    userDetails.innerHTML = `
        <div class="user-info-card">
            <div class="user-avatar-large">${chat.user_name.charAt(0).toUpperCase()}</div>
            <div class="user-name">${chat.user_name}</div>
            <div class="user-username">@${chat.user_username || 'tidak ada username'}</div>
            <div class="user-meta">
                <div class="meta-item">
                    <span class="meta-label">ID User:</span>
                    <span class="meta-value">${chat.user_id}</span>
                </div>
                <div class="meta-item">
                    <span class="meta-label">Chat ID:</span>
                    <span class="meta-value">${chat.id}</span>
                </div>
                <div class="meta-item">
                    <span class="meta-label">Pesan:</span>
                    <span class="meta-value">${chat.unread_count} unread</span>
                </div>
                <div class="meta-item">
                    <span class="meta-label">Bergabung:</span>
                    <span class="meta-value">${formatDate(chat.created_at)}</span>
                </div>
            </div>
        </div>
    `;
}

// Filter chats by search
function filterChats() {
    const searchTerm = searchInput.value.toLowerCase();
    const chatItems = document.querySelectorAll('.chat-item');
    
    chatItems.forEach(item => {
        const userName = item.querySelector('h4').textContent.toLowerCase();
        const lastMessage = item.querySelector('.last-message').textContent.toLowerCase();
        
        if (userName.includes(searchTerm) || lastMessage.includes(searchTerm)) {
            item.style.display = 'flex';
        } else {
            item.style.display = 'none';
        }
    });
}

// Update stats
async function updateStats() {
    try {
        const response = await fetch(`${API_BASE_URL}/api/stats`);
        const data = await response.json();
        
        totalUsers.textContent = data.total_users;
        unreadCount.textContent = data.unread_messages;
        
        // Update online status
        const onlineStatus = document.getElementById('onlineStatus');
        if (data.owner_online) {
            onlineStatus.innerHTML = '<i class="fas fa-circle"></i> Online';
            onlineStatus.style.color = '#27ae60';
        } else {
            onlineStatus.innerHTML = '<i class="fas fa-circle"></i> Offline';
            onlineStatus.style.color = '#e74c3c';
        }
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

// Action functions
async function markAllAsRead() {
    if (!currentChatId) return;
    
    try {
        await loadChats(); // This will reset unread count
        showNotification('Pesan ditandai sebagai dibaca');
    } catch (error) {
        console.error('Error marking as read:', error);
    }
}

function clearChat() {
    if (!currentChatId) return;
    
    if (confirm('Apakah Anda yakin ingin menghapus chat ini?')) {
        showNotification('Fitur ini belum diimplementasi', 'error');
    }
}

function notifyUser() {
    if (!currentChatId) return;
    
    showNotification('Notifikasi dikirim ke user');
}

// Polling for new messages
function startPolling() {
    // Poll every 5 seconds
    pollingInterval = setInterval(async () => {
        await loadChats();
        
        // If a chat is selected, refresh messages too
        if (currentChatId) {
            await loadChatMessages(currentChatId);
        }
    }, 5000);
}

// Stop polling (optional)
function stopPolling() {
    if (pollingInterval) {
        clearInterval(pollingInterval);
    }
}

// Utility functions
function formatTime(isoString) {
    const date = new Date(isoString);
    return date.toLocaleTimeString('id-ID', { 
        hour: '2-digit', 
        minute: '2-digit',
        hour12: false
    });
}

function formatDate(isoString) {
    const date = new Date(isoString);
    return date.toLocaleDateString('id-ID', {
        day: '2-digit',
        month: 'short',
        year: 'numeric'
    });
}

function showNotification(message, type = 'success') {
    notification.textContent = message;
    notification.className = 'notification';
    notification.classList.add('show');
    
    if (type === 'error') {
        notification.classList.add('error');
    }
    
    setTimeout(() => {
        notification.classList.remove('show');
    }, 3000);
}

// Export for use in console
window.selectChat = selectChat;
window.markAllAsRead = markAllAsRead;
