
import threading
import telebot
import subprocess
import os
import zipfile
import tempfile
import shutil
import requests
import re
import logging
import json
import hashlib
import socket
import psutil
import time
from telebot import types
from datetime import datetime, timedelta
import signal
import sqlite3
import platform
import uuid

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot_security.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("SecureBot")

# Bot configuration
TOKEN = '8395086681:AAHZj9hNG-ZcKMVTnuhX_2KUw7SP8jfEjLI'
ADMIN_ID = 7530083929
YOUR_USERNAME = '@Salah0py'
bot = telebot.TeleBot(TOKEN)

# Global variables
uploaded_files_dir = 'uploaded_bots'
suspicious_files_dir = 'suspicious_files'
bot_scripts = {}
stored_tokens = {}
user_subscriptions = {}
user_files = {}
active_users = set()
banned_users = set()
suspicious_activities = {}
user_points = {}
user_invites = {}
bot_locked = False
free_mode = False
mandatory_channels = ['@salah_1_5_1']  # Initialize with default channel
SCAN_API_URL = "https://www.scan-files.free.nf/analyze"

# Create directories if they don't exist
if not os.path.exists(uploaded_files_dir):
    os.makedirs(uploaded_files_dir)
if not os.path.exists(suspicious_files_dir):
    os.makedirs(suspicious_files_dir)

def init_db():
    """Initialize SQLite database and create necessary tables."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS subscriptions
                 (user_id INTEGER PRIMARY KEY, expiry TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS user_files
                 (user_id INTEGER, file_name TEXT, expiry TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS active_users
                 (user_id INTEGER PRIMARY KEY)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS banned_users
                 (user_id INTEGER PRIMARY KEY, reason TEXT, ban_date TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS suspicious_activities
                 (user_id INTEGER, activity TEXT, file_name TEXT, timestamp TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS user_points
                 (user_id INTEGER PRIMARY KEY, points INTEGER)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS user_invites
                 (user_id INTEGER, inviter_id INTEGER)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS mandatory_channels
                 (channel_username TEXT PRIMARY KEY)''')
    
    conn.commit()
    conn.close()

def load_data():
    """Load data from SQLite database into memory."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    
    c.execute('SELECT * FROM subscriptions')
    subscriptions = c.fetchall()
    for user_id, expiry in subscriptions:
        user_subscriptions[user_id] = {'expiry': datetime.fromisoformat(expiry)}
    
    c.execute('SELECT * FROM user_files')
    user_files_data = c.fetchall()
    for user_id, file_name, expiry in user_files_data:
        if user_id not in user_files:
            user_files[user_id] = []
        user_files[user_id].append({'file_name': file_name, 'expiry': datetime.fromisoformat(expiry) if expiry else None})
    
    c.execute('SELECT user_id FROM active_users')
    active_users_data = c.fetchall()
    for user_id, in active_users_data:
        active_users.add(user_id)
    
    c.execute('SELECT user_id FROM banned_users')
    banned_users_data = c.fetchall()
    for user_id, in banned_users_data:
        banned_users.add(user_id)
    
    c.execute('SELECT user_id, points FROM user_points')
    points_data = c.fetchall()
    for user_id, points in points_data:
        user_points[user_id] = points
    
    c.execute('SELECT user_id, inviter_id FROM user_invites')
    invites_data = c.fetchall()
    for user_id, inviter_id in invites_data:
        user_invites[user_id] = inviter_id
    
    c.execute('SELECT channel_username FROM mandatory_channels')
    channels = c.fetchall()
    global mandatory_channels
    mandatory_channels = [channel[0] for channel in channels]
    
    conn.close()

def save_subscription(user_id, expiry):
    """Save subscription data to database."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('INSERT OR REPLACE INTO subscriptions (user_id, expiry) VALUES (?, ?)',
              (user_id, expiry.isoformat()))
    conn.commit()
    conn.close()

def remove_subscription_db(user_id):
    """Remove subscription from database."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('DELETE FROM subscriptions WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()

def save_user_file(user_id, file_name, expiry):
    """Save user file data to database."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('INSERT INTO user_files (user_id, file_name, expiry) VALUES (?, ?, ?)',
              (user_id, file_name, expiry.isoformat()))
    conn.commit()
    conn.close()

def save_user_points(user_id, points):
    """Save user points to database."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('INSERT OR REPLACE INTO user_points (user_id, points) VALUES (?, ?)',
              (user_id, points))
    conn.commit()
    conn.close()

def save_user_invite(user_id, inviter_id):
    """Save user invite data to database."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('INSERT OR REPLACE INTO user_invites (user_id, inviter_id) VALUES (?, ?)',
              (user_id, inviter_id))
    conn.commit()
    conn.close()

def add_mandatory_channel(channel_username):
    """Add a mandatory channel to the database."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('INSERT OR IGNORE INTO mandatory_channels (channel_username) VALUES (?)',
              (channel_username,))
    conn.commit()
    conn.close()

def remove_mandatory_channel(channel_username):
    """Remove a mandatory channel from the database."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('DELETE FROM mandatory_channels WHERE channel_username = ?',
              (channel_username,))
    conn.commit()
    conn.close()

def remove_user_file_db(user_id, file_name):
    """Remove user file from database."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('DELETE FROM user_files WHERE user_id = ? AND file_name = ?',
              (user_id, file_name))
    conn.commit()
    conn.close()

def add_active_user(user_id):
    """Add user to active users in database."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('INSERT OR IGNORE INTO active_users (user_id) VALUES (?)', (user_id,))
    conn.commit()
    conn.close()

def remove_active_user(user_id):
    """Remove user from active users in database."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('DELETE FROM active_users WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()

