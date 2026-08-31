import telebot
from telebot import types
import json
import time
import random
import threading
import os
from datetime import datetime, timedelta

# ========== НАСТРОЙКИ ==========
BOT_TOKEN = "8295052596:AAGH-xjZc8N_dwDxE8bakVj1YkIjoLHOluI"  # Замени на свой
DATA_FILE = "players.json"
ENERGY_RESTORE_SECONDS = 600  # 10 минут на 1 энергию
MAX_ENERGY = 20
INITIAL_ENERGY = 20

# Действия: (название, длительность_мин, стоимость_энергии, базовое_золото, базовый_опыт, ресурс, шанс_доп_ресурса)
ACTIONS = {
    'mine': {
        'name': '⛏️ Шахта',
        'durations': {
            5: {'energy': 1, 'gold': (20, 30), 'xp': 10, 'resource': 'iron_ore', 'res_count': (1, 2), 'extra_chance': 0.1},
            15: {'energy': 3, 'gold': (50, 80), 'xp': 40, 'resource': 'iron_ore', 'res_count': (2, 3), 'extra_chance': 0.2},
            30: {'energy': 5, 'gold': (90, 130), 'xp': 100, 'resource': 'iron_ore', 'res_count': (3, 5), 'extra_chance': 0.3},
        }
    },
    'forest': {
        'name': '🌲 Лес',
        'durations': {
            5: {'energy': 1, 'gold': (15, 25), 'xp': 8, 'resource': 'wood', 'res_count': (1, 2), 'extra_chance': 0.1},
            15: {'energy': 3, 'gold': (40, 60), 'xp': 30, 'resource': 'wood', 'res_count': (2, 3), 'extra_chance': 0.2},
            30: {'energy': 5, 'gold': (70, 100), 'xp': 80, 'resource': 'wood', 'res_count': (3, 5), 'extra_chance': 0.3},
        }
    },
    'fish': {
        'name': '🎣 Рыбалка',
        'durations': {
            5: {'energy': 1, 'gold': (10, 20), 'xp': 6, 'resource': 'fish', 'res_count': (1, 2), 'extra_chance': 0.1},
            15: {'energy': 3, 'gold': (30, 50), 'xp': 25, 'resource': 'fish', 'res_count': (2, 3), 'extra_chance': 0.2},
            30: {'energy': 5, 'gold': (50, 80), 'xp': 60, 'resource': 'fish', 'res_count': (3, 5), 'extra_chance': 0.3},
        }
    }
}

# Характеристики по умолчанию
DEFAULT_STATS = {
    'strength': 5,
    'agility': 5,
    'intelligence': 5,
    'endurance': 5
}

# Порог опыта для уровней (уровень -> опыта нужно для перехода)
def xp_for_level(level):
    return 100 + (level - 1) * 50  # формула: 100, 150, 200, ...

# ========== ЗАГРУЗКА/СОХРАНЕНИЕ ==========
def load_players():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_players(players):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(players, f, ensure_ascii=False, indent=2)

players = load_players()

# ========== БОТ ==========
bot = telebot.TeleBot(BOT_TOKEN)

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========
def get_player(user_id):
    return players.get(str(user_id))

