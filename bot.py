#!/usr/bin/env python3
import sys
import os
import subprocess
import re
import time
import random
import threading
import atexit
from typing import Optional, Dict, List

# ===================== AUTO INSTALL =====================
def install(package):
    subprocess.check_call([sys.executable, "-m", "pip", "install", package, "-q"])

try:
    import telebot
    from telebot import types
except:
    install("pyTelegramBotAPI")
    import telebot
    from telebot import types

try:
    import yt_dlp
except:
    install("yt-dlp")
    import yt_dlp

try:
    import requests
except:
    install("requests")
    import requests

# ===================== CONFIG =====================
TOKEN = os.getenv("BOT_TOKEN", "7895307501:AAEevhK1LpGs15kgljwXVU_fjWnzITIDZl4")
DOWNLOAD_DIR = "dl"
MAX_FILE_SIZE = 50 * 1024 * 1024

os.makedirs(DOWNLOAD_DIR, exist_ok=True)

PLATFORMS = ['youtube', 'youtu.be', 'instagram', 'tiktok', 'twitter', 'x.com', 'facebook', 'vimeo', 'soundcloud']

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36',
]

# ===================== HELPERS =====================
def clean_name(name):
    if not name:
        return "media"
    return re.sub(r'[\\/*?:"<>|]', "", name)[:60] or "media"

def format_size(b):
    if b < 1024*1024:
        return f"{b/1024:.1f} KB"
    return f"{b/(1024*1024):.1f} MB"

def format_duration(s):
    if not s:
        return "00:00"
    s = int(s)
    m, sec = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"

def is_url(text):
    return text and any(p in text.lower() for p in PLATFORMS)

def uid():
    return f"{int(time.time())}_{random.randint(10000,99999)}"

def delete_file(path):
    try:
        if path and os.path.exists(path):
            os.remove(path)
            print(f"🗑️ Deleted: {os.path.basename(path)}")
    except:
        pass

def cleanup(pattern):
    try:
        for f in os.listdir(DOWNLOAD_DIR):
            if pattern in f:
                delete_file(os.path.join(DOWNLOAD_DIR, f))
    except:
        pass

def find_file(prefix, exts):
    for ext in exts:
        path = os.path.join(DOWNLOAD_DIR, f"{prefix}{ext}")
        if os.path.exists(path):
            return path
    try:
        for f in os.listdir(DOWNLOAD_DIR):
            if f.startswith(prefix):
                return os.path.join(DOWNLOAD_DIR, f)
    except:
        pass
    return None

# ===================== DOWNLOADER =====================
def get_opts(fid, audio=True, quality="320"):
    opts = {
        'quiet': True,
        'no_warnings': True,
        'geo_bypass': True,
        'nocheckcertificate': True,
        'prefer_ffmpeg': True,
        'proxy': '',
        'socket_timeout': 60,
        'retries': 10,
        'outtmpl': f'{DOWNLOAD_DIR}/{fid}.%(ext)s',
        'http_headers': {'User-Agent': random.choice(USER_AGENTS)},
    }
    
    if audio:
        opts['format'] = 'bestaudio/best'
        opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': quality,
        }]
    else:
        opts['format'] = f'bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best'
        opts['merge_output_format'] = 'mp4'
    
    return opts

def try_download(url, opts):
    clients = [['android'], ['ios'], ['web'], ['tv_embedded']]
    
    for client in clients:
        try:
            o = opts.copy()
            o['extractor_args'] = {'youtube': {'player_client': client}}
            with yt_dlp.YoutubeDL(o) as ydl:
                return ydl.extract_info(url, download=True)
        except:
            continue
    
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(url, download=True)

# ===================== BOT =====================
bot = telebot.TeleBot(TOKEN)
user_urls = {}

@bot.message_handler(commands=['start'])
def start(m):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("🎵 Audio", "🎬 Video")
    markup.row("❓ Yordam")
    
    bot.send_message(m.chat.id, """
🎧 *YouTube Downloader Bot*

📥 YouTube, Instagram, TikTok va boshqalardan yuklang!

📤 *Link yuboring!*
    """, parse_mode="Markdown", reply_markup=markup)

@bot.message_handler(commands=['help'])
def help_cmd(m):
    bot.send_message(m.chat.id, "📖 Link yuboring va format tanlang!", parse_mode="Markdown")

@bot.message_handler(func=lambda m: m.text == "❓ Yordam")
def help_btn(m):
    help_cmd(m)

@bot.message_handler(func=lambda m: m.text and is_url(m.text))
def url_handler(m):
    user_urls[m.chat.id] = m.text.strip()
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🎵 MP3 320kbps", callback_data="a_320"),
        types.InlineKeyboardButton("🎵 MP3 128kbps", callback_data="a_128"),
    )
    markup.add(
        types.InlineKeyboardButton("🎬 Video 720p", callback_data="v_720"),
        types.InlineKeyboardButton("🎬 Video 480p", callback_data="v_480"),
    )
    markup.add(
        types.InlineKeyboardButton("🎬 Video 360p", callback_data="v_360"),
    )
    
    bot.send_message(m.chat.id, "📥 *Format tanlang:*", parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda c: True)