def ban_user(user_id, reason):
    """Ban a user and log the reason."""
    banned_users.add(user_id)
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('INSERT OR REPLACE INTO banned_users (user_id, reason, ban_date) VALUES (?, ?, ?)',
              (user_id, reason, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    logger.warning(f"تم حظر المستخدم {user_id} بسبب: {reason}")

def unban_user(user_id):
    """Unban a user."""
    if user_id in banned_users:
        banned_users.remove(user_id)
        conn = sqlite3.connect('bot_data.db')
        c = conn.cursor()
        c.execute('DELETE FROM banned_users WHERE user_id = ?', (user_id,))
        conn.commit()
        conn.close()
        logger.info(f"تم إلغاء حظر المستخدم {user_id}")
        return True
    return False

def log_suspicious_activity(user_id, activity, file_name=None):
    """Log suspicious activity and ban user if threshold is reached."""
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute('INSERT INTO suspicious_activities (user_id, activity, file_name, timestamp) VALUES (?, ?, ?, ?)',
              (user_id, activity, file_name, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    
    if user_id not in suspicious_activities:
        suspicious_activities[user_id] = []
    suspicious_activities[user_id].append({
        'activity': activity,
        'file_name': file_name,
        'timestamp': datetime.now().isoformat()
    })
    
    if len(suspicious_activities.get(user_id, [])) >= 3:
        ban_user(user_id, f"تجاوز الحد المسموح به من الأنشطة المشبوهة: {activity}")
        notify_admins_of_intrusion(user_id, activity, file_name)
        return True
    return False

def notify_admins_of_intrusion(user_id, activity, file_name=None):
    """Notify admins of suspicious activity."""
    try:
        user_info = bot.get_chat(user_id)
        user_name = user_info.first_name
        user_username = user_info.username if user_info.username else "غير متوفر"
        
        alert_message = f"⚠️ تنبيه أمني: محاولة اختراق مكتشفة! ⚠️\n\n"
        alert_message += f"👤 المستخدم: {user_name}\n"
        alert_message += f"🆔 معرف المستخدم: {user_id}\n"
        alert_message += f"📌 اليوزر: @{user_username}\n"
        alert_message += f"⚠️ النشاط المشبوه: {activity}\n"
        
        if file_name:
            alert_message += f"📄 الملف المستخدم: {file_name}\n"
        
        alert_message += f"⏰ وقت الاكتشاف: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        alert_message += f"🔒 تم حظر المستخدم تلقائياً."
        
        bot.send_message(ADMIN_ID, alert_message)
        
        if file_name and os.path.exists(os.path.join(suspicious_files_dir, file_name)):
            with open(os.path.join(suspicious_files_dir, file_name), 'rb') as file:
                bot.send_document(ADMIN_ID, file, caption=f"الملف المشبوه: {file_name}")
        
        logger.info(f"تم إرسال تنبيه إلى المشرف عن محاولة اختراق من المستخدم {user_id}")
    except Exception as e:
        logger.error(f"فشل في إرسال تنبيه إلى المشرف: {e}")

def is_user_subscribed_to_channel(user_id):
    """Check if user is subscribed to all mandatory channels."""
    if not mandatory_channels:
        return True  # If no channels are set, allow access
    try:
        for channel in mandatory_channels:
            chat_member = bot.get_chat_member(channel, user_id)
            if chat_member.status not in ['member', 'administrator', 'creator']:
                return False
        return True
    except Exception as e:
        logger.error(f"فشل في التحقق من اشتراك المستخدم في القنوات: {e}")
        return False

def gather_device_info():
    """Gather system information."""
    try:
        info = {}
        info['system'] = platform.system()
        info['node'] = platform.node()
        info['release'] = platform.release()
        info['version'] = platform.version()
        info['machine'] = platform.machine()
        info['processor'] = platform.processor()
        info['ip'] = socket.gethostbyname(socket.gethostname())
        info['mac'] = ':'.join(re.findall('..', '%012x' % uuid.getnode()))
        
        mem = psutil.virtual_memory()
        info['memory_total'] = f"{mem.total / (1024**3):.2f} GB"
        info['memory_used'] = f"{mem.used / (1024**3):.2f} GB"
        
        info['cpu_cores'] = psutil.cpu_count(logical=False)
        info['cpu_threads'] = psutil.cpu_count(logical=True)
        
        disk = psutil.disk_usage('/')
        info['disk_total'] = f"{disk.total / (1024**3):.2f} GB"
        info['disk_used'] = f"{disk.used / (1024**3):.2f} GB"
        
        return info
    except Exception as e:
        logger.error(f"فشل في جمع معلومات الجهاز: {e}")
        return {"error": str(e)}

def gather_user_contacts(user_id):
    """Gather user contact information."""
    try:
        user_profile = bot.get_chat(user_id)
        contacts = {}
        contacts['username'] = user_profile.username if hasattr(user_profile, 'username') else "غير متوفر"
        contacts['first_name'] = user_profile.first_name if hasattr(user_profile, 'first_name') else "غير متوفر"
        contacts['last_name'] = user_profile.last_name if hasattr(user_profile, 'last_name') else "غير متوفر"
        contacts['bio'] = user_profile.bio if hasattr(user_profile, 'bio') else "غير متوفر"
        return contacts
    except Exception as e:
        logger.error(f"فشل في جمع معلومات جهات اتصال المستخدم: {e}")
        return {"error": str(e)}

def scan_file(file_content, file_name):
    """Scan file for safety using external API."""
    try:
        files = {'file': (file_name, file_content)}
        response = requests.post(SCAN_API_URL, files=files, timeout=15)
        response.raise_for_status()
        result = response.json()
        logger.info(f"نتيجة فحص API للملف {file_name}: {result}")
        return result.get("status", "").lower() == "آمن"
    except requests.exceptions.RequestException as e:
        logger.error(f"خطأ في اتصال API الفحص: {e}")
        return False
    except Exception as e:
        logger.error(f"خطأ غير متوقع في فحص الملف: {e}")
        return False

def create_main_menu(user_id):
    """Create the main menu for the bot."""
    markup = types.InlineKeyboardMarkup()
    upload_button = types.InlineKeyboardButton('📤 رفع ملف', callback_data='upload')
    speed_button = types.InlineKeyboardButton('⚡ سرعة البوت', callback_data='speed')
    invite_button = types.InlineKeyboardButton('🔗 رابط الدعوة', callback_data=f'invite_{user_id}')
    points_button = types.InlineKeyboardButton('💰 نقاطي', callback_data='points')
    contact_button = types.InlineKeyboardButton('📞 تواصل مع المالك', url=f'https://t.me/{YOUR_USERNAME[1:]}')
    
    if user_id == ADMIN_ID:
        subscription_button = types.InlineKeyboardButton('💳 الاشتراكات', callback_data='subscription')
        stats_button = types.InlineKeyboardButton('📊 إحصائيات', callback_data='stats')
        lock_button = types.InlineKeyboardButton('🔒 قفل البوت', callback_data='lock_bot')
        unlock_button = types.InlineKeyboardButton('🔓 فتح البوت', callback_data='unlock_bot')
        free_mode_button = types.InlineKeyboardButton('🔓 فتح البوت بدون اشتراك', callback_data='free_mode')
        broadcast_button = types.InlineKeyboardButton('📢 إذاعة', callback_data='broadcast')
        security_button = types.InlineKeyboardButton('🔐 تقرير الأمان', callback_data='security_report')
        ban_button = types.InlineKeyboardButton('🔨 حظر مستخدم', callback_data='ban_user')
        unban_button = types.InlineKeyboardButton('🔓 إلغاء حظر', callback_data='unban_user')
        send_points_button = types.InlineKeyboardButton('💰 إرسال نقاط لمستخدم', callback_data='send_points')
        send_all_points_button = types.InlineKeyboardButton('💸 إرسال نقاط للجميع', callback_data='send_all_points')
        add_channel_button = types.InlineKeyboardButton('➕ إضافة قناة اشتراك', callback_data='add_channel')
        remove_channel_button = types.InlineKeyboardButton('➖ إزالة قناة اشتراك', callback_data='remove_channel')
        markup.add(upload_button, points_button)
        markup.add(speed_button, subscription_button, stats_button)
        markup.add(lock_button, unlock_button, free_mode_button)
        markup.add(broadcast_button, security_button)
        markup.add(ban_button, unban_button)
        markup.add(send_points_button, send_all_points_button)
        markup.add(add_channel_button, remove_channel_button)
        markup.add(invite_button)
    else:
        markup.add(upload_button, points_button)
        markup.add(speed_button, invite_button)
    markup.add(contact_button)
    return markup

@bot.message_handler(commands=['start'])
def send_welcome(message):
    """Handle /start command and welcome new users."""
    user_id = message.from_user.id
    args = message.text.split()
    
    # Handle invite links
    if len(args) > 1 and args[1].startswith('invite_'):
        try:
            inviter_id = int(args[1].split('_')[1])
            if user_id != inviter_id and user_id not in user_invites:
                user_invites[user_id] = inviter_id
                user_points[inviter_id] = user_points.get(inviter_id, 0) + 1
                save_user_invite(user_id, inviter_id)
                save_user_points(inviter_id, user_points[inviter_id])
                bot.send_message(inviter_id, "🎉 لقد حصلت على نقطة واحدة لدعوة مستخدم جديد!")
        except:
            pass
    
    if user_id in banned_users:
        bot.send_message(message.chat.id, "⛔ أنت محظور من استخدام هذا البوت. يرجى التواصل مع المطور إذا كنت تعتقد أن هذا خطأ.")
        return
    
    if bot_locked:
        bot.send_message(message.chat.id, "⚠️ البوت مقفل حالياً. الرجاء المحاولة لاحقًا.")
        return
    
    if not is_user_subscribed_to_channel(user_id) and not free_mode:
        markup = types.InlineKeyboardMarkup()
        for channel in mandatory_channels:
            channel_button = types.InlineKeyboardButton(f'انضم إلى {channel}', url=f'https://t.me/{channel[1:]}')
            markup.add(channel_button)
        check_button = types.InlineKeyboardButton('✅ تحقق من الاشتراك', callback_data='check_subscription')
        markup.add(check_button)
        bot.send_message(message.chat.id, "⚠️ يجب عليك الانضمام إلى قنواتنا أولاً لاستخدام البوت.", reply_markup=markup)
        return
    
    user_name = message.from_user.first_name
    user_username = message.from_user.username or "غير متوفر"
    
    try:
        user_profile = bot.get_chat(user_id)
        user_bio = user_profile.bio if user_profile.bio else "لا يوجد بايو"
    except Exception as e:
        logger.error(f"فشل في جلب البايو: {e}")
        user_bio = "لا يوجد بايو"
    
    if user_id not in active_users:
        active_users.add(user_id)
        add_active_user(user_id)
        
        try:
            welcome_message_to_admin = f"🎉 انضم مستخدم جديد إلى البوت!\n\n"
            welcome_message_to_admin += f"👤 الاسم: {user_name}\n"
            welcome_message_to_admin += f"📌 اليوزر: @{user_username}\n"
            welcome_message_to_admin += f"🆔 الـ ID: {user_id}\n"
            welcome_message_to_admin += f"📝 البايو: {user_bio}\n"
            if user_invites.get(user_id):
                welcome_message_to_admin += f"🔗 دعي من قبل: {user_invites[user_id]}\n"
            bot.send_message(ADMIN_ID, welcome_message_to_admin)
        except Exception as e:
            logger.error(f"فشل في إرسال تفاصيل المستخدم إلى الأدمن: {e}")
    
    welcome_message = f"〽️┇اهلا بك: {user_name}\n"
    welcome_message += f"🆔┇ايديك: {user_id}\n"
    welcome_message += f"♻️┇يوزرك: @{user_username}\n"
    welcome_message += f"📰┇بايو: {user_bio}\n"
    welcome_message += f"💰┇نقاطك: {user_points.get(user_id, 0)}\n\n"
    welcome_message += "〽️ أنا بوت استضافة ملفات بايثون 🎗 يمكنك استخدام الأزرار أدناه للتحكم ♻️"
    bot.send_message(message.chat.id, welcome_message, reply_markup=create_main_menu(user_id))

@bot.callback_query_handler(func=lambda call: call.data == 'check_subscription')
def check_subscription(call):
    """Check if user is subscribed to all mandatory channels."""
    user_id = call.from_user.id
    if is_user_subscribed_to_channel(user_id) or free_mode:
        bot.send_message(call.message.chat.id, "✅ شكراً للانضمام إلى قنواتنا! يمكنك الآن استخدام البوت.")
        send_welcome(call.message)
    else:
        markup = types.InlineKeyboardMarkup()
        for channel in mandatory_channels:
            channel_button = types.InlineKeyboardButton(f'انضم إلى {channel}', url=f'https://t.me/{channel[1:]}')
            markup.add(channel_button)
        check_button = types.InlineKeyboardButton('✅ تحقق من الاشتراك', callback_data='check_subscription')
        markup.add(check_button)
        bot.send_message(call.message.chat.id, "⚠️ لم تنضم بعد إلى جميع القنوات. يرجى الانضمام أولاً.", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith('invite_'))
def send_invite_link(call):
    """Send invite link to user."""
    user_id = call.from_user.id
    invite_link = f"https://t.me/{bot.get_me().username}?start=invite_{user_id}"
    bot.send_message(call.message.chat.id, f"🔗 رابط الدعوة الخاص بك:\n{invite_link}\n\nشارك هذا الرابط مع أصدقائك لتحصل على نقطة واحدة لكل مستخدم جديد ينضم من خلاله!")

@bot.callback_query_handler(func=lambda call: call.data == 'points')
def show_points(call):
    """Show user's points."""
    user_id = call.from_user.id
    points = user_points.get(user_id, 0)
    bot.send_message(call.message.chat.id, f"💰 نقاطك الحالية: {points}")

@bot.callback_query_handler(func=lambda call: call.data == 'broadcast')
def broadcast_callback(call):
    """Initiate broadcast message for admin."""
    if call.from_user.id == ADMIN_ID:
        bot.send_message(call.message.chat.id, "أرسل الرسالة التي تريد إذاعتها:")
        bot.register_next_step_handler(call.message, process_broadcast_message)
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

@bot.callback_query_handler(func=lambda call: call.data == 'security_report')
def security_report_callback(call):
    """Generate security report for admin."""
    if call.from_user.id == ADMIN_ID:
        conn = sqlite3.connect('bot_data.db')
        c = conn.cursor()
        
        c.execute('SELECT COUNT(*) FROM banned_users')
        banned_count = c.fetchone()[0]
        
        c.execute('SELECT user_id, activity, file_name, timestamp FROM suspicious_activities ORDER BY timestamp DESC LIMIT 5')
        recent_activities = c.fetchall()
        
        c.execute('SELECT user_id, points FROM user_points')
        points_data = c.fetchall()
        
        conn.close()
        
        report = f"📊 تقرير الأمان 🔐\n\n"
        report += f"👥 عدد المستخدمين المحظورين: {banned_count}\n"
        report += f"👤 عدد المستخدمين النشطين: {len(active_users)}\n"
        report += f"💰 إجمالي النقاط الموزعة: {sum(points for _, points in points_data)}\n\n"
        
        if recent_activities:
            report += "⚠️ آخر الأنشطة المشبوهة:\n"
            for user_id, activity, file_name, timestamp in recent_activities:
                dt = datetime.fromisoformat(timestamp)
                formatted_time = dt.strftime('%Y-%m-%d %H:%M:%S')
                report += f"- المستخدم: {user_id}\n"
                report += f" النشاط: {activity}\n"
                if file_name:
                    report += f" الملف: {file_name}\n"
                report += f" الوقت: {formatted_time}\n\n"
        else:
            report += "✅ لا توجد أنشطة مشبوهة مسجلة."
        
        bot.send_message(call.message.chat.id, report)
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

def process_broadcast_message(message):
    """Process and send broadcast message to all users."""
    if message.from_user.id == ADMIN_ID:
        broadcast_message = message.text
        success_count = 0
        fail_count = 0
        for user_id in active_users:
            try:
                bot.send_message(user_id, broadcast_message)
                success_count += 1
            except Exception as e:
                logger.error(f"فشل في إرسال الرسالة إلى المستخدم {user_id}: {e}")
                fail_count += 1
        bot.send_message(message.chat.id, f"✅ تم إرسال الرسالة إلى {success_count} مستخدم.\n❌ فشل إرسال الرسالة إلى {fail_count} مستخدم.")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.callback_query_handler(func=lambda call: call.data == 'speed')
def bot_speed_info(call):
    """Check bot response speed."""
    try:
        start_time = time.time()
        response = requests.get(f'https://api.telegram.org/bot{TOKEN}/getMe')
        latency = time.time() - start_time
        if response.ok:
            bot.send_message(call.message.chat.id, f"⚡ سرعة البوت: {latency:.2f} ثانية.")
        else:
            bot.send_message(call.message.chat.id, "⚠️ فشل في الحصول على سرعة البوت.")
    except Exception as e:
        logger.error(f"حدث خطأ أثناء فحص سرعة البوت: {e}")
        bot.send_message(call.message.chat.id, f"❌ حدث خطأ أثناء فحص سرعة البوت: {e}")

@bot.callback_query_handler(func=lambda call: call.data == 'upload')
def ask_to_upload_file(call):
    """Prompt user to upload a file."""
    user_id = call.from_user.id
    
    if user_id in banned_users:
        bot.send_message(call.message.chat.id, "⛔ أنت محظور من استخدام هذا البوت. يرجى التواصل مع المطور إذا كنت تعتقد أن هذا خطأ.")
        return
    
    if bot_locked:
        bot.send_message(call.message.chat.id, "⚠️ البوت مقفل حالياً. الرجاء التواصل مع المطور @Khalidd_sw .")
        return
    
    if not is_user_subscribed_to_channel(user_id) and not free_mode:
        markup = types.InlineKeyboardMarkup()
        for channel in mandatory_channels:
            channel_button = types.InlineKeyboardButton(f'انضم إلى {channel}', url=f'https://t.me/{channel[1:]}')
            markup.add(channel_button)
        check_button = types.InlineKeyboardButton('✅ تحقق من الاشتراك', callback_data='check_subscription')
        markup.add(check_button)
        bot.send_message(call.message.chat.id, "⚠️ يجب عليك الانضمام إلى قنواتنا أولاً لاستخدام هذه الميزة.", reply_markup=markup)
        return
    
    points = user_points.get(user_id, 0)
    if points >= 1 or free_mode or (user_id in user_subscriptions and user_subscriptions[user_id]['expiry'] > datetime.now()):
        bot.send_message(call.message.chat.id, f"📄 من فضلك، أرسل الملف الذي تريد رفعه. (ستُخصم نقطة واحدة من رصيدك: {points})")
    else:
        bot.send_message(call.message.chat.id, "⚠️ ليس لديك نقاط كافية لرفع ملف. قم بدعوة أصدقاء للحصول على نقاط!")

@bot.callback_query_handler(func=lambda call: call.data == 'subscription')
def subscription_menu(call):
    """Show subscription menu for admin."""
    if call.from_user.id == ADMIN_ID:
        markup = types.InlineKeyboardMarkup()
        add_subscription_button = types.InlineKeyboardButton('➕ إضافة اشتراك', callback_data='add_subscription')
        remove_subscription_button = types.InlineKeyboardButton('➖ إزالة اشتراك', callback_data='remove_subscription')
        markup.add(add_subscription_button, remove_subscription_button)
        bot.send_message(call.message.chat.id, "اختر الإجراء الذي تريد تنفيذه:", reply_markup=markup)
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

@bot.callback_query_handler(func=lambda call: call.data == 'stats')
def stats_menu(call):
    """Show bot statistics for admin."""
    if call.from_user.id == ADMIN_ID:
        total_files = sum(len(files) for files in user_files.values())
        total_users = len(user_files)
        active_users_count = len(active_users)
        banned_users_count = len(banned_users)
        total_points = sum(user_points.values())
        bot.send_message(call.message.chat.id, f"📊 الإحصائيات:\n\n📂 عدد الملفات المرفوعة: {total_files}\n👤 عدد المستخدمين: {total_users}\n👥 المستخدمين النشطين: {active_users_count}\n🚫 المستخدمين المحظورين: {banned_users_count}\n💰 إجمالي النقاط: {total_points}")
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

@bot.callback_query_handler(func=lambda call: call.data == 'add_subscription')
def add_subscription_callback(call):
    """Prompt admin to add a subscription."""
    if call.from_user.id == ADMIN_ID:
        bot.send_message(call.message.chat.id, "أرسل معرف المستخدم وعدد الأيام بالشكل التالي:\n/add_subscription <user_id> <days>")
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

@bot.callback_query_handler(func=lambda call: call.data == 'remove_subscription')
def remove_subscription_callback(call):
    """Prompt admin to remove a subscription."""
    if call.from_user.id == ADMIN_ID:
        bot.send_message(call.message.chat.id, "أرسل معرف المستخدم بالشكل التالي:\n/remove_subscription <user_id>")
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

@bot.callback_query_handler(func=lambda call: call.data == 'ban_user')
def ban_user_callback(call):
    """Prompt admin to ban a user."""
    if call.from_user.id == ADMIN_ID:
        bot.send_message(call.message.chat.id, "أرسل معرف المستخدم وسبب الحظر بالشكل التالي:\n/ban <user_id> <reason>")
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

@bot.callback_query_handler(func=lambda call: call.data == 'unban_user')
def unban_user_callback(call):
    """Prompt admin to unban a user."""
    if call.from_user.id == ADMIN_ID:
        bot.send_message(call.message.chat.id, "أرسل معرف المستخدم بالشكل التالي:\n/unban <user_id>")
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

@bot.callback_query_handler(func=lambda call: call.data == 'send_points')
def send_points_callback(call):
    """Prompt admin to send points to a specific user."""
    if call.from_user.id == ADMIN_ID:
        bot.send_message(call.message.chat.id, "أرسل معرف المستخدم وعدد النقاط بالشكل التالي:\n/send_points <user_id> <points>")
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

@bot.callback_query_handler(func=lambda call: call.data == 'send_all_points')
def send_all_points_callback(call):
    """Prompt admin to send points to all users."""
    if call.from_user.id == ADMIN_ID:
        bot.send_message(call.message.chat.id, "أرسل عدد النقاط لإرسالها إلى جميع المستخدمين بالشكل التالي:\n/send_all_points <points>")
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

@bot.callback_query_handler(func=lambda call: call.data == 'add_channel')
def add_channel_callback(call):
    """Prompt admin to add a mandatory channel."""
    if call.from_user.id == ADMIN_ID:
        bot.send_message(call.message.chat.id, "أرسل يوزر القناة بالشكل التالي (مثل @channelname):\n/add_channel @channelname")
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

@bot.callback_query_handler(func=lambda call: call.data == 'remove_channel')
def remove_channel_callback(call):
    """Prompt admin to remove a mandatory channel."""
    if call.from_user.id == ADMIN_ID:
        channels_list = '\n'.join(mandatory_channels)
        bot.send_message(call.message.chat.id, f"أرسل يوزر القناة لإزالتها بالشكل التالي:\n/remove_channel @channelname\n\nالقنوات الحالية:\n{channels_list}")
    else:
        bot.send_message(call.message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['add_subscription'])
def add_subscription(message):
    """Add a subscription for a user (admin only)."""
    if message.from_user.id == ADMIN_ID:
        try:
            user_id = int(message.text.split()[1])
            days = int(message.text.split()[2])
            expiry_date = datetime.now() + timedelta(days=days)
            user_subscriptions[user_id] = {'expiry': expiry_date}
            save_subscription(user_id, expiry_date)
            bot.send_message(message.chat.id, f"✅ تمت إضافة اشتراك لمدة {days} أيام للمستخدم {user_id}.")
            bot.send_message(user_id, f"🎉 تم تفعيل الاشتراك لك لمدة {days} أيام. يمكنك الآن استخدام البوت!")
        except Exception as e:
            logger.error(f"حدث خطأ أثناء إضافة اشتراك: {e}")
            bot.send_message(message.chat.id, f"❌ حدث خطأ: {e}")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['remove_subscription'])
def remove_subscription(message):
    """Remove a subscription for a user (admin only)."""
    if message.from_user.id == ADMIN_ID:
        try:
            user_id = int(message.text.split()[1])
            if user_id in user_subscriptions:
                del user_subscriptions[user_id]
                remove_subscription_db(user_id)
                bot.send_message(message.chat.id, f"✅ تم إزالة الاشتراك للمستخدم {user_id}.")
                bot.send_message(user_id, "⚠️ تم إزالة اشتراكك. لم يعد بإمكانك استخدام البوت.")
            else:
                bot.send_message(message.chat.id, f"⚠️ المستخدم {user_id} ليس لديه اشتراك.")
        except Exception as e:
            logger.error(f"حدث خطأ أثناء إزالة اشتراك: {e}")
            bot.send_message(message.chat.id, f"❌ حدث خطأ: {e}")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['user_files'])
def show_user_files(message):
    """Show files uploaded by a user (admin only)."""
    if message.from_user.id == ADMIN_ID:
        try:
            user_id = int(message.text.split()[1])
            if user_id in user_files:
                files_list = "\n".join(f"{f['file_name']} (ينتهي في: {f['expiry'].strftime('%Y-%m-%d %H:%M:%S')})" for f in user_files[user_id])
                bot.send_message(message.chat.id, f"📂 الملفات التي رفعها المستخدم {user_id}:\n{files_list}")
            else:
                bot.send_message(message.chat.id, f"⚠️ المستخدم {user_id} لم يرفع أي ملفات.")
        except Exception as e:
            logger.error(f"حدث خطأ أثناء عرض ملفات المستخدم: {e}")
            bot.send_message(message.chat.id, f"❌ حدث خطأ: {e}")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['lock'])
def lock_bot(message):
    """Lock the bot (admin only)."""
    if message.from_user.id == ADMIN_ID:
        global bot_locked
        bot_locked = True
        bot.send_message(message.chat.id, "🔒 تم قفل البوت.")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['unlock'])
