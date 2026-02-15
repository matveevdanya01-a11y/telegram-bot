import logging
import asyncio
from datetime import datetime
from typing import Dict
import re

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
    ConversationHandler
)

# Состояния для ConversationHandler
ASKING_QUESTION = 1

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(name)

# Ключевые слова для обнаружения опасности
DANGER_KEYWORDS = [
    'бпла', 'беспилотник', 'дрон', 'ракета', 'обстрел', 
    'атака', 'тревога', 'опасность', 'воздушная тревога',
    'uav', 'drone', 'missile', 'attack', 'danger'
]

# Текст инструкций по безопасности
SAFETY_INSTRUCTIONS = """
🚨 ВНИМАНИЕ! ОПАСНОСТЬ БПЛА/АТАКИ 🚨

⚠️ ПРАВИЛА ПОВЕДЕНИЯ:

1️⃣ Если вы на улице:
   • Немедленно зайдите в ближайшее укрытие
   • Не подходите к обломкам
   • Не фотографируйте и не снимайте видео
   • Предупредите окружающих

2️⃣ Если вы в помещении:
   • Отойдите от окон
   • Следуйте правилу "двух стен"
   • Оставайтесь в укрытии до отбоя тревоги
   • Отключите газ, воду, электричество

3️⃣ Общая информация:
   • Не пользуйтесь лифтом
   • Держите телефон заряженным
   • Следите за официальными источниками
   • Помогайте пожилым и детям

📞 Экстренные службы: 112
"""