def update_energy(player):
    """Обновляет энергию игрока в зависимости от времени."""
    if 'last_energy_update' not in player:
        player['last_energy_update'] = time.time()
        player['energy'] = INITIAL_ENERGY
        return
    elapsed = time.time() - player['last_energy_update']
    restored = int(elapsed // ENERGY_RESTORE_SECONDS)
    if restored > 0:
        player['energy'] = min(MAX_ENERGY, player['energy'] + restored)
        player['last_energy_update'] += restored * ENERGY_RESTORE_SECONDS

def add_xp(player, amount):
    """Добавляет опыт, обрабатывает повышение уровня."""
    player['xp'] += amount
    level = player['level']
    needed = xp_for_level(level)
    leveled_up = False
    while player['xp'] >= needed:
        player['xp'] -= needed
        player['level'] += 1
        player['unspent_points'] += 2  # 2 очка характеристик за уровень
        player['energy'] = MAX_ENERGY  # полное восстановление энергии при уровне
        level += 1
        needed = xp_for_level(level)
        leveled_up = True
    return leveled_up

def get_stat_bonus(player, stat):
    """Возвращает бонус от экипировки (пока нет)."""
    return 0  # Заглушка

def format_profile(player, full=False):
    """Форматирует профиль игрока."""
    update_energy(player)
    unspent = player.get('unspent_points', 0)
    energy_str = f"⚡ {player['energy']}/{MAX_ENERGY}"
    hp = 100  # Пока фиксированно, позже добавим
    gold = player['gold']
    crystals = player.get('crystals', 0)
    stats = player['stats']
    level = player['level']
    xp = player['xp']
    needed = xp_for_level(level)

    if not full:
        # Компактный вид
        text = (
            f"👤 {player['name']} ({level} ур.)\n"
            f"{energy_str} | ❤️ {hp}/100\n"
            f"💰 {gold} | 💎 {crystals}\n"
            f"💪{stats['strength']} 🏃{stats['agility']} 🧠{stats['intelligence']} 🛡{stats['endurance']}"
        )
        if unspent > 0:
            text += f"\n✨ Свободных очков: {unspent}"
        return text
    else:
        # Полный вид
        text = (
            f"┌───────────────┐\n"
            f"│ 🧙♂️ {player['name']}       │\n"
            f"│ Титул: Новичок │\n"
            f"│ Уровень: {level}     │\n"
            f"│ Опыт: {xp}/{needed}  │\n"
            f"│ {energy_str} (восст. 1/10 мин) │\n"
            f"│ ❤️ Здоровье: {hp}/100 │\n"
            f"├───────────────┤\n"
            f"│ 💪 Сила: {stats['strength']} (+{get_stat_bonus(player, 'strength')}) │\n"
            f"│ 🏃 Ловкость: {stats['agility']} (+{get_stat_bonus(player, 'agility')}) │\n"
            f"│ 🧠 Интеллект: {stats['intelligence']} (+{get_stat_bonus(player, 'intelligence')}) │\n"
            f"│ 🛡 Выносливость: {stats['endurance']} (+{get_stat_bonus(player, 'endurance')}) │\n"
            f"├───────────────┤\n"
            f"│ 💰 Золото: {gold}     │\n"
            f"│ 💎 Кристаллы: {crystals}    │\n"
            f"└───────────────┘"
        )
        if unspent > 0:
            text += f"\n✨ Свободных очков: {unspent}"
        return text

def has_active_action(player):
    """Проверяет, есть ли активное действие."""
    if 'active_action' in player and player['active_action']:
        finish = player['active_action']['finish_time']
        if time.time() < finish:
            return True
        # Если время прошло, действие завершено, но сообщение могло не отправиться
        # Завершаем его здесь
        complete_action(player)
        return False
    return False

def complete_action(player):
    """Завершает активное действие и начисляет награды."""
    if 'active_action' not in player or not player['active_action']:
        return
    action = player['active_action']
    action_type = action['type']
    duration = action['duration']
    act_data = ACTIONS[action_type]['durations'][duration]
    gold = random.randint(*act_data['gold'])
    xp = act_data['xp']
    resource = act_data['resource']
    res_count = random.randint(*act_data['res_count'])
    extra_chance = act_data['extra_chance']
    # Добавляем ресурсы
    if resource not in player['resources']:
        player['resources'][resource] = 0
    player['resources'][resource] += res_count
    if random.random() < extra_chance:
        player['resources'][resource] += random.randint(1, 3)  # доп. ресурс
    player['gold'] += gold
    leveled_up = add_xp(player, xp)
    # Убираем активное действие
    player['active_action'] = None
    save_players(players)
    # Формируем сообщение о завершении
    msg = (
        f"{ACTIONS[action_type]['name']} ({duration} мин) завершено!\n\n"
        f"💰 +{gold} золота\n"
        f"{resource_emoji(resource)} +{res_count} {resource_name(resource)}\n"
        f"✨ +{xp} опыта"
    )
    if leveled_up:
        msg += f"\n\n🎉 УРОВЕНЬ ПОВЫШЕН! Теперь {player['level']} уровень. +2 очка характеристик."
    # Отправляем пользователю
    bot.send_message(player['id'], msg, reply_markup=main_menu_keyboard())

def resource_emoji(resource):
    mapping = {
        'iron_ore': '⛏️',
        'wood': '🌲',
        'fish': '🐟',
        'herbs': '🌿'
    }
    return mapping.get(resource, '📦')

def resource_name(resource):
    mapping = {
        'iron_ore': 'железная руда',
        'wood': 'дерево',
        'fish': 'рыба',
        'herbs': 'травы'
    }
    return mapping.get(resource, resource)

def main_menu_keyboard():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("👤 Профиль", callback_data="profile"),
        types.InlineKeyboardButton("⚔️ Действия", callback_data="actions"),
        types.InlineKeyboardButton("🎒 Инвентарь", callback_data="inventory"),
        types.InlineKeyboardButton("💰 Торговля", callback_data="trade"),
        types.InlineKeyboardButton("🏪 Мастерская", callback_data="workshop"),
        types.InlineKeyboardButton("📊 Рейтинг", callback_data="rating"),
        types.InlineKeyboardButton("👥 Гильдия", callback_data="guild"),
        types.InlineKeyboardButton("⚙️ Настройки", callback_data="settings")
    )
    return kb

