import requests
from bs4 import BeautifulSoup
import time
import asyncio
import threading
import logging
import re
from telegram import Bot
from datetime import datetime
import os
import sys

# ======== إعدادات البوت ========
BOT_TOKEN = "8314144691:AAHybBBdbajRZzkttxi-Jpd7r0SBp2umF_M"
CHAT_ID = "1544276011"
bot = Bot(token=BOT_TOKEN)

# ======== إعدادات السجلات ========
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')

# ======== نظام الإبقاء على البوت نشطاً ========
def keep_alive():
    while True:
        time.sleep(300)
        logging.info("🔄 إشارة حياة - البوت لا يزال يعمل")

threading.Thread(target=keep_alive, daemon=True).start()

# ======== نظام إعادة التشغيل التلقائي ========
def restart_on_failure(func):
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logging.error(f"❌ خطأ: {e} - إعادة المحاولة بعد 10 ثوانٍ")
            time.sleep(10)
            return wrapper(*args, **kwargs)
    return wrapper

# ======== استخراج الصور من المقال ========
def extract_image(soup, url):
    og_image = soup.find('meta', property='og:image')
    if og_image and og_image.get('content'):
        return og_image.get('content')
    
    twitter_image = soup.find('meta', attrs={'name': 'twitter:image'})
    if twitter_image and twitter_image.get('content'):
        return twitter_image.get('content')
    
    first_img = soup.find('img')
    if first_img and first_img.get('src'):
        img_url = first_img.get('src')
        if not img_url.startswith('http'):
            base_url = '/'.join(url.split('/')[:3])
            img_url = base_url + img_url if img_url.startswith('/') else base_url + '/' + img_url
        return img_url
    
    return None