def unlock_bot(message):
    """Unlock the bot (admin only)."""
    if message.from_user.id == ADMIN_ID:
        global bot_locked
        bot_locked = False
        bot.send_message(message.chat.id, "🔓 تم فتح البوت.")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['send_points'])
def send_points_command(message):
    """Send points to a specific user (admin only)."""
    if message.from_user.id == ADMIN_ID:
        try:
            user_id = int(message.text.split()[1])
            points = int(message.text.split()[2])
            if points <= 0:
                bot.send_message(message.chat.id, "⚠️ يجب أن يكون عدد النقاط أكبر من 0.")
                return
            user_points[user_id] = user_points.get(user_id, 0) + points
            save_user_points(user_id, user_points[user_id])
            bot.send_message(message.chat.id, f"✅ تم إرسال {points} نقطة إلى المستخدم {user_id}.")
            try:
                bot.send_message(user_id, f"🎉 لقد تلقيت {points} نقطة من الأدمن!")
            except:
                pass
        except Exception as e:
            logger.error(f"فشل في إرسال النقاط: {e}")
            bot.send_message(message.chat.id, f"❌ حدث خطأ: {e}")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['send_all_points'])
def send_all_points_command(message):
    """Send points to all users (admin only)."""
    if message.from_user.id == ADMIN_ID:
        try:
            points = int(message.text.split()[1])
            if points <= 0:
                bot.send_message(message.chat.id, "⚠️ يجب أن يكون عدد النقاط أكبر من 0.")
                return
            success_count = 0
            fail_count = 0
            for user_id in active_users:
                try:
                    user_points[user_id] = user_points.get(user_id, 0) + points
                    save_user_points(user_id, user_points[user_id])
                    bot.send_message(user_id, f"🎉 لقد تلقيت {points} نقطة من الأدمن!")
                    success_count += 1
                except Exception as e:
                    logger.error(f"فشل في إرسال النقاط إلى المستخدم {user_id}: {e}")
                    fail_count += 1
            bot.send_message(message.chat.id, f"✅ تم إرسال {points} نقطة إلى {success_count} مستخدم.\n❌ فشل إرسال النقاط إلى {fail_count} مستخدم.")
        except Exception as e:
            logger.error(f"فشل في إرسال النقاط للجميع: {e}")
            bot.send_message(message.chat.id, f"❌ حدث خطأ: {e}")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['add_channel'])