# ========== ОБРАБОТЧИКИ КОМАНД ==========
@bot.message_handler(commands=['start'])
def start_command(message):
    user_id = message.from_user.id
    player = get_player(user_id)
    if player:
        update_energy(player)
        bot.send_message(user_id, "С возвращением!", reply_markup=main_menu_keyboard())
    else:
        # Новый игрок
        players[str(user_id)] = {
            'id': user_id,
            'name': None,
            'level': 1,
            'xp': 0,
            'energy': INITIAL_ENERGY,
            'last_energy_update': time.time(),
            'gold': 100,  # стартовый капитал
            'crystals': 0,
            'stats': DEFAULT_STATS.copy(),
            'unspent_points': 0,
            'resources': {},
            'active_action': None
        }
        save_players(players)
        msg = bot.send_message(user_id, "🌟 Добро пожаловать в Хроники Этернии!\n\nКак зовут твоего героя?")
        bot.register_next_step_handler(msg, process_name)

def process_name(message):
    user_id = message.from_user.id
    player = get_player(user_id)
    if not player:
        return
    name = message.text.strip()
    if not name:
        msg = bot.send_message(user_id, "Имя не может быть пустым. Попробуй ещё раз:")
        bot.register_next_step_handler(msg, process_name)
        return
    player['name'] = name
    save_players(players)
    bot.send_message(user_id, f"Отлично, {name}! Ты готов к приключениям.\nВыбери действие, чтобы начать.",
                     reply_markup=main_menu_keyboard())

# ========== CALLBACK ОБРАБОТЧИКИ ==========
@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    user_id = call.from_user.id
    player = get_player(user_id)
    if not player:
        bot.answer_callback_query(call.id, "Сначала введи /start")
        return
    update_energy(player)
    data = call.data

    if data == "profile":
        show_profile(call.message, full=False)
    elif data == "profile_full":
        show_profile(call.message, full=True)
    elif data == "profile_compact":
        show_profile(call.message, full=False)
    elif data == "actions":
        show_actions_menu(call.message)
    elif data.startswith("action_"):
        parts = data.split("_")
        if len(parts) == 2:
            action_type = parts[1]
            show_action_durations(call.message, action_type)
    elif data.startswith("start_action_"):
        # Формат: start_action_<type>_<duration>
        parts = data.split("_")
        if len(parts) == 4:
            action_type = parts[2]
            duration = int(parts[3])
            start_action(call.message, action_type, duration)
    elif data == "back_main":
        bot.edit_message_text("Главное меню:", chat_id=user_id, message_id=call.message.message_id,
                              reply_markup=main_menu_keyboard())
    elif data == "back_actions":
        show_actions_menu(call.message)
    elif data == "spend_points":
        show_spend_points(call.message)
    elif data.startswith("spend_"):
        stat = data.split("_")[1]
        spend_point(call.message, stat)
    else:
        bot.answer_callback_query(call.id, "Раздел в разработке")

def show_profile(message, full=False):
    user_id = message.chat.id
    player = get_player(user_id)
    if not player:
        return
    text = format_profile(player, full)
    kb = types.InlineKeyboardMarkup(row_width=2)
    if full:
        kb.add(types.InlineKeyboardButton("📉 Компактный вид", callback_data="profile_compact"))
    else:
        kb.add(types.InlineKeyboardButton("📈 Полный вид", callback_data="profile_full"))
    if player.get('unspent_points', 0) > 0:
        kb.add(types.InlineKeyboardButton("➕ Распределить очки", callback_data="spend_points"))
    kb.add(types.InlineKeyboardButton("🔙 Назад", callback_data="back_main"))
    bot.edit_message_text(text, chat_id=user_id, message_id=message.message_id, reply_markup=kb)

def show_actions_menu(message):
    user_id = message.chat.id
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("⛏️ Шахта", callback_data="action_mine"),
        types.InlineKeyboardButton("🌲 Лес", callback_data="action_forest"),
        types.InlineKeyboardButton("🎣 Рыбалка", callback_data="action_fish"),
        types.InlineKeyboardButton("🗡️ Охота", callback_data="action_hunt"),
        types.InlineKeyboardButton("📚 Обучение", callback_data="action_study"),
        types.InlineKeyboardButton("🔮 Медитация", callback_data="action_meditate"),
        types.InlineKeyboardButton("🔙 Назад", callback_data="back_main")
    )
    bot.edit_message_text("⚔️ Выбери действие:", chat_id=user_id, message_id=message.message_id, reply_markup=kb)

