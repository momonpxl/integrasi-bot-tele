from flask import Flask, render_template, jsonify, request
import json
from datetime import datetime

app = Flask(__name__)
# Hapus CORS karena tidak diperlukan untuk localhost

DB_FILE = 'db.json'

def load_db():
    """Load database dari file JSON"""
    try:
        with open(DB_FILE, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return {"users": {}, "owner": None, "chats": []}

def save_db(db):
    """Simpan database ke file JSON"""
    with open(DB_FILE, 'w') as f:
        json.dump(db, f, indent=2)

@app.route('/')
def index():
    """Halaman utama untuk owner"""
    return render_template('index.html')

@app.route('/api/chats')
def get_chats():
    """API untuk mendapatkan list chat"""
    db = load_db()
    
    # Format data untuk frontend
    chats = []
    for chat in db.get("chats", []):
        last_message = None
        if chat["messages"]:
            last_msg = chat["messages"][-1]
            last_message = {
                "text": last_msg["text"],
                "time": last_msg["time"],
                "from": last_msg["from"]
            }
        
        chats.append({
            "id": chat["id"],
            "user_id": chat["user_id"],
            "user_name": chat.get("user_name", "Unknown"),
            "user_username": chat.get("user_username", ""),
            "unread_count": chat.get("unread_count", 0),
            "last_message": last_message,
            "created_at": chat.get("created_at")
        })
    
    # Urutkan berdasarkan unread count dan waktu
    chats.sort(key=lambda x: (x["unread_count"] > 0, x.get("created_at", "")), reverse=True)
    
    return jsonify({"chats": chats})

@app.route('/api/chat/<chat_id>')
def get_chat(chat_id):
    """API untuk mendapatkan pesan dalam chat tertentu"""
    db = load_db()
    
    for chat in db["chats"]:
        if chat["id"] == chat_id:
            # Reset unread count saat chat dibuka
            chat["unread_count"] = 0
            save_db(db)
            
            return jsonify({
                "chat_id": chat["id"],
                "user_name": chat.get("user_name", "Unknown"),
                "user_username": chat.get("user_username", ""),
                "messages": chat["messages"]
            })
    
    return jsonify({"error": "Chat tidak ditemukan"}), 404

@app.route('/api/chat/<chat_id>/send', methods=['POST'])
def send_message(chat_id):
    """API untuk mengirim pesan sebagai owner"""
    db = load_db()
    
    data = request.json
    text = data.get("text", "").strip()
    
    if not text:
        return jsonify({"error": "Pesan tidak boleh kosong"}), 400
    
    # Cari chat
    for chat in db["chats"]:
        if chat["id"] == chat_id:
            # Tambahkan pesan
            message = {
                "id": f"msg_{len(chat['messages']) + 1}",
                "from": "owner",
                "text": text,
                "time": datetime.now().isoformat(),
                "read": True
            }
            chat["messages"].append(message)
            save_db(db)
            
            # Simpan pesan ke log file untuk bot (alternatif komunikasi)
            with open('bot_messages.log', 'a') as f:
                f.write(f"{chat_id}:{text}\n")
            
            return jsonify({"success": True, "message": message})
    
    return jsonify({"error": "Chat tidak ditemukan"}), 404

@app.route('/api/stats')
def get_stats():
    """API untuk mendapatkan statistik"""
    db = load_db()
    
    total_users = len(db.get("users", {}))
    total_chats = len(db.get("chats", []))
    
    unread_total = 0
    for chat in db.get("chats", []):
        unread_total += chat.get("unread_count", 0)
    
    return jsonify({
        "total_users": total_users,
        "total_chats": total_chats,
        "unread_messages": unread_total,
        "owner_online": db.get("owner") is not None
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000, host='0.0.0.0')