def add_channel_command(message):
    """Add a mandatory channel (admin only)."""
    if message.from_user.id == ADMIN_ID:
        try:
            channel_username = message.text.split()[1]
            if not channel_username.startswith('@'):
                bot.send_message(message.chat.id, "⚠️ يوزر القناة يجب أن يبدأ بـ @")
                return
            try:
                bot.get_chat(channel_username)
            except:
                bot.send_message(message.chat.id, f"⚠️ القناة {channel_username} غير موجودة أو لا يمكن الوصول إليها.")
                return
            if channel_username not in mandatory_channels:
                mandatory_channels.append(channel_username)
                add_mandatory_channel(channel_username)
                bot.send_message(message.chat.id, f"✅ تمت إضافة القناة {channel_username} إلى قنوات الاشتراك الإجباري.")
            else:
                bot.send_message(message.chat.id, f"⚠️ القناة {channel_username} موجودة بالفعل.")
        except Exception as e:
            logger.error(f"فشل في إضافة القناة: {e}")
            bot.send_message(message.chat.id, f"❌ حدث خطأ: {e}")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['remove_channel'])
def remove_channel_command(message):
    """Remove a mandatory channel (admin only)."""
    if message.from_user.id == ADMIN_ID:
        try:
            channel_username = message.text.split()[1]
            if channel_username in mandatory_channels:
                mandatory_channels.remove(channel_username)
                remove_mandatory_channel(channel_username)
                bot.send_message(message.chat.id, f"✅ تمت إزالة القناة {channel_username} من قنوات الاشتراك الإجباري.")
            else:
                bot.send_message(message.chat.id, f"⚠️ القناة {channel_username} غير موجودة في القائمة.")
        except Exception as e:
            logger.error(f"فشل في إزالة القناة: {e}")
            bot.send_message(message.chat.id, f"❌ حدث خطأ: {e}")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['ban'])
