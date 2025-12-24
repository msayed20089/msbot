import asyncio
import logging
import random
import json
from datetime import datetime, timedelta
from telegram import Bot, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from telegram.constants import ParseMode

# ===== اعداد السجل =====
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)

class QuotexMultiBot:
    def __init__(self, token, admin_id):
        self.token = token
        self.admin_id = admin_id
        self.active_channels = []
        self.is_publishing = True
        self.pairs = [
            "USD/BRL", "USD/COP", "USD/TRY", "USD/ARS",
            "USD/DZD", "USD/IDR", "USD/BDT", "USD/MXN",
            "USD/NGN", "USD/PKR", "USD/INR", "USD/PHP"
        ]
        
        # تحميل القنوات المحفوظة
        self.load_channels()
        
        # انشاء التطبيق
        self.app = Application.builder().token(self.token).build()
        
        # اضافة الاوامر
        self.app.add_handler(CommandHandler("start", self.start_command))
        self.app.add_handler(CommandHandler("add_channel", self.add_channel_command))
        self.app.add_handler(CommandHandler("list_channels", self.list_channels_command))
        self.app.add_handler(CommandHandler("stop_publishing", self.stop_publishing_command))
        self.app.add_handler(CommandHandler("start_publishing", self.start_publishing_command))
        self.app.add_handler(CommandHandler("send_to_all", self.send_to_all_command))
        self.app.add_handler(CommandHandler("send_to_channel", self.send_to_channel_command))
        
        # اضافة معالج للضغط على الازرار
        self.app.add_handler(CallbackQueryHandler(self.button_callback))
        
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
    
    def load_channels(self):
        """تحميل القنوات من ملف"""
        try:
            with open("channels.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                self.active_channels = data.get("channels", [])
                logger.info(f"✅ تم تحميل {len(self.active_channels)} قناة")
        except FileNotFoundError:
            self.active_channels = []
    
    def save_channels(self):
        """حفظ القنوات إلى ملف"""
        with open("channels.json", "w", encoding="utf-8") as f:
            json.dump({"channels": self.active_channels}, f, ensure_ascii=False, indent=2)
    
    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """معالجة الضغط على الازرار"""
        query = update.callback_query
        await query.answer()  # اغلاق حالة التحميل
        
        user_id = query.from_user.id
        callback_data = query.data
        
        logger.info(f"🔘 زر مضغوط: {callback_data} من المستخدم {user_id}")
        
        if str(user_id) == str(self.admin_id):
            # ازرار الادمن
            if callback_data == "manage_channels":
                await self.list_channels_callback(query)
            elif callback_data == "stop_pub":
                self.is_publishing = False
                await query.edit_message_text("⏸ * تم ايقاف النشر في جميع القنوات")
                logger.info("⏸ تم ايقاف النشر عبر الزر")
            elif callback_data == "start_pub":
                self.is_publishing = True
                await query.edit_message_text("▶️ * تم تشغيل النشر في جميع القنوات")
                logger.info("▶️ تم تشغيل النشر عبر الزر")
            elif callback_data == "send_msg":
                await query.edit_message_text(
                    "📝 * ارسال رسالة:\n\n"
                    "استخدم احد الاوامر:\n"
                    "* /send_to_all رسالتك - نشر للجميع\n"
                    "* /send_to_channel @username الرسالة - نشر لقناة محددة"
                )
        else:
            # ازرار المستخدمين العاديين
            if callback_data == "add_my_channel":
                await query.edit_message_text(
                    "➕ * اضافة قناتك للنشر المجاني:\n\n"
                    "* الشروط المطلوبة:\n"
                    "1. قناتك يجب ان تكون عامة (Public)\n"
                    "2. ارفع البوت كادمن في القناه\n"
                    "3. اعط البوت صلاحية النشر\n\n"
                    "📨 * ارسل رابط قناتك الان:\n"
                    "مثل: @اسم_قناتك\n"
                    "او: https://t.me/اسم_قناتك"
                )
    
    async def list_channels_callback(self, query):
        """عرض القنوات عند الضغط على الزر"""
        if not self.active_channels:
            await query.edit_message_text("📭 * لا توجد قنوات مضافة بعد")
            return
        
        channels_text = "📊 * القنوات النشطة:\n\n"
        for i, channel in enumerate(self.active_channels, 1):
            channels_text += (
                f"{i}. {channel['title']}\n"
                f"   👤 @{channel['username']}\n"
                f"   🆔 {channel['id']}\n"
                f"   📅 {channel['added_date']}\n\n"
            )
        
        channels_text += f"📈 * اجمالي القنوات: {len(self.active_channels)}"
        await query.edit_message_text(channels_text, parse_mode=ParseMode.HTML)
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """الرد على امر /start"""
        user_id = update.effective_user.id
        
        if str(user_id) == str(self.admin_id):
            # رسالة للادمن
            keyboard = [
                [InlineKeyboardButton("📊 ادارة القنوات", callback_data="manage_channels")],
                [InlineKeyboardButton("⏸ ايقاف النشر", callback_data="stop_pub")],
                [InlineKeyboardButton("▶️ تشغيل النشر", callback_data="start_pub")],
                [InlineKeyboardButton("📝 نشر رسالة", callback_data="send_msg")],
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(
                "👑 * مرحبا بك يا ادمن!\n\n"
                "استخدم الازرار ادناه لادارة البوت:",
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML
            )
        else:
            # رسالة للمستخدم العادي
            keyboard = [
                [InlineKeyboardButton("➕ اضف قناتك للنشر المجاني", callback_data="add_my_channel")],
                [InlineKeyboardButton("📚 شرح التشغيل", url="https://t.me/Kingelg0ld/3802")],
                [InlineKeyboardButton("🤖 تفعيل البوت في قناتك", url="https://t.me/Quotexsignal1probot?start=start")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(
                "🎉 * مرحبا بك في بوت Quotex للاشارات المجانية!\n\n"
                "✨ * مميزات البوت:\n"
                "• نشر اشارات تداول تلقائية\n"
                "• مجاني بالكامل\n"
                "• دعم 12 زوج عملات\n"
                "• اشارات كل دقيقة\n\n"
                "🔧 * كيفية الاستفادة:\n"
                "1. اضف البوت كادمن في قناتك\n"
                "2. ارسل رابط قناتك للبوت\n"
                "3. ابدأ بتلقي الاشارات المجانية!\n\n"
                "👇 * اختر من الازرار ادناه:",
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML
            )
    
    async def add_channel_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """اضافة قناة جديدة"""
        user_id = update.effective_user.id
        
        if str(user_id) != str(self.admin_id):
            await update.message.reply_text("❌ هذا الامر متاح للادمن فقط!")
            return
        
        if context.args:
            channel_link = context.args[0]
            await self.add_channel(update, channel_link)
        else:
            await update.message.reply_text(
                "📝 * كيفية اضافة قناة:\n"
                "1. ارفع البوت كادمن في القناة\n"
                "2. ارسل رابط القناة كالتالي:\n"
                "`/add_channel @channel_username`\n"
                "او\n"
                "`/add_channel https://t.me/channel_username`"
            )
    
    async def add_channel(self, update: Update, channel_link: str):
        """معالجة اضافة القناة"""
        try:
            # تنظيف الرابط واستخراج المعرف
            if "https://t.me/" in channel_link:
                channel_username = channel_link.split("https://t.me/")[-1].replace("@", "")
            else:
                channel_username = channel_link.replace("@", "")
            
            # ازالة اي مسافات
            channel_username = channel_username.strip()
            
            # الحصول على معلومات القناة
            bot = Bot(token=self.token)
            
            # تحديد معرف القناة
            if channel_username.startswith("-100"):
                chat_id = channel_username
                chat = await bot.get_chat(chat_id)
            else:
                chat = await bot.get_chat(f"@{channel_username}")
            
            # التحقق من ان البوت ادمن
            admins = await chat.get_administrators()
            bot_admin = False
            bot_user = await bot.get_me()
            
            for admin in admins:
                if admin.user.id == bot_user.id:
                    # التحقق من الصلاحيات
                    if hasattr(admin, 'can_post_messages'):
                        if admin.can_post_messages:
                            bot_admin = True
                    elif admin.status == "administrator":
                        bot_admin = True
                    break
            
            if not bot_admin:
                await update.message.reply_text(
                    "❌ * البوت ليس ادمن في القناة!\n\n"
                    "⚠️ * يجب ان يكون البوت:\n"
                    "• ادمن كامل في القناة\n"
                    "• لديه صلاحية النشر (Post Messages)\n"
                    "• لديه صلاحية تحرير الرسائل\n\n"
                    "🔧 * خطوات الحل:\n"
                    "1. ارفع البوت كادمن\n"
                    "2. اعطه جميع الصلاحيات\n"
                    "3. حاول مرة اخرى"
                )
                return
            
            # اضافة القناة للقائمة
            channel_data = {
                "id": chat.id,
                "username": channel_username,
                "title": chat.title,
                "added_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            
            # التحقق من عدم تكرار القناة
            if not any(c["id"] == chat.id for c in self.active_channels):
                self.active_channels.append(channel_data)
                self.save_channels()
                
                await update.message.reply_text(
                    f"✅ * تمت اضافة القناة بنجاح!\n\n"
                    f"📢 * اسم القناة: {chat.title}\n"
                    f"🆔 * المعرف: {chat.id}\n"
                    f"👤 * اليوزر: @{channel_username}\n"
                    f"📅 * تاريخ الاضافة: {channel_data['added_date']}\n\n"
                    "🚀 * بدأ البوت بنشر الاشارات في القناة!",
                    parse_mode=ParseMode.HTML
                )
                
                # ارسال رسالة بدء التشغيل للقناة
                await self.send_welcome_message(chat.id)
                
                logger.info(f"✅ تمت اضافة قناة جديدة: {chat.title} ({chat.id})")
            else:
                await update.message.reply_text("⚠️ هذه القناة مضافة مسبقا!")
                
        except Exception as e:
            logger.error(f"❌ خطأ في اضافة القناة: {e}")
            await update.message.reply_text(f"❌ * خطأ في اضافة القناة:\n\n{str(e)}")
    
    async def send_welcome_message(self, channel_id):
        """ارسال رسالة ترحيبية للقناة"""
        try:
            bot = Bot(token=self.token)
            await bot.send_message(
                chat_id=channel_id,
                text="🤖 * بدأ البوت بنشر اشارات Quotex المجانية!\n\n"
                     "📊 * سيتم نشر اشارات تداول كل دقيقة:\n"
                     "• 12 زوج عملات مختلف\n"
                     "• اشارات شراء/بيع \n"
                     "• مدة الصفقة: 30 ثانية\n\n"
                     "⏰ * وقت الدخول: بداية كل دقيقة\n"
                     "✅ * النشر تلقائي ومجاني بالكامل",
                parse_mode=ParseMode.HTML
            )
        except Exception as e:
            logger.error(f"❌ خطأ في ارسال رسالة الترحيب: {e}")
    
    async def list_channels_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """عرض القنوات النشطة"""
        user_id = update.effective_user.id
        
        if str(user_id) != str(self.admin_id):
            await update.message.reply_text("❌ هذا الامر متاح للادمن فقط!")
            return
        
        if not self.active_channels:
            await update.message.reply_text("📭 * لا توجد قنوات مضافة بعد")
            return
        
        channels_text = "📊 * القنوات النشطة:\n\n"
        for i, channel in enumerate(self.active_channels, 1):
            channels_text += (
                f"{i}. {channel['title']}\n"
                f"   👤 @{channel['username']}\n"
                f"   🆔 {channel['id']}\n"
                f"   📅 {channel['added_date']}\n\n"
            )
        
        channels_text += f"📈 * اجمالي القنوات: {len(self.active_channels)}"
        
        await update.message.reply_text(channels_text, parse_mode=ParseMode.HTML)
    
    async def stop_publishing_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """ايقاف النشر في جميع القنوات"""
        user_id = update.effective_user.id
        
        if str(user_id) != str(self.admin_id):
            await update.message.reply_text("❌ هذا الامر متاح للادمن فقط!")
            return
        
        self.is_publishing = False
        await update.message.reply_text("⏸ * تم ايقاف النشر في جميع القنوات")
        logger.info("⏸ تم ايقاف النشر")
    
    async def start_publishing_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """بدء النشر في جميع القنوات"""
        user_id = update.effective_user.id
        
        if str(user_id) != str(self.admin_id):
            await update.message.reply_text("❌ هذا الامر متاح للادمن فقط!")
            return
        
        self.is_publishing = True
        await update.message.reply_text("▶️ * تم تشغيل النشر في جميع القنوات")
        logger.info("▶️ تم تشغيل النشر")
    
    async def send_to_all_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """نشر رسالة لجميع القنوات"""
        user_id = update.effective_user.id
        
        if str(user_id) != str(self.admin_id):
            await update.message.reply_text("❌ هذا الامر متاح للادمن فقط!")
            return
        
        if not context.args:
            await update.message.reply_text(
                "📝 * كيفية النشر للجميع:\n"
                "`/send_to_all رسالتك هنا`"
            )
            return
        
        message = " ".join(context.args)
        sent_count = 0
        
        for channel in self.active_channels:
            try:
                await self.send_custom_message(channel["id"], message)
                sent_count += 1
                await asyncio.sleep(0.5)  # تجنب القيود
            except Exception as e:
                logger.error(f"❌ خطأ في النشر للقناة {channel['title']}: {e}")
        
        await update.message.reply_text(f"✅ * تم النشر لـ {sent_count} من اصل {len(self.active_channels)} قناة")
    
    async def send_to_channel_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """نشر رسالة لقناة محددة"""
        user_id = update.effective_user.id
        
        if str(user_id) != str(self.admin_id):
            await update.message.reply_text("❌ هذا الامر متاح للادمن فقط!")
            return
        
        if len(context.args) < 2:
            await update.message.reply_text(
                "📝 * كيفية النشر لقناة محددة:\n"
                "`/send_to_channel @username الرسالة`\n"
                "او\n"
                "`/send_to_channel id القناة الرسالة`"
            )
            return
        
        channel_id = context.args[0]
        message = " ".join(context.args[1:])
        
        try:
            # تحويل channel_id إلى عدد صحيح ان امكن
            if channel_id.startswith("-100"):
                channel_id_int = int(channel_id)
            else:
                channel_id_int = channel_id
            
            await self.send_custom_message(channel_id_int, message)
            await update.message.reply_text("✅ * تم النشر للقناة بنجاح")
        except Exception as e:
            logger.error(f"❌ خطأ في النشر للقناة: {e}")
            await update.message.reply_text(f"❌ * خطأ في النشر: {str(e)}")
    
    async def send_custom_message(self, channel_id, message):
        """ارسال رسالة مخصصة"""
        try:
            bot = Bot(token=self.token)
            await bot.send_message(
                chat_id=channel_id,
                text=message,
                parse_mode=ParseMode.HTML
            )
        except Exception as e:
            raise e
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """معالجة الرسائل النصية"""
        user_id = update.effective_user.id
        message_text = update.message.text
        
        # اذا كان المستخدم ليس ادمن، يعامل كطلب اضافة قناة
        if str(user_id) != str(self.admin_id):
            # التحقق اذا كان الرابط يحتوي على قناة
            if "t.me/" in message_text or message_text.startswith("@"):
                await update.message.reply_text(
                    "⏳ * جاري التحقق من القناة...\n\n"
                    "⚠️ * تأكد من:\n"
                    "1. رفعت البوت كادمن في القناة\n"
                    "2. البوت لديه صلاحية النشر\n"
                    "3. القناة عامة (Public)"
                )
                await self.add_channel(update, message_text)
            else:
                await update.message.reply_text(
                    "📨 * ارسل رابط قناتك لاضافتها:\n\n"
                    "مثال:\n"
                    "• https://t.me/your_channel\n"
                    "• @your_channel\n\n"
                    "🔧 * قبل الارسال تأكد من:\n"
                    "1. رفعت البوت كادمن\n"
                    "2. البوت لديه صلاحية النشر"
                )
    
    async def create_signal_message(self):
        """انشاء رسالة الاشارة"""
        pair = random.choice(self.pairs)
        signal = random.choice(["🟢 BUY", "🔴 SELL"])
        
        # الحصول على الوقت الحالي بتوقيت UTC+2 (مصر)
        now = datetime.utcnow() + timedelta(hours=2)
        
        # وقت الدخول هو الدقيقة التالية بالظبط
        entry_time = (now + timedelta(minutes=2)).replace(second=0)
        
        # تنسيق الوقت كـ 4:50 بدلاً من 16:50
        entry_time_str = entry_time.strftime("%I:%M").lstrip('0')  # %I: تنسيق 12 ساعة
        
        # انشاء الازرار
        keyboard = [
            [
                InlineKeyboardButton(
                    "📈 سجل في كيوتكس واحصل على 30% بونص",
                    url="https://broker-qx.pro/sign-up/?lid=1376472"
                )
            ],
            [
                InlineKeyboardButton(
                    "📕 كيفية التداول ودخول الصفقة",
                    url="https://t.me/Kingelg0ld/3802"
                )
            ],
            [
                InlineKeyboardButton(
                    "🤖 تفعيل بوت الصفقات مجانا في قناتك",
                    url="https://t.me/Quotexsignal1probot?start=start"
                )
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        message = (
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💱 * الزوج: <b>{pair}</b>\n"
            f"📊 * الاتجاه: <b>{signal}</b>\n"
            f"⏰ * المدة: 30 ثانية\n"
            f"🕒 * وقت الدخول: {entry_time_str}\n"
            f"━━━━━━━━━━━━━━━━━━\n\n"
            f"👇 * اضغط على الازرار ادناه:"
        )
        
        return message, reply_markup, entry_time
    
    async def publish_signals(self):
        """النشر التلقائي للاشارات - كل دقيقة بالضبط"""
        logger.info("🚀 بدأ النشر التلقائي للاشارات - كل دقيقة")
        
        while True:
            if self.is_publishing and self.active_channels:
                try:
                    # انشاء الرسالة والحصول على وقت الدخول
                    message, reply_markup, entry_time = await self.create_signal_message()
                    
                    # النشر لكل القنوات النشطة
                    for channel in self.active_channels:
                        try:
                            bot = Bot(token=self.token)
                            await bot.send_message(
                                chat_id=channel["id"],
                                text=message,
                                reply_markup=reply_markup,
                                parse_mode=ParseMode.HTML
                            )
                            logger.info(f"✅ نشر اشارة في {channel['title']} - وقت الدخول: {entry_time.strftime('%I:%M')}")
                            await asyncio.sleep(0.3)  # تجنب القيود
                        except Exception as e:
                            logger.error(f"❌ خطأ في النشر للقناة {channel['title']}: {e}")
                    
                    # حساب الوقت المتبقي حتى الدقيقة التالية بالضبط
                    now = datetime.utcnow() + timedelta(hours=2)
                    
                    # الدقيقة التالية بالضبط
                    next_minute = (now + timedelta(minutes=1)).replace(second=0, microsecond=0)
                    
                    # احسب الوقت المتبقي بالضبط
                    wait_seconds = (next_minute - now).total_seconds()
                    
                    logger.info(f"⏳ الانتظار {wait_seconds:.2f} ثانية حتى الدقيقة القادمة ({next_minute.strftime('%I:%M')})")
                    
                    # انتظر بالضبط حتى بداية الدقيقة التالية
                    if wait_seconds > 0:
                        await asyncio.sleep(wait_seconds)
                    else:
                        # اذا كان الوقت سلبي، انتظر 60 ثانيةاه
                        await asyncio.sleep(60)
                        
                except Exception as e:
                    logger.error(f"❌ خطأ في النشر: {e}")
                    # في حالة خطأ، انتظر دقيقة والمحاولة مرة اخرى
                    await asyncio.sleep(60)
            else:
                # اذا كان النشر متوقف، انتظر 10 ثواني وتحقق مرة اخرى
                await asyncio.sleep(10)
    
    async def run(self):
        """تشغيل البوت"""
        logger.info(f"🚀 بدء تشغيل البوت...")
        logger.info(f"👑 ادمن البوت: {self.admin_id}")
        logger.info(f"📊 عدد القنوات المضافة: {len(self.active_channels)}")
        
        # بدء النشر التلقائي في الخلفية
        asyncio.create_task(self.publish_signals())
        
        # بدء استقبال الاوامر
        await self.app.initialize()
        await self.app.start()
        await self.app.updater.start_polling()
        
        logger.info("✅ البوت يعمل الان!")
        
        # ابقاء البرنامج شغال
        await asyncio.Event().wait()

# ====== تشغيل البوت ======
if __name__ == "__main__":
    TOKEN = "8100288029:AAFO-O8j0hZKyid-RbYv-IwvhcXFImmEM7M"
    ADMIN_ID = "6096879850"
    
    bot = QuotexMultiBot(TOKEN, ADMIN_ID)
    
    try:
        asyncio.run(bot.run())
    except KeyboardInterrupt:
        logger.info("⏹ ايقاف البوت...")
    except Exception as e:
        logger.error(f"❌ خطأ غير متوقع: {e}")