# ======== المصدر 1: SolanaFloor ========
@restart_on_failure
def get_solanafloor():
    url = "https://solanafloor.com/news"
    try:
        r = requests.get(url, timeout=15, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        soup = BeautifulSoup(r.text, "html.parser")
        articles = soup.find_all("a", class_="news-title")[:3]
        if not articles:
            return []
        
        news_list = []
        for a in articles:
            title = a.text.strip()
            link = a.get('href')
            if not title or not link:
                continue
            
            news_list.append({
                'source': 'SolanaFloor',
                'title': title,
                'link': link,
                'emoji': '🔹'
            })
        
        return news_list
    except Exception as e:
        logging.error(f"خطأ في SolanaFloor: {e}")
        return []

# ======== المصدر 2: CoinDesk ========
@restart_on_failure
def get_coindesk():
    url = "https://www.coindesk.com/tag/solana/"
    try:
        r = requests.get(url, timeout=15, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        soup = BeautifulSoup(r.text, "html.parser")
        items = soup.find_all("a", class_="card__title-link")[:3]
        if not items:
            return []
        
        news_list = []
        for a in items:
            title = a.text.strip()
            link = a.get('href')
            if not title or not link:
                continue
            if not link.startswith('http'):
                link = 'https://coindesk.com' + link
            
            news_list.append({
                'source': 'CoinDesk',
                'title': title,
                'link': link,
                'emoji': '🔸'
            })
        
        return news_list
    except Exception as e:
        logging.error(f"خطأ في CoinDesk: {e}")
        return []

# ======== المصدر 3: Solana Compass ========
@restart_on_failure
def get_solana_compass():
    url = "https://solanacompass.com/"
    try:
        r = requests.get(url, timeout=15, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        soup = BeautifulSoup(r.text, "html.parser")
        
        articles = soup.find_all('article')[:3]
        if not articles:
            articles = soup.find_all('a', href=re.compile(r'/posts/'))[:3]
        
        if not articles:
            return []
        
        news_list = []
        for article in articles:
            if article.name == 'article':
                title_elem = article.find('h2') or article.find('h3') or article.find('a')
                if not title_elem:
                    continue
                title = title_elem.text.strip()
                link_elem = article.find('a')
                link = link_elem.get('href') if link_elem else None
            else:
                title = article.text.strip()
                link = article.get('href')
            
            if not title or not link:
                continue
            
            if not link.startswith('http'):
                link = 'https://solanacompass.com' + link if link.startswith('/') else 'https://solanacompass.com/' + link
            
            news_list.append({
                'source': 'Solana Compass',
                'title': title,
                'link': link,
                'emoji': '🟢'
            })
        
        return news_list
    except Exception as e:
        logging.error(f"خطأ في Solana Compass: {e}")
        return []

# ======== جمع الأخبار وتنسيقها كقناة ========
def get_all_news():
    all_news = []
    all_news.extend(get_solanafloor())
    all_news.extend(get_coindesk())
    all_news.extend(get_solana_compass())
    
    # إزالة التكرارات
    seen_titles = set()
    unique_news = []
    for news in all_news:
        if news['title'] not in seen_titles:
            seen_titles.add(news['title'])
            unique_news.append(news)
    
    return unique_news[:9]

def format_as_channel(news_list):
    """تنسيق الأخبار كقناة إخبارية متكاملة"""
    if not news_list:
        return "⚠️ *لا توجد أخبار جديدة* ⚠️\n\nسيتم التحديث قريباً..."
    
    # رأس القناة
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M')
    channel_header = f"""📰 *قناة أخبار سولانا* 📰
━━━━━━━━━━━━━━━━━━━
🕒 {current_time}
📊 عدد الأخبار: {len(news_list)}
━━━━━━━━━━━━━━━━━━━

"""
    
    # تجميع الأخبار
    channel_body = ""
    for i, news in enumerate(news_list, 1):
        channel_body += f"""*{i}. {news['emoji']} {news['source']}*
{news['title']}
🔗 [اقرأ المزيد]({news['link']})

"""
    
    # تذييل القناة
    channel_footer = f"""━━━━━━━━━━━━━━━━━━━
🔄 *تحديث تلقائي كل ساعة*
📱 *شارك القناة مع أصدقائك*"""
    
    return channel_header + channel_body + channel_footer

# ======== إرسال القناة للتيليغرام ========
async def send_channel():
    """إرسال القناة الإخبارية كرسالة واحدة منسقة"""
    news_list = get_all_news()
    channel_message = format_as_channel(news_list)
    
    try:
        await bot.send_message(
            chat_id=CHAT_ID,
            text=channel_message,
            parse_mode='Markdown',
            disable_web_page_preview=True
        )
        logging.info(f"✅ تم إرسال القناة بـ {len(news_list)} أخبار")
        return len(news_list)
    except Exception as e:
        logging.error(f"❌ فشل إرسال القناة: {e}")
        # محاولة إرسال نسخة مبسطة بدون ماركداون
        try:
            await bot.send_message(
                chat_id=CHAT_ID,
                text=channel_message.replace('*', '').replace('_', ''),
                disable_web_page_preview=True
            )
        except:
            logging.error("❌ فشل إرسال حتى النسخة المبسطة")
        return 0

# ======== جدولة التشغيل ========
last_run = 0

async def scheduler():
    global last_run
    while True:
        current_time = time.time()
        
        if current_time - last_run >= 3600:  # كل ساعة
            logging.info("🚀 بدء إنشاء القناة الإخبارية...")
            await send_channel()
            last_run = current_time
        else:
            remaining = int(3600 - (current_time - last_run))
            logging.info(f"⏳ انتظار {remaining} ثانية حتى التحديث التالي")
        
        await asyncio.sleep(300)  # 5 دقائق

# ======== تشغيل البوت ========
if __name__ == "__main__":
    logging.info("🤖 بدء تشغيل بوت قناة أخبار سولانا...")
    try:
        asyncio.run(scheduler())
    except KeyboardInterrupt:
        logging.info("🛑 تم إيقاف البوت يدوياً")
    except Exception as e:
        logging.error(f"💥 خطأ فادح: {e}")
        time.sleep(30)
        os.execv(sys.executable, ['python'] + sys.argv)