def callback(c):
    chat_id = c.message.chat.id
    msg_id = c.message.id
    data = c.data
    
    url = user_urls.get(chat_id)
    if not url:
        bot.answer_callback_query(c.id, "❌ Link topilmadi!")
        return
    
    bot.answer_callback_query(c.id, "⏳ Yuklanmoqda...")
    
    if data.startswith("a_"):
        download_audio(url, data.split("_")[1], chat_id, msg_id)
    elif data.startswith("v_"):
        download_video(url, data.split("_")[1], chat_id, msg_id)

def download_audio(url, quality, chat_id, msg_id):
    fid = uid()
    files = []
    
    try:
        bot.edit_message_text("⏳ Yuklanmoqda...", chat_id, msg_id)
        
        opts = get_opts(fid, audio=True, quality=quality)
        info = try_download(url, opts)
        
        mp3 = find_file(fid, ['.mp3', '.m4a', '.webm', '.opus'])
        if not mp3:
            raise Exception("Fayl topilmadi!")
        
        files.append(mp3)
        size = os.path.getsize(mp3)
        
        if size > MAX_FILE_SIZE:
            raise Exception(f"Fayl katta: {format_size(size)}")
        
        title = clean_name(info.get('title', 'Audio'))
        duration = info.get('duration', 0)
        uploader = info.get('uploader', 'YouTube')
        
        bot.edit_message_text("📤 Yuborilmoqda...", chat_id, msg_id)
        
        # Thumbnail
        thumb = None
        try:
            thumb_url = info.get('thumbnail')
            if thumb_url:
                tp = f"{DOWNLOAD_DIR}/{fid}_thumb.jpg"
                r = requests.get(thumb_url, timeout=10)
                if r.status_code == 200:
                    with open(tp, 'wb') as f:
                        f.write(r.content)
                    files.append(tp)
                    thumb = open(tp, 'rb')
        except:
            pass
        
        with open(mp3, 'rb') as audio:
            bot.send_audio(
                chat_id, audio,
                title=title,
                performer=uploader,
                duration=duration,
                thumb=thumb,
                caption=f"🎵 *{title}*\n📏 {format_size(size)} • {quality}kbps",
                parse_mode="Markdown"
            )
        
        if thumb:
            thumb.close()
        
        bot.delete_message(chat_id, msg_id)
        
    except Exception as e:
        try:
            bot.edit_message_text(f"❌ Xato: {str(e)[:100]}", chat_id, msg_id)
        except:
            pass
    finally:
        for f in files:
            delete_file(f)
        cleanup(fid)

def download_video(url, quality, chat_id, msg_id):
    fid = uid()
    files = []
    
    try:
        bot.edit_message_text("⏳ Video yuklanmoqda...", chat_id, msg_id)
        
        opts = get_opts(fid, audio=False, quality=quality)
        info = try_download(url, opts)
        
        video = find_file(fid, ['.mp4', '.mkv', '.webm'])
        if not video:
            raise Exception("Video topilmadi!")
        
        files.append(video)
        size = os.path.getsize(video)
        
        if size > MAX_FILE_SIZE:
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("🎵 Audio yukla", callback_data="a_320"))
            bot.edit_message_text(
                f"❌ *Video katta!*\n📏 {format_size(size)}\n\n💡 Audio tanlang!",
                chat_id, msg_id, parse_mode="Markdown", reply_markup=markup
            )
            for f in files:
                delete_file(f)
            cleanup(fid)
            return
        
        title = clean_name(info.get('title', 'Video'))
        duration = info.get('duration', 0)
        
        bot.edit_message_text("📤 Yuborilmoqda...", chat_id, msg_id)
        
        with open(video, 'rb') as v:
            bot.send_video(
                chat_id, v,
                caption=f"🎬 *{title}*\n📏 {format_size(size)} • {quality}p",
                parse_mode="Markdown",
                supports_streaming=True,
                duration=duration
            )
        
        bot.delete_message(chat_id, msg_id)
        
    except Exception as e:
        try:
            bot.edit_message_text(f"❌ Xato: {str(e)[:100]}", chat_id, msg_id)
        except:
            pass
    finally:
        for f in files:
            delete_file(f)
        cleanup(fid)

@bot.message_handler(func=lambda m: True)
def other(m):
    bot.reply_to(m, "❌ Link tanilmadi!\n\nYouTube, Instagram, TikTok link yuboring.")

# ===================== MAIN =====================
def cleanup_all():
    try:
        for f in os.listdir(DOWNLOAD_DIR):
            os.remove(os.path.join(DOWNLOAD_DIR, f))
    except:
        pass

atexit.register(cleanup_all)

print("🟢 BOT ISHLAYAPTI!")

while True:
    try:
        bot.infinity_polling(skip_pending=True, timeout=60)
    except KeyboardInterrupt:
        break
    except Exception as e:
        print(f"❌ {e}")
        time.sleep(5)