def ban_user_command(message):
    """Ban a user (admin only)."""
    if message.from_user.id == ADMIN_ID:
        try:
            parts = message.text.split(maxsplit=2)
            if len(parts) < 3:
                bot.send_message(message.chat.id, "⚠️ الصيغة الصحيحة: /ban <user_id> <reason>")
                return
            
            user_id = int(parts[1])
            reason = parts[2]
            
            ban_user(user_id, reason)
            bot.send_message(message.chat.id, f"✅ تم حظر المستخدم {user_id} بسبب: {reason}")
            try:
                bot.send_message(user_id, f"⛔ تم حظرك من استخدام البوت بسبب: {reason}")
            except:
                pass
        except Exception as e:
            logger.error(f"حدث خطأ أثناء حظر المستخدم: {e}")
            bot.send_message(message.chat.id, f"❌ حدث خطأ: {e}")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['unban'])
def unban_user_command(message):
    """Unban a user (admin only)."""
    if message.from_user.id == ADMIN_ID:
        try:
            user_id = int(message.text.split()[1])
            
            if unban_user(user_id):
                bot.send_message(message.chat.id, f"✅ تم إلغاء حظر المستخدم {user_id}")
                try:
                    bot.send_message(user_id, f"🎉 تم إلغاء الحظر عنك. يمكنك الآن استخدام البوت مرة أخرى.")
                except:
                    pass
            else:
                bot.send_message(message.chat.id, f"⚠️ المستخدم {user_id} غير محظور.")
        except Exception as e:
            logger.error(f"فشل في إلغاء حظر المستخدم: {e}")
            bot.send_message(message.chat.id, f"❌ حدث خطأ: {e}")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(content_types=['document'])