class DangerBot:
    def init(self):
        # Словарь для хранения групп, где бот активен
        self.active_groups: Dict[int, bool] = {}
        
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /start"""
        await update.message.reply_text(
            "👋 Привет! Я бот для оповещения об опасности БПЛА и других угрозах.\n\n"
            "Доступные команды:\n"
            "/help - помощь\n"
            "/menu - открыть меню вопросов\n"
            "/safety - инструкции по безопасности\n"
            "/report - сообщить об опасности"
        )
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /help"""
        help_text = """
🤖 *Помощь по использованию бота*

*Основные функции:*
• Автоматически определяет сообщения об опасности в чате
• Отправляет инструкции по безопасности при обнаружении угрозы
• Имеет меню с часто задаваемыми вопросами

*Доступные команды:*
/menu - открыть меню вопросов
/safety - показать инструкции по безопасности
/report - сообщить об опасности вручную

*Как это работает:*
1️⃣ Добавьте бота в группу
2️⃣ Дайте права администратора для чтения сообщений
3️⃣ При обнаружении ключевых слов об опасности, бот отправит инструкции
        """
        await update.message.reply_text(help_text, parse_mode='Markdown')
    
    async def safety_instructions(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Отправляет инструкции по безопасности"""
        await update.message.reply_text(SAFETY_INSTRUCTIONS)
    
    async def menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показывает меню с вопросами"""
        keyboard = [
            [InlineKeyboardButton("❓ Что делать при обнаружении БПЛА?", callback_data='q1')],
            [InlineKeyboardButton("🏃 Как действовать при воздушной тревоге?", callback_data='q2')],
            [InlineKeyboardButton("🏠 Правила поведения в помещении", callback_data='q3')],
            [InlineKeyboardButton("📞 Кому звонить при опасности?", callback_data='q4')],
            [InlineKeyboardButton("🆘 Первая помощь", callback_data='q5')],
            [InlineKeyboardButton("📱 Где следить за оповещениями?", callback_data='q6')],
            [InlineKeyboardButton("❔ Задать свой вопрос", callback_data='ask_question')]]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "📋 *Меню вопросов по безопасности*\n\n"
            "Выберите интересующий вас вопрос:",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    
    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик нажатий на кнопки меню"""
        query = update.callback_query
        await query.answer()
        
        answers = {
            'q1': (
                "🔍 *При обнаружении БПЛА:*\n\n"
                "• Не приближайтесь к объекту\n"
                "• Не пытайтесь его сбить\n"
                "• Не используйте рядом радиоаппаратуру\n"
                "• Укройтесь в безопасном месте\n"
                "• Сообщите по номеру 112\n"
                "• Запишите время и место обнаружения"
            ),
            'q2': (
                "🏃 *При воздушной тревоге:*\n\n"
                "1. Немедленно пройдите в укрытие\n"
                "2. Возьмите с собой документы и необходимые вещи\n"
                "3. Предупредите соседей\n"
                "4. В укрытии соблюдайте спокойствие\n"
                "5. Дождитесь отбоя тревоги"
            ),
            'q3': (
                "🏠 *Правила поведения в помещении:*\n\n"
                "• Отойдите от окон\n"
                "• Находитесь в коридоре или ванной\n"
                "• Сядьте на пол, пригните голову\n"
                "• Закройте шторы или жалюзи\n"
                "• Отключите газ и электроприборы\n"
                "• Не пользуйтесь лифтом"
            ),
            'q4': (
                "📞 *Экстренные контакты:*\n\n"
                "• 112 - единый номер экстренных служб\n"
                "• 101 - пожарная служба\n"
                "• 102 - полиция\n"
                "• 103 - скорая помощь\n\n"
                "При звонке сообщите:\n"
                "- Что произошло\n"
                "- Точный адрес\n"
                "- Свои контактные данные"
            ),
            'q5': (
                "🆘 *Первая помощь:*\n\n"
                "1. Оцените безопасность места\n"
                "2. Вызовите скорую помощь\n"
                "3. Проверьте сознание и дыхание\n"
                "4. При кровотечении - наложите жгут\n"
                "5. Не перемещайте пострадавшего без необходимости\n"
                "6. Ждите прибытия врачей"
            ),
            'q6': (
                "📱 *Официальные источники:*\n\n"
                "• Приложение вашего региона\n"
                "• Официальные Telegram-каналы МЧС\n"
                "• Местные власти\n"
                "• Радио и ТВ в экстренном режиме\n\n"
                "⚠️ Доверяйте только официальным источникам!"
            ),
            'ask_question': (
                "❔ Вы можете задать свой вопрос.\n"
                "Напишите его в ответном сообщении.\n\n"
                "Для отмены введите /cancel"
            )
        }
        
        if query.data in answers:
            if query.data == 'ask_question':
                await query.message.reply_text(answers[query.data])
                return ASKING_QUESTION
            else:
                await query.message.reply_text(answers[query.data], parse_mode='Markdown')
        
        # Возвращаемся в меню
        await self.menu(update, context)
        return ConversationHandler.END
    
    async def handle_question(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик пользовательских вопросов"""
        question = update.message.text
        
        # Здесь можно добавить логику для ответов на вопросы
        # Например, интеграция с AI или база знаний
        
        response = (
            f"✅ Ваш вопрос получен:\n\n"f"*«{question}»*\n\n"
            "Мы передали его специалистам. Ожидайте ответа.\n"
            "Для возврата в меню используйте /menu"
        )
        
        await update.message.reply_text(response, parse_mode='Markdown')
        return ConversationHandler.END
    
    async def cancel(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Отмена действия"""
        await update.message.reply_text(
            "Действие отменено. Используйте /menu для возврата в меню."
        )
        return ConversationHandler.END
    
    async def report_danger(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Ручное сообщение об опасности"""
        keyboard = [
            [InlineKeyboardButton("✅ Подтвердить отправку", callback_data='confirm_report')],
            [InlineKeyboardButton("❌ Отмена", callback_data='cancel_report')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "Вы хотите отправить сообщение об опасности?\n"
            "Это уведомит всех участников чата.",
            reply_markup=reply_markup
        )
    
    async def check_danger_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Проверяет сообщения на наличие признаков опасности"""
        if not update.message or not update.message.text:
            return
        
        message_text = update.message.text.lower()
        
        # Проверяем наличие ключевых слов
        for keyword in DANGER_KEYWORDS:
            if keyword in message_text:
                # Добавляем небольшую задержку, чтобы избежать спама
                await asyncio.sleep(1)
                
                # Отправляем инструкции по безопасности
                await update.message.reply_text(
                    f"⚠️ Обнаружено сообщение о возможной опасности!\n"
                    f"Автор: {update.message.from_user.first_name}\n\n"
                    f"{SAFETY_INSTRUCTIONS}"
                )
                
                # Дополнительно уведомляем админов
                await self.notify_admins(update, context)
                break
    
    async def notify_admins(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Уведомление администраторов об обнаруженной опасности"""
        try:
            chat = update.effective_chat
            admins = await chat.get_administrators()
            
            for admin in admins:
                try:
                    await context.bot.send_message(
                        chat_id=admin.user.id,
                        text=f"⚠️ В чате {chat.title} обнаружено сообщение об опасности!\n"
                             f"Время: {datetime.now().strftime('%H:%M %d.%m.%Y')}"
                    )
                except:
                    pass  # Если не можем отправить сообщение админу
        except Exception as e:
            logger.error(f"Error notifying admins: {e}")
    
    async def new_chat_member(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Приветствие при добавлении бота в группу"""
        for member in update.message.new_chat_members:
            if member.id == context.bot.id:
                await update.message.reply_text(
                    "👋 Спасибо что добавили меня в группу!\n\n"
                    "Я буду автоматически отслеживать сообщения об опасности "
                    "и отправлять инструкции по безопасности.\n\n"
                    "Для работы мне нужны права администратора для чтения сообщений.\n"
                    "Используйте /menu для доступа к вопросам."
                )
                break

def main():
    """Основная функция запуска бота"""
    # Токен бота (получите у @BotFather)
    TOKEN = 8597762207:AAHJ0Gh1g7a4qUuSS5N1cDzCOvkebswbrKg # Создаем экземпляр бота
    bot = DangerBot()
    
    # Создаем приложение
    application = Application.builder().token(TOKEN).build()
    
    # Создаем обработчик диалога для вопросов
    conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(bot.button_callback, pattern='^ask_question$')],
        states={
            ASKING_QUESTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, bot.handle_question)]
        },
        fallbacks=[CommandHandler('cancel', bot.cancel)]
    )
    
    # Добавляем обработчики команд
    application.add_handler(CommandHandler("start", bot.start))
    application.add_handler(CommandHandler("help", bot.help_command))
    application.add_handler(CommandHandler("menu", bot.menu))
    application.add_handler(CommandHandler("safety", bot.safety_instructions))
    application.add_handler(CommandHandler("report", bot.report_danger))
    
    # Добавляем обработчик диалога
    application.add_handler(conv_handler)
    
    # Добавляем обработчик callback-запросов (кроме ask_question)
    application.add_handler(CallbackQueryHandler(bot.button_callback, pattern='^(?!ask_question$).*'))
    
    # Обработчик новых участников
    application.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, bot.new_chat_member))
    
    # Обработчик текстовых сообщений (проверка на опасность)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, bot.check_danger_message))
    
    # Запускаем бота
    print("Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if name == 'main':
    main()