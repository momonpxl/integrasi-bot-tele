import os
import json
import logging
import time
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Konfigurasi logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Database sederhana
DB_FILE = 'db.json'
BOT_MESSAGES_FILE = 'bot_messages.log'

def load_db():
    """Load database dari file JSON"""
    try:
        with open(DB_FILE, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        # Struktur default database
        return {
            "users": {},      # user_id: {name, username, chat_id}
            "owner": None,    # owner chat_id
            "chats": []       # {id, user_id, user_name, messages: [{from, text, time, read}]}
        }

def save_db(db):
    """Simpan database ke file JSON"""
    with open(DB_FILE, 'w') as f:
        json.dump(db, f, indent=2)

def get_or_create_user(db, user_id, username, name, chat_id):
    """Dapatkan atau buat user baru"""
    if str(user_id) not in db["users"]:
        db["users"][str(user_id)] = {
            "name": name,
            "username": username,
            "chat_id": chat_id,
            "created_at": datetime.now().isoformat()
        }
        save_db(db)
        logger.info(f"User baru: {name} (@{username})")
    
    return db["users"][str(user_id)]

def get_user_chat(db, user_id):
    """Dapatkan atau buat chat untuk user"""
    for chat in db["chats"]:
        if chat["user_id"] == str(user_id):
            return chat
    
    # Buat chat baru
    user = db["users"].get(str(user_id), {})
    new_chat = {
        "id": f"chat_{len(db['chats']) + 1}",
        "user_id": str(user_id),
        "user_name": user.get("name", "Unknown"),
        "user_username": user.get("username", ""),
        "messages": [],
        "created_at": datetime.now().isoformat(),
        "unread_count": 0
    }
    db["chats"].append(new_chat)
    save_db(db)
    return new_chat

def add_message(db, chat_id, sender, text, is_owner=False):
    """Tambahkan pesan ke chat"""
    for chat in db["chats"]:
        if chat["id"] == chat_id:
            message = {
                "id": f"msg_{len(chat['messages']) + 1}",
                "from": "owner" if is_owner else "user",
                "text": text,
                "time": datetime.now().isoformat(),
                "read": is_owner  # Pesan dari owner langsung dianggap read
            }
            chat["messages"].append(message)
            
            # Update unread count
            if not is_owner:
                chat["unread_count"] = chat.get("unread_count", 0) + 1
            
            save_db(db)
            return message
    return None

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler untuk command /start"""
    user = update.effective_user
    chat_id = update.effective_chat.id
    
    db = load_db()
    get_or_create_user(db, user.id, user.username, user.full_name, chat_id)
    
    # Tentukan apakah user adalah owner atau bukan
    is_owner = db.get("owner") == chat_id
    
    if is_owner:
        # Owner: tampilkan list user yang chat
        keyboard = []
        for chat in db["chats"]:
            user_name = chat.get("user_name", "Unknown")
            unread = chat.get("unread_count", 0)
            button_text = f"{user_name}"
            if unread > 0:
                button_text += f" ({unread})"
            
            keyboard.append([
                InlineKeyboardButton(
                    button_text, 
                    callback_data=f"chat_{chat['id']}"
                )
            ])
        
        reply_markup = InlineKeyboardMarkup(keyboard) if keyboard else None
        
        await update.message.reply_text(
            "👑 Anda adalah OWNER\n"
            "Pilih user untuk melihat percakapan:",
            reply_markup=reply_markup
        )
    else:
        # User biasa
        welcome_message = (
            f"Halo {user.full_name}! 👋\n\n"
            "Saya adalah bot customer service. "
            "Silakan kirim pesan Anda dan owner akan membalas secepat mungkin.\n\n"
            "Anda juga bisa mengunjungi web panel di:\n"
            f"{os.getenv('WEB_URL', 'http://localhost:5000')}"
        )
        await update.message.reply_text(welcome_message)
        
        # Buat chat untuk user jika belum ada
        user_chat = get_user_chat(db, user.id)
        
        # Kirim notifikasi ke owner jika ada
        owner_chat_id = db.get("owner")
        if owner_chat_id:
            try:
                await context.bot.send_message(
                    chat_id=owner_chat_id,
                    text=f"📨 User baru: {user.full_name} (@{user.username})"
                )
            except Exception as e:
                logger.error(f"Gagal kirim notifikasi ke owner: {e}")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler untuk pesan teks dari user"""
    user = update.effective_user
    text = update.message.text
    chat_id = update.effective_chat.id
    
    db = load_db()
    
    # Cek apakah ini owner
    is_owner = db.get("owner") == chat_id
    
    if is_owner:
        # Owner mengirim pesan dalam mode reply
        if context.user_data.get("replying_to"):
            target_chat_id = context.user_data["replying_to"]
            message = add_message(db, target_chat_id, "owner", text, is_owner=True)
            
            if message:
                # Kirim ke user
                target_chat = None
                for chat in db["chats"]:
                    if chat["id"] == target_chat_id:
                        target_chat = chat
                        break
                
                if target_chat:
                    user_data = db["users"].get(target_chat["user_id"])
                    if user_data:
                        try:
                            await context.bot.send_message(
                                chat_id=user_data["chat_id"],
                                text=f"👑 Owner:\n{text}"
                            )
                            await update.message.reply_text("✅ Pesan terkirim ke user")
                        except Exception as e:
                            await update.message.reply_text(f"❌ Gagal mengirim pesan: {e}")
            
            # Reset reply mode
            context.user_data["replying_to"] = None
        else:
            await update.message.reply_text(
                "Pilih user dari /start untuk mulai membalas pesan"
            )
    else:
        # User biasa mengirim pesan
        user_chat = get_user_chat(db, user.id)
        message = add_message(db, user_chat["id"], "user", text)
        
        # Konfirmasi ke user
        await update.message.reply_text("✅ Pesan telah dikirim ke owner")
        
        # Kirim notifikasi ke owner
        owner_chat_id = db.get("owner")
        if owner_chat_id:
            try:
                keyboard = [[InlineKeyboardButton("📨 Balas", callback_data=f"reply_{user_chat['id']}")]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                await context.bot.send_message(
                    chat_id=owner_chat_id,
                    text=f"📩 Pesan dari {user.full_name} (@{user.username}):\n\n{text}",
                    reply_markup=reply_markup
                )
            except Exception as e:
                logger.error(f"Gagal kirim notifikasi ke owner: {e}")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler untuk tombol inline"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    db = load_db()
    
    if data.startswith("chat_"):
        # Owner memilih chat user
        chat_id = data.replace("chat_", "")
        
        # Cari chat
        selected_chat = None
        for chat in db["chats"]:
            if chat["id"] == chat_id:
                selected_chat = chat
                break
        
        if selected_chat:
            # Tampilkan pesan
            messages_text = ""
            for msg in selected_chat["messages"][-10:]:  # 10 pesan terakhir
                sender = "👑 Owner" if msg["from"] == "owner" else "👤 User"
                time = datetime.fromisoformat(msg["time"]).strftime("%H:%M")
                messages_text += f"[{time}] {sender}: {msg['text']}\n"
            
            # Reset unread count
            selected_chat["unread_count"] = 0
            save_db(db)
            
            keyboard = [[
                InlineKeyboardButton("📝 Balas", callback_data=f"reply_{chat_id}"),
                InlineKeyboardButton("📋 Semua Chat", callback_data="back_to_chats")
            ]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            user_name = selected_chat.get("user_name", "Unknown")
            await query.edit_message_text(
                f"Chat dengan {user_name}:\n\n{messages_text}",
                reply_markup=reply_markup
            )
    
    elif data.startswith("reply_"):
        # Owner ingin membalas chat
        chat_id = data.replace("reply_", "")
        context.user_data["replying_to"] = chat_id
        
        # Cari nama user
        user_name = "Unknown"
        for chat in db["chats"]:
            if chat["id"] == chat_id:
                user_name = chat.get("user_name", "Unknown")
                break
        
        await query.edit_message_text(
            f"📝 Membalas chat untuk {user_name}\n"
            "Ketik pesan Anda sekarang:"
        )
    
    elif data == "back_to_chats":
        # Kembali ke list chat
        keyboard = []
        for chat in db["chats"]:
            user_name = chat.get("user_name", "Unknown")
            unread = chat.get("unread_count", 0)
            button_text = f"{user_name}"
            if unread > 0:
                button_text += f" ({unread})"
            
            keyboard.append([
                InlineKeyboardButton(button_text, callback_data=f"chat_{chat['id']}")
            ])
        
        reply_markup = InlineKeyboardMarkup(keyboard) if keyboard else None
        
        await query.edit_message_text(
            "Pilih user untuk melihat percakapan:",
            reply_markup=reply_markup
        )

async def set_owner(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Command untuk set owner (hanya untuk admin)"""
    chat_id = update.effective_chat.id
    
    db = load_db()
    db["owner"] = chat_id
    save_db(db)
    
    await update.message.reply_text(
        "✅ Anda sekarang di-set sebagai OWNER\n"
        "Gunakan /start untuk melihat chat dari user"
    )

def check_web_messages():
    """Cek pesan dari web interface"""
    try:
        if os.path.exists(BOT_MESSAGES_FILE):
            with open(BOT_MESSAGES_FILE, 'r') as f:
                lines = f.readlines()
            
            # Hapus file setelah dibaca
            os.remove(BOT_MESSAGES_FILE)
            
            return lines
    except Exception as e:
        logger.error(f"Error reading web messages: {e}")
    
    return []

async def process_web_messages(application):
    """Proses pesan dari web interface"""
    lines = check_web_messages()
    
    for line in lines:
        try:
            line = line.strip()
            if not line:
                continue
                
            # Format: chat_id:message
            if ':' in line:
                chat_id, message = line.split(':', 1)
                
                # Cari chat dan user
                db = load_db()
                target_chat = None
                target_user_id = None
                
                for chat in db["chats"]:
                    if chat["id"] == chat_id:
                        target_chat = chat
                        target_user_id = chat["user_id"]
                        break
                
                if target_chat and target_user_id:
                    # Tambahkan ke database
                    add_message(db, chat_id, "owner", message, is_owner=True)
                    
                    # Kirim ke user via Telegram
                    user_data = db["users"].get(target_user_id)
                    if user_data:
                        await application.bot.send_message(
                            chat_id=user_data["chat_id"],
                            text=f"👑 Owner:\n{message}"
                        )
                        logger.info(f"Pesan dari web terkirim ke user {target_user_id}")
        except Exception as e:
            logger.error(f"Error processing web message: {e}")

async def web_message_checker(context: ContextTypes.DEFAULT_TYPE):
    """Background job untuk cek pesan dari web"""
    await process_web_messages(context.application)

def main():
    """Main function untuk menjalankan bot"""
    # Token bot dari environment variable
    BOT_TOKEN = os.getenv("BOT_TOKEN")
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN tidak ditemukan di environment variable!")
        return
    
    # Buat aplikasi
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Tambahkan handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("setowner", set_owner))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Tambahkan job untuk cek pesan dari web setiap 2 detik
    job_queue = application.job_queue
    job_queue.run_repeating(web_message_checker, interval=2, first=1)
    
    # Jalankan bot
    logger.info("Bot sedang berjalan...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