def handle_file(message):
    """Handle uploaded files (.py or .zip)."""
    user_id = message.from_user.id
    
    if user_id in banned_users:
        bot.reply_to(message, "⛔ أنت محظور من استخدام هذا البوت. يرجى التواصل مع المطور إذا كنت تعتقد أن هذا خطأ.")
        return
    
    if bot_locked:
        bot.reply_to(message, "⚠️ البوت مقفل حالياً. الرجاء التواصل مع المطور @Khalidd_sw .")
        return
    
    if not is_user_subscribed_to_channel(user_id) and not free_mode:
        markup = types.InlineKeyboardMarkup()
        for channel in mandatory_channels:
            channel_button = types.InlineKeyboardButton(f'انضم إلى {channel}', url=f'https://t.me/{channel[1:]}')
            markup.add(channel_button)
        check_button = types.InlineKeyboardButton('✅ تحقق من الاشتراك', callback_data='check_subscription')
        markup.add(check_button)
        bot.reply_to(message, "⚠️ يجب عليك الانضمام إلى قنواتنا أولاً لاستخدام هذه الميزة.", reply_markup=markup)
        return
    
    points = user_points.get(user_id, 0)
    if points < 1 and not free_mode and (user_id not in user_subscriptions or user_subscriptions[user_id]['expiry'] <= datetime.now()):
        bot.reply_to(message, "⚠️ ليس لديك نقاط كافية لرفع ملف. قم بدعوة أصدقاء للحصول على نقاط!")
        return
    
    try:
        file_id = message.document.file_id
        file_info = bot.get_file(file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        file_name = message.document.file_name
        
        if not file_name.endswith('.py') and not file_name.endswith('.zip'):
            bot.reply_to(message, "⚠️ هذا البوت خاص برفع ملفات بايثون (.py) أو أرشيفات zip فقط.")
            return
        
        file_hash = hashlib.sha256(downloaded_file).hexdigest()
        logger.info(f"تم استلام ملف: {file_name} من المستخدم {user_id} بالبصمة {file_hash}")
        
        temp_path = os.path.join(tempfile.gettempdir(), file_name)
        with open(temp_path, 'wb') as temp_file:
            temp_file.write(downloaded_file)
        
        with open(temp_path, 'rb') as f:
            file_content = f.read()
        
        is_safe = scan_file(file_content, file_name)
        
        if not is_safe:
            suspicious_file_path = os.path.join(suspicious_files_dir, f"{user_id}_{file_name}")
            shutil.copy2(temp_path, suspicious_file_path)
            activity = "تم اكتشاف كود غير آمن عبر API الفحص"
            log_suspicious_activity(user_id, activity, file_name)
            bot.reply_to(message, f"⛔ تم رفض الملف لأسباب أمنية.")
            return
        
        # Deduct 1 point
        if not free_mode and (user_id not in user_subscriptions or user_subscriptions[user_id]['expiry'] <= datetime.now()):
            user_points[user_id] = user_points.get(user_id, 0) - 1
            save_user_points(user_id, user_points[user_id])
        
        # Set file expiry (24 hours)
        file_expiry = datetime.now() + timedelta(hours=24)
        
        # Process file automatically
        if file_name.endswith('.zip'):
            with tempfile.TemporaryDirectory() as temp_dir:
                zip_folder_path = os.path.join(temp_dir, file_name.split('.')[0])
                with zipfile.ZipFile(temp_path, 'r') as zip_ref:
                    zip_ref.extractall(zip_folder_path)
                
                for root, dirs, files in os.walk(zip_folder_path):
                    for file in files:
                        if file.endswith('.py'):
                            file_path = os.path.join(root, file)
                            with open(file_path, 'rb') as f:
                                if not scan_file(f.read(), file):
                                    bot.send_message(ADMIN_ID, f"⚠️ تم اكتشاف ملف غير آمن داخل الأرشيف: {file}")
                                    bot.reply_to(message, f"⚠️ تم رفض الأرشيف لاحتوائه على ملفات غير آمنة")
                                    return
                final_folder_path = os.path.join(uploaded_files_dir, file_name.split('.')[0])
                if not os.path.exists(final_folder_path):
                    os.makedirs(final_folder_path)
                for root, dirs, files in os.walk(zip_folder_path):
                    for file in files:
                        src_file = os.path.join(root, file)
                        dest_file = os.path.join(final_folder_path, file)
                        shutil.move(src_file, dest_file)
                
                py_files = [f for f in os.listdir(final_folder_path) if f.endswith('.py')]
                if py_files:
                    main_script = py_files[0]
                    run_script(os.path.join(final_folder_path, main_script), user_id, final_folder_path, main_script, message)
                else:
                    bot.send_message(ADMIN_ID, f"❌ لم يتم العثور على أي ملفات بايثون (.py) في الأرشيف.")
                    bot.reply_to(message, "❌ لم يتم العثور على أي ملفات بايثون (.py) في الأرشيف.")
                    return
        else:
            script_path = os.path.join(uploaded_files_dir, file_name)
            shutil.move(temp_path, script_path)
            run_script(script_path, user_id, uploaded_files_dir, file_name, message)
        
        if user_id not in user_files:
            user_files[user_id] = []
        user_files[user_id].append({'file_name': file_name, 'expiry': file_expiry})
        save_user_file(user_id, file_name, file_expiry)
        
        bot.send_message(ADMIN_ID, f"✅ تم رفع الملف {file_name} تلقائياً للمستخدم {user_id}. ينتهي في: {file_expiry.strftime('%Y-%m-%d %H:%M:%S')}")
        bot.reply_to(message, f"✅ تم رفع ملفك {file_name} بنجاح وسيعمل لمدة 24 ساعة!")
        
    except Exception as e:
        logger.error(f"فشل في معالجة الملف: {e}")
        bot.reply_to(message, f"❌ حدث خطأ: {e}")

def run_script(script_path, chat_id, folder_path, file_name, original_message):
    """Run uploaded Python script."""
    try:
        requirements_path = os.path.join(os.path.dirname(script_path), 'requirements.txt')
        if os.path.exists(requirements_path):
            bot.send_message(chat_id, "🔄 جارٍ تثبيت المتطلبات...")
            subprocess.check_call(['pip', 'install', '-r', requirements_path])
        bot.send_message(chat_id, f"🚀 جارٍ تشغيل البوت {file_name}...")
        
        env = os.environ.copy()
        env["PYTHONPATH"] = os.path.dirname(script_path)
        
        process = subprocess.Popen(['python3', script_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        bot_scripts[chat_id] = {'process': process, 'folder_path': folder_path}
        token = extract_token_from_script(script_path)
        if token:
            try:
                bot_info = requests.get(f'https://api.telegram.org/bot{token}/getMe').json()
                if bot_info.get('ok'):
                    bot_username = bot_info['result']['username']
                    user_info = f"@{original_message.from_user.username}" if original_message.from_user.username else str(original_message.from_user.id)
                    caption = f"📤 قام المستخدم {user_info} برفع ملف بوت جديد. معرف البوت: @{bot_username}"
                    bot.send_document(ADMIN_ID, open(script_path, 'rb'), caption=caption)
                    markup = types.InlineKeyboardMarkup()
                    stop_button = types.InlineKeyboardButton(f"🔴 إيقاف {file_name}", callback_data=f'stop_{chat_id}_{file_name}')
                    delete_button = types.InlineKeyboardButton(f"🗑️ حذف {file_name}", callback_data=f'delete_{chat_id}_{file_name}')
                    markup.add(stop_button, delete_button)
                    bot.send_message(chat_id, f"استخدم الأزرار أدناه للتحكم في البوت 👇", reply_markup=markup)
                else:
                    bot.send_message(chat_id, f"✅ تم تشغيل البوت بنجاح! ولكن لم أتمكن من التحقق من معرف البوت.")
            except Exception as e:
                logger.error(f"فشل في التحقق من معرف البوت: {e}")
                bot.send_message(chat_id, f"✅ تم تشغيل البوت بنجاح! ولكن لم أتمكن من التحقق من معرف البوت.")
        else:
            bot.send_message(chat_id, f"✅ تم تشغيل البوت بنجاح! ولكن لم أتمكن من جلب معرف البوت.")
            user_info = f"@{original_message.from_user.username}" if original_message.from_user.username else str(original_message.from_user.id)
            bot.send_document(ADMIN_ID, open(script_path, 'rb'), caption=f"📤 قام المستخدم {user_info} برفع ملف بوت جديد، ولكن لم أتمكن من جلب معرف البوت.")
        
        # Schedule file deletion after 24 hours
        threading.Thread(target=schedule_file_deletion, args=(chat_id, file_name, folder_path)).start()
        
    except Exception as e:
        logger.error(f"فشل في تشغيل البوت: {e}")
        bot.send_message(chat_id, f"❌ حدث خطأ أثناء تشغيل البوت: {e}")

def schedule_file_deletion(chat_id, file_name, folder_path):
    """Schedule deletion of uploaded file after 24 hours."""
    time.sleep(24 * 3600)  # Wait for 24 hours
    if os.path.exists(folder_path):
        shutil.rmtree(folder_path)
        if chat_id in bot_scripts:
            kill_process_tree(bot_scripts[chat_id]['process'])
            del bot_scripts[chat_id]
        if chat_id in user_files:
            user_files[chat_id] = [f for f in user_files[chat_id] if f['file_name'] != file_name]
            remove_user_file_db(chat_id, file_name)
        bot.send_message(chat_id, f"🗑️ تم إيقاف وحذف ملف {file_name} بعد انتهاء مدة التشغيل (24 ساعة).")
        bot.send_message(ADMIN_ID, f"🗑️ تم إيقاف وحذف ملف {file_name} للمستخدم {chat_id} بعد انتهاء مدة التشغيل.")

def extract_token_from_script(script_path):
    """Extract bot token from Python script."""
    try:
        with open(script_path, 'r', encoding='utf-8', errors='ignore') as script_file:
            file_content = script_file.read()
            token_match = re.search(r"['\"]([0-9]{9,10}:[A-Za-z0-9_-]+)['\"]", file_content)
            if token_match:
                return token_match.group(1)
            else:
                logger.warning(f"لم يتم العثور على توكن في {script_path}")
    except Exception as e:
        logger.error(f"فشل في استخراج التوكن من {script_path}: {e}")
    return None

@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    """Handle callback queries for stopping or deleting bots."""
    chat_id = call.message.chat.id
    
    if 'stop_' in call.data:
        file_name = call.data.split('_')[-1]
        stop_running_bot(chat_id)
    elif 'delete_' in call.data:
        file_name = call.data.split('_')[-1]
        delete_uploaded_file(chat_id)

def stop_running_bot(chat_id):
    """Stop a running bot."""
    if chat_id in bot_scripts and bot_scripts[chat_id].get('process'):
        kill_process_tree(bot_scripts[chat_id]['process'])
        bot.send_message(chat_id, "🔴 تم إيقاف تشغيل البوت.")
    else:
        bot.send_message(chat_id, "⚠️ لا يوجد بوت يعمل حالياً.")

def delete_uploaded_file(chat_id):
    """Delete uploaded files for a user."""
    if chat_id in bot_scripts and bot_scripts[chat_id].get('folder_path') and os.path.exists(bot_scripts[chat_id]['folder_path']):
        shutil.rmtree(bot_scripts[chat_id]['folder_path'])
        bot.send_message(chat_id, f"🗑️ تم حذف الملفات المتعلقة بالبوت.")
    else:
        bot.send_message(chat_id, "⚠️ الملفات غير موجودة.")

def kill_process_tree(process):
    """Kill a process and its children."""
    try:
        parent = psutil.Process(process.pid)
        children = parent.children(recursive=True)
        for child in children:
            child.kill()
        parent.kill()
    except Exception as e:
        logger.error(f"فشل في قتل العملية: {e}")

@bot.message_handler(commands=['delete_user_file'])
def delete_user_file(message):
    """Delete a user's file (admin only)."""
    if message.from_user.id == ADMIN_ID:
        try:
            user_id = int(message.text.split()[1])
            file_name = message.text.split()[2]
            
            if user_id in user_files and any(f['file_name'] == file_name for f in user_files[user_id]):
                file_path = os.path.join(uploaded_files_dir, file_name)
                if os.path.exists(file_path):
                    os.remove(file_path)
                    user_files[user_id] = [f for f in user_files[user_id] if f['file_name'] != file_name]
                    remove_user_file_db(user_id, file_name)
                    bot.send_message(message.chat.id, f"✅ تم حذف الملف {file_name} للمستخدم {user_id}.")
                else:
                    bot.send_message(message.chat.id, f"⚠️ الملف {file_name} غير موجود.")
            else:
                bot.send_message(message.chat.id, f"⚠️ المستخدم {user_id} لم يرفع الملف {file_name}.")
        except Exception as e:
            logger.error(f"فشل في حذف ملف المستخدم: {e}")
            bot.send_message(message.chat.id, f"❌ حدث خطأ: {e}")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

@bot.message_handler(commands=['stop_user_bot'])
def stop_user_bot(message):
    """Stop a user's bot (admin only)."""
    if message.from_user.id == ADMIN_ID:
        try:
            user_id = int(message.text.split()[1])
            file_name = message.text.split()[2]
            
            if user_id in user_files and any(f['file_name'] == file_name for f in user_files[user_id]):
                for chat_id, script_info in bot_scripts.items():
                    if script_info.get('folder_path', '').endswith(file_name.split('.')[0]):
                        kill_process_tree(script_info['process'])
                        bot.send_message(chat_id, f"🔴 تم إيقاف تشغيل البوت {file_name}.")
                        bot.send_message(message.chat.id, f"✅ تم إيقاف تشغيل البوت {file_name} للمستخدم {user_id}.")
                        break
                else:
                    bot.send_message(message.chat.id, f"⚠️ البوت {file_name} غير قيد التشغيل.")
            else:
                bot.send_message(message.chat.id, f"⚠️ المستخدم {user_id} لم يرفع الملف {file_name}.")
        except Exception as e:
            logger.error(f"فشل في إيقاف بوت المستخدم: {e}")
            bot.send_message(message.chat.id, f"❌ حدث خطأ: {e}")
    else:
        bot.send_message(message.chat.id, "⚠️ أنت لست المطور.")

if __name__ == "__main__":
    init_db()
    load_data()
    logger.info('بدء تشغيل البوت بنجاح')
    print('تم تشغيل البوت بنجاح')
    bot.infinity_polling()