def show_action_durations(message, action_type):
    if action_type not in ACTIONS:
        bot.answer_callback_query(message.chat.id, "Действие недоступно")
        return
    act = ACTIONS[action_type]
    kb = types.InlineKeyboardMarkup()
    for duration, params in act['durations'].items():
        kb.add(types.InlineKeyboardButton(
            f"{duration} мин - {params['energy']}⚡",
            callback_data=f"start_action_{action_type}_{duration}"
        ))
    kb.add(types.InlineKeyboardButton("🔙 Назад", callback_data="actions"))
    bot.edit_message_text(f"{act['name']}\nВыбери длительность:", chat_id=message.chat.id,
                          message_id=message.message_id, reply_markup=kb)

def start_action(message, action_type, duration):
    user_id = message.chat.id
    player = get_player(user_id)
    if not player:
        return
    # Проверка энергии
    energy_cost = ACTIONS[action_type]['durations'][duration]['energy']
    if player['energy'] < energy_cost:
        bot.answer_callback_query(message.chat.id, f"Недостаточно энергии! Нужно {energy_cost}⚡, есть {player['energy']}⚡")
        return
    # Проверка на активное действие
    if has_active_action(player):
        bot.answer_callback_query(message.chat.id, "У тебя уже есть активное действие!")
        return
    # Запуск действия
    player['energy'] -= energy_cost
    player['last_energy_update'] = time.time()  # обновляем точку отсчёта
    finish_time = time.time() + duration * 60
    player['active_action'] = {
        'type': action_type,
        'duration': duration,
        'finish_time': finish_time
    }
    save_players(players)
    act_name = ACTIONS[action_type]['name']
    bot.edit_message_text(
        f"✅ Ты отправился: {act_name} на {duration} минут.\n"
        f"Потрачено {energy_cost}⚡. Осталось {player['energy']}⚡.\n\n"
        f"Результат придёт через {duration} минут.",
        chat_id=user_id, message_id=message.message_id,
        reply_markup=types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("🔙 В меню", callback_data="back_main"))
    )

def show_spend_points(message):
    user_id = message.chat.id
    player = get_player(user_id)
    if not player:
        return
    unspent = player.get('unspent_points', 0)
    if unspent <= 0:
        bot.answer_callback_query(message.chat.id, "Нет свободных очков")
        return
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("💪 +1 Сила", callback_data="spend_strength"),
        types.InlineKeyboardButton("🏃 +1 Ловкость", callback_data="spend_agility"),
        types.InlineKeyboardButton("🧠 +1 Интеллект", callback_data="spend_intelligence"),
        types.InlineKeyboardButton("🛡 +1 Выносливость", callback_data="spend_endurance"),
        types.InlineKeyboardButton("🔙 Назад", callback_data="profile")
    )
    text = f"Выбери характеристику для повышения. Осталось очков: {unspent}"
    bot.edit_message_text(text, chat_id=user_id, message_id=message.message_id, reply_markup=kb)

def spend_point(message, stat):
    user_id = message.chat.id
    player = get_player(user_id)
    if not player:
        return
    if player.get('unspent_points', 0) <= 0:
        bot.answer_callback_query(message.chat.id, "Нет очков!")
        return
    stat_map = {
        'strength': '💪 Сила',
        'agility': '🏃 Ловкость',
        'intelligence': '🧠 Интеллект',
        'endurance': '🛡 Выносливость'
    }
    if stat not in stat_map:
        bot.answer_callback_query(message.chat.id, "Неизвестная характеристика")
        return
    player['stats'][stat] += 1
    player['unspent_points'] -= 1
    save_players(players)
    # Показываем обновлённый профиль (компактный)
    show_profile(message, full=False)

# ========== ФОНОВАЯ ПРОВЕРКА ДЕЙСТВИЙ ==========
def check_actions():
    while True:
        try:
            for user_id, player in players.items():
                if 'active_action' in player and player['active_action']:
                    if time.time() >= player['active_action']['finish_time']:
                        complete_action(player)
            save_players(players)
        except Exception as e:
            print(f"Ошибка в check_actions: {e}")
        time.sleep(30)  # проверяем каждые 30 секунд

# ========== ЗАПУСК ==========
if __name__ == "__main__":
    # Запускаем фоновый поток
    threading.Thread(target=check_actions, daemon=True).start()
    print("Бот запущен...")
    bot.polling(none_stop=True)
