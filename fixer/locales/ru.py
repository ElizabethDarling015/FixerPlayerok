"""Русская локаль FixerPlayerok."""

STRINGS = {
    # --- Общие / авторизация в TG ---
    "unauthorized": "⛔ Вы не авторизованы. Отправьте секретный код из консоли Fixer, чтобы привязать себя как администратора.",
    "auth_success": "✅ Вы привязаны как администратор FixerPlayerok.",
    "btn_back": "◀️ Назад",
    "btn_home": "🏠 Главное меню",
    "btn_chats": "💬 Чаты с покупателями",
    "chats_empty": "Нет активных чатов.",
    "chats_view_title": "💬 <b>Чат с {username}</b>",
    "chats_hint": "<i>💬 Сообщение/фото уходит покупателю.</i>",
    "quick_unknown": (
        "⚠️ Команды «{text}» нет — покупателю ничего не отправлено.\n"
        "Есть: {commands}"
    ),
    "chats_title": "💬 <b>Чаты с покупателями</b>\n\nСписок чатов (обновлено при нажатии):",
    "chats_btn_prev_page": "⬅️ Назад",
    "chats_btn_next_page": "➡️ Далее",
    "chats_btn_older": "⬆️ Старые",
    "chats_btn_newer": "⬇️ Новые",
    "chats_btn_read": "✅ Прочитано",
    "chats_btn_refresh": "🔄 Обновить",
    "chats_read_done": "✅ Чат отмечен прочитанным.",
    "chats_read_failed": "⚠️ Не удалось отметить чат прочитанным, см. лог.",
    "chats_read_slow": "⚠️ Playerok не ответил вовремя (за {seconds} с), жду ответа…",
    "chats_read_late_ok": "✅ Ответил, время выполнения {seconds} с.",
    "chats_read_late_failed": "❌ Не удалось отметить чат прочитанным (через {seconds} с), см. лог.",
    "btn_items": "🛍 Товары",
    "it_title": "🛍 <b>Товары</b>\nВ продаже: <b>{on_sale}</b> · На модерации: <b>{moderation}</b>\n\nВыберите раздел:",
    "it_empty": "Активных лотов нет.",
    "it_btn_inactive": "⏸ Снятые и заблокированные",
    "it_btn_refresh": "🔄 Обновить",
    "it_section_title": "📂 <b>{section}</b> — лотов: <b>{count}</b>\n\n🔁 — включено автовыставление",
    "it_inactive_title": "⏸ <b>Снятые и заблокированные</b>\n⏸ Сняты вами: <b>{discontinued}</b>\n⛔ Заблокированы: <b>{blocked}</b>\n🔴 Отклонены: <b>{declined}</b>\n🟠 Истёк срок: <b>{expired}</b>",
    "it_inactive_empty": "Таких лотов нет.",
    "it_card_title": "🎁 <b>{name}</b>",
    "it_card_section": "📂 {section}",
    "it_card_price": "💰 <b>{price} ₽</b> · {status} · {priority}",
    "it_card_until": "🗓 В продаже до {until}",
    "it_card_stats": "👁 Просмотров: {views} · 🛒 Продаж: {deals}",
    "it_card_place": "📍 Место в выдаче: <b>{place}</b> из {total} · премиум-лотов: {premium}",
    "it_card_place_short": "📍 Место в выдаче: <b>{place}</b>",
    "it_card_reason": "⚠️ <b>Причина:</b> {reason}",
    "it_card_comment": "💬 <b>Комментарий:</b>\n<blockquote expandable>{comment}</blockquote>",
    "it_card_no_comment": "💬 Комментария нет",
    "it_card_keep": "🔁 Автовыставление: {state}",
    "it_card_autodelivery": "📦 Автовыдача: {state}",
    "it_autodelivery_on": "вкл · склад «{name}» · {left}",
    "it_on": "вкл",
    "it_off": "выкл",
    "it_premium": "🚀 Премиум",
    "it_free": "Обычный",
    "it_status_approved": "В продаже",
    "it_status_pending_moderation": "На модерации",
    "it_status_pending_approval": "Ждёт проверки",
    "it_status_expired": "Истёк срок",
    "it_status_declined": "Отклонён",
    "it_status_blocked": "Заблокирован",
    "it_status_discontinued": "Снят с продажи",
    "it_status_sold": "Продан",
    "it_status_draft": "Черновик",
    "it_btn_keep": "🔁 Автовыставление: {state}",
    "it_btn_autoraise": "🤖 Автоподнятие: {state}",
    "it_btn_price": "💰 Цена",
    "it_btn_raise": "⬆️ Поднять",
    "it_btn_pause": "⏸ Снять с продажи",
    "it_btn_resume": "▶️ Вернуть в продажу",
    "it_btn_publish": "🔄 Выставить заново",
    "it_btn_site": "🌐 Открыть на сайте",
    "it_btn_pay": "✅ {label} · {price} ₽",
    "it_raise_confirm": "⬆️ <b>Поднять в топ</b>\n🎁 {name}\n\nДеньги спишутся с баланса Playerok. Срок выставления начнётся заново (30 дней).",
    "it_publish_confirm": "🔄 <b>Выставить заново</b>\n🎁 {name}\n\nВыберите статус. Платный списывается с баланса Playerok.",
    "it_no_statuses": "Playerok не предложил ни одного варианта — попробуйте на сайте.",
    "it_pending_expired": "Экран оплаты устарел — откройте лот заново.",
    "it_raised": "✅ Лот поднят, списано {price} ₽.",
    "it_published": "✅ Лот выставлен, списано {price} ₽.",
    "it_keep_on": "🔁 Автовыставление включено",
    "it_keep_off": "🔁 Автовыставление выключено",
    "it_keep_unknown": "Playerok не прислал, включено ли автовыставление у этого лота, — ничего не меняю. Откройте лот на сайте.",
    "it_paused": "⏸ Лот снят с продажи",
    "it_resumed": "▶️ Лот снова в продаже",
    "it_enter_price": "💰 Пришлите новую <b>цену</b> в рублях (только число).",
    "it_bad_price": "Нужна цена числом, например 330.",
    "it_price_saved": "✅ Цена изменена: {price} ₽.",
    "it_offline": "⚠️ Playerok не подключён — раздел «Товары» доступен в онлайн-режиме.",
    "it_forbidden": "❌ Playerok не разрешает это действие для лота в таком статусе.",
    "it_failed": "❌ Не получилось: {error}",
    "it_load_failed": "🛍 <b>Товары</b>\n\n❌ Не удалось загрузить лоты: {error}",
    "it_not_found": "Лот не найден — возможно, он удалён.",
    "btn_last_deals": "🕒 Последние сделки",
    "wd_offline": (
        '⚠️ Playerok не подключён.\n'
        'Раздел «Баланс» доступен в онлайн-режиме.'
    ),
    "wd_failed": '❌ Не получилось: {error}',
    "wd_status_confirmed": '✅ Проведена',
    "wd_status_processing": '🔄 В обработке',
    "wd_status_pending": '⏳ В очереди',
    "wd_status_rolled_back": '↩️ Возвращена',
    "wd_status_failed": '❌ Не прошла',
    "wd_history_entry": (
        '💸 <b>-{amount}</b> · {method}\n'
        '🕒 {date} · {status}'
    ),
    "wd_done": (
        '✅ <b>Заявка на вывод создана</b>\n'
        '\n'
        '💸 Сумма: <b>{amount}</b>\n'
        '📍 Куда: {destination}\n'
        '📋 Статус: {status}\n'
        '🆔 <code>{tx_id}</code>\n'
        '\n'
        'Когда Playerok проведёт выплату, придёт уведомление «Выплата с баланса».'
    ),
    "wd_sending": '⏳ Создаю заявку на вывод…',
    "wd_btn_go": '✅ Вывести',
    "wd_confirm": (
        '💳 <b>Подтвердите вывод</b>\n'
        '\n'
        '💸 Сумма: <b>{amount}</b>\n'
        '📍 Куда: {destination}\n'
        '🧾 Комиссия Playerok ≈ {fee} ({fee_rule})\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '⚠️ После нажатия «Вывести» заявка уйдёт на Playerok.'
    ),
    "wd_usdt_estimate": '🪙 ≈ {usdt} USDT по курсу {rate} ₽ (до комиссии)',
    "wd_err_provider_gone": 'Этот способ вывода сейчас недоступен на Playerok.',
    "wd_err_expired": 'Данные вывода устарели — начните заново: «💳 Баланс».',
    "wd_err_balance": 'Больше, чем доступно к выводу ({available}).',
    "wd_err_max": 'Больше максимальной суммы для этого способа ({max}).',
    "wd_err_min": 'Меньше минимальной суммы для этого способа ({min}).',
    "wd_err_amount": 'Напишите сумму целым числом в рублях, например: <code>2000</code>',
    "wd_btn_cancel": '✖️ Отмена',
    "wd_btn_all": 'Всё доступное — {amount}',
    "wd_amount_prompt": (
        '💳 <b>Вывод</b> → {destination}\n'
        '\n'
        '💰 Доступно: <b>{available}</b>\n'
        '📏 Лимиты способа: {min} – {max}\n'
        '\n'
        'Напишите сумму в рублях или нажмите кнопку:'
    ),
    "wd_err_usdt": 'Это не похоже на адрес TRC20: он начинается с <code>T</code> и состоит из 34 символов.',
    "wd_enter_usdt": (
        '🪙 Напишите адрес кошелька <b>USDT (TRC20)</b> — начинается с <code>T</code>, 34 символа.\n'
        '\n'
        '⚠️ Перевод на неверный адрес не вернуть — проверьте адрес дважды.'
    ),
    "wd_no_cards": (
        '💳 На Playerok нет привязанных карт.\n'
        'Привяжите карту в кошельке на сайте и вернитесь сюда.'
    ),
    "wd_choose_card": (
        '💳 <b>Карта для вывода</b>\n'
        '\n'
        'Выберите карту, привязанную на Playerok:'
    ),
    "wd_err_phone": 'Не похоже на российский номер. Пример: <code>+79001234567</code>',
    "wd_enter_phone": (
        '📱 На сайте нет сохранённого номера для СБП.\n'
        'Напишите номер телефона, привязанный к банку (например: <code>+79001234567</code>):'
    ),
    "wd_err_bank_not_found": 'Банк не найден — попробуйте другое название.',
    "wd_enter_bank": '🔍 Напишите часть названия банка (например: <code>альфа</code>):',
    "wd_choose_bank": (
        '🏦 <b>Банк получателя (СБП)</b>\n'
        '\n'
        'Выберите банк или найдите его по названию:'
    ),
    "wd_btn_bank_search": '🔍 Найти другой банк',
    "wd_btn_repeat": '⚡ Последний: {label}',
    "wd_site_only": '<i>только на сайте</i>',
    "wd_methods_header": '<b>Способы</b> (комиссия · лимиты):',
    "wd_available": '📤 Доступно к выводу: <b>{amount}</b>',
    "wd_title": '💳 <b>Баланс</b>',
    "btn_withdraw": '💳 Баланс',
    "wd_balance": '💰 Баланс: <b>{amount}</b>',
    "wd_btn_topup": '➕ Пополнить',
    "wd_btn_withdraw": '💸 Вывод',
    "wd_out_title": '💸 <b>Вывод</b>',
    "wd_history_header": '<b>Выводы</b> {first}–{last} из {total}:',
    "wd_history_empty": 'Выводов пока не было.',
    "wd_btn_method": '💸 Вывод: {name}',
    # --- Пополнение баланса ---
    "tp_title": '➕ <b>Пополнение баланса</b>',
    "tp_methods_header": '<b>Способы</b> (сумма от – до):',
    "tp_fee_note": '<i>Комиссию шлюз добавит к сумме — точную сумму к оплате бот покажет перед оплатой.</i>',
    "tp_choose_submethod": '➕ <b>Пополнение · {method}</b>\n\nВыберите, чем платить:',
    "tp_amount_prompt": (
        '➕ <b>Пополнение · {method}</b>\n\n'
        'Сколько зачислить на баланс? Напишите сумму целым числом в рублях, например: <code>500</code>\n'
        'Можно от {min} до {max}.'
    ),
    "tp_err_amount": 'Напишите сумму целым числом в рублях, например: <code>500</code>',
    "tp_err_min": 'Меньше минимальной суммы для этого способа ({min}).',
    "tp_err_max": 'Больше максимальной суммы для этого способа ({max}).',
    "tp_err_create": 'Playerok не создал платёж: {error}',
    "tp_err_gone": 'Этот способ пополнения сейчас недоступен на Playerok.',
    "tp_err_no_payment": 'Платёж не найден — создайте новый: «💳 Баланс» → «➕ Пополнить».',
    "tp_payment": (
        '➕ <b>Пополнение на {amount}</b> · {method}\n'
        '{pay}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '📱 С телефона — «🏦 Оплатить в приложении банка»: откроется банк с готовой суммой.\n'
        '💻 С компьютера — «🔗 Страница оплаты»: там QR-код.\n\n'
        'Бот сам увидит зачисление и пришлёт «✅ Баланс пополнен».'
    ),
    "tp_to_pay": '💳 К оплате с комиссией: <b>{amount}</b>',
    "tp_to_pay_unknown": '💳 Сумму к оплате с комиссией покажет страница оплаты.',
    "tp_btn_bank": '🏦 Оплатить в приложении банка',
    "tp_btn_page": '🔗 Страница оплаты',
    "tp_btn_check": '🔄 Проверить оплату',
    "tp_not_yet": 'Оплата пока не поступила. Если вы уже заплатили — подождите минуту.',
    "tp_failed_alert": 'Платёж не прошёл. Создайте новый: «➕ Пополнить».',
    "tp_done": '✅ <b>Баланс пополнен на {amount}</b> · {method}\n💰 Баланс: <b>{balance}</b>',
    "tp_failed": '❌ <b>Пополнение на {amount} не прошло</b>\nДеньги не списаны или вернутся — создайте новый платёж.',
    "ld_failed": '⚠️ Не удалось загрузить сделки: {error}',
    "ld_offline": (
        '⚠️ Playerok не подключён.\n'
        'Раздел «Последние сделки» доступен в онлайн-режиме.'
    ),
    "ld_btn_refresh": '🔄 Обновить',
    "ld_page": '<i>📄 Стр. {page}</i>',
    "ld_empty": 'Продаж пока нет.',
    "ld_entry": (
        '📂 <b>Раздел:</b> {section}\n'
        '🎁 <b>Лот:</b> {item}\n'
        '👤 <b>Покупатель:</b> {buyer} | 💰 <b>Цена:</b> {price}\n'
        '{state}{date}'
    ),
    "ld_date": '\n🗓 {date}',
    "ld_title": '🕒 <b>Последние сделки</b>',
    "ld_review": ' · ⭐ {rating}',
    "ld_state_unknown": '❔ {status}',
    "ld_state_problem": '⚠️ Проблема в сделке',
    "ld_state_rolled_back": '↩️ Возврат',
    "ld_state_auto": '✅ Завершено автоматически',
    "ld_state_confirmed": '✅ Завершено',
    "ld_state_sent": '⏳ Не подтвердил',
    "ld_state_paid": '💰 Оплачено, ждёт выдачи',
    "btn_deals_in_work": '⏳ Сделки в работе',
    "dw_btn_count": '⏳ Сделки в работе ({count})',
    "dw_title": '⏳ <b>Сделки в работе: {count}</b>',
    "dw_empty": 'Всё подтверждено, споров нет.',
    "dw_syncing": '<i>Сверяюсь с Playerok — нажмите «🔄 Обновить» через пару секунд.</i>',
    "dw_entry": (
        '{n}. <b>{item}</b>\n'
        '📂 {section}\n'
        '👤 {buyer} · 💰 {price}\n'
        '🕒 {date}{problem}'
    ),
    "dw_problem": ' · ⚠️ Спор',
    "dw_offline": '⚠️ Playerok не подключён. Раздел «Сделки в работе» доступен в онлайн-режиме.',
    "dw_card_title": '⏳ <b>Сделка в работе</b>',
    "dw_card_done_title": '✅ <b>Выдача подтверждена</b>',
    "dw_card": (
        '🎁 <b>Лот:</b> {item}\n'
        '📂 <b>Раздел:</b> {section}\n'
        '👤 <b>Покупатель:</b> {buyer} | 💰 <b>Цена:</b> {price}\n'
        '🕒 <b>Оплачена:</b> {date}\n'
        '🆔 <code>{chat_id}</code>'
    ),
    "dw_card_problem": '⚠️ <b>Открыт спор</b>',
    "dw_card_sent": '✅ Выдача подтверждена, ждём решения спора',
    "dw_btn_confirmed": '✅ Подтверждено',
    "dw_btn_give": '📦 Выдать',
    "dw_btn_given": '📦 Выдано',
    "dw_btn_confirm": '✅ Подтвердить',
    "dw_btn_refund": '↩️ Возврат',
    "dw_btn_refund_yes": '✅ Вернуть',
    "dw_refund_confirm": (
        '↩️ <b>Вернуть деньги покупателю?</b>\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '🎁 <b>Лот:</b> {item}\n'
        '👤 <b>Покупатель:</b> {buyer}\n'
        '💰 <b>Сумма:</b> {price}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        'Сделка будет отменена, деньги вернутся покупателю. Отменить возврат нельзя.'
    ),
    "dw_card_refunded_title": '↩️ <b>Деньги возвращены</b>',
    "dw_refund_failed": 'Playerok не оформил возврат: {error}',
    "dw_btn_find": '🔎 Найти по ID',
    "dw_find_prompt": (
        '🔎 <b>Поиск сделки</b>\n\n'
        'Отправьте ID сделки — его можно скопировать из уведомления («🆔 ID сделки»). '
        'Подойдёт и ID чата из карточки сделки.'
    ),
    "dw_find_bad": 'Не вижу ID — нужен вида 1f1d6faf-6864-6a00-726e-34195bd780d6.',
    "dw_find_not_found": 'Сделка с таким ID не найдена.',
    "dw_find_purchase": 'Это ваша покупка, а не продажа.',
    "dw_card_closed_title": '🤝 <b>Сделка завершена</b>',
    "deal_btn_card": '📋 Карточка сделки',
    "dw_gone": 'Этой сделки уже нет в работе.',
    "dw_already_sent": 'Выдача по этой сделке уже подтверждена — ждём решения спора.',
    "dw_give_ok": '📦 Товар отправлен покупателю в чат сделки.',
    "dw_give_none": '📦 Автовыдача для этого лота не настроена.',
    "dw_give_empty": '📦 Склад этого лота пуст.',
    "dw_give_given": '📦 Товар по этой сделке уже выдан.',
    "dw_give_no_chat": '⚠️ Не удалось найти чат сделки.',
    "dw_give_failed": '❌ Товар не отправлен: {error}\nПозиция возвращена на склад.',
    "btn_close": "❌ Закрыть",
    "cancelled": "Действие отменено.",
    "btn_cancel": "Отмена",

    # --- Главное меню ---
    "menu_title": (
        "🐦 <b>FixerPlayerok</b>\n\n"
        "👤 Аккаунт: <b>{username}</b>\n"
        "💰 Баланс: <b>{balance}</b>\n"
        "📩 Новые сообщения: <b>{unread_messages}</b>\n"
        "⏱ Аптайм: <b>{uptime}</b>"
    ),
    "menu_section_toggles": "🎛 Глобальные переключатели",
    "menu_section_profile": "👤 Профиль",
    "pf_title": '👤 <b>Профиль</b>',
    "pf_name": '👤 <b>{username}</b>',
    "pf_id": '🆔 <code>{id}</code>',
    "pf_email": '📪 {email}',
    "pf_rating": '⭐ Рейтинг: <b>{rating}</b> · 💬 Отзывов: <b>{reviews}</b>',
    "pf_verified_yes": '✅ Верифицирован',
    "pf_verified_no": '☑️ Не верифицирован',
    "pf_blocked": '⛔ <b>Аккаунт заблокирован</b>',
    "pf_blocked_until": '⛔ <b>Заблокирован до {until}</b>',
    "pf_created": '🗓 На Playerok с {date}',
    "pf_balance": '💰 Баланс: <b>{value}</b>',
    "pf_available": '・ 👜 Доступно: {value}',
    "pf_withdrawable": '・ 💸 К выводу: {value}',
    "pf_pending": '・ ⌛ В обработке: {value}',
    "pf_frozen": '・ ❄️ Заморожено: {value}',
    "pf_items": '📦 Лоты: в продаже <b>{active}</b> · сняты и истекли <b>{inactive}</b>',
    "pf_sales": '🛒 Продажи: <b>{total}</b> · ✅ завершено {done} · ⏳ в работе {active} · ↩️ возвратов {refund}',
    "pf_purchases": '🛍 Покупки: <b>{total}</b>',
    "pf_failed": '⚠️ Не удалось загрузить профиль: {error}',
    "pf_offline": '⚠️ Playerok не подключён. Профиль доступен в онлайн-режиме.',
    "menu_section_autoraise": "🤖 Автоподнятие",
    "up_title": '🤖 <b>Автоподнятие</b> {status} · {time}',
    "up_title_short": '🤖 <b>Автоподнятие</b>',
    "up_on": '🟢 Включено',
    "up_off": '🔴 Выключено',
    "up_day": '☀️ День',
    "up_night": '🌙 Ночь',
    "up_allday": '🕒 Сутки',
    "up_mode_position_line": '📊 Режим: по позиции — держать в топ-<b>{position}</b>',
    "up_check_line": '⏱️ Проверка: раз в {check}',
    "up_cooldown_line": '🕒 Кулдаун: {cooldown}',
    "up_streak_line": '🔁 Проверок подряд: {streak}',
    "up_limit_value": 'Лимит {limit}',
    "up_no_limit_cap": 'Без лимита',
    "up_mode_interval_line": '⏰ Режим: по интервалу — раз в <b>{interval}</b>',
    "up_next_run": '⏭ Следующее поднятие: {time}',
    "up_night_pos": 'топ-{position}',
    "up_night_int": 'раз в {interval}',
    "up_night_line": '🌙 Ночь {start}–{end}: {value} | {limit}',
    "up_spent_line": '💸 Потрачено {window}: <b>{spent}</b> | {limit}',
    "up_reserve_line": '💰 Неснижаемый остаток: {reserve}',
    "up_no_limit": 'без лимита',
    "up_no_items": 'Лоты не отмечены — нажмите «🛍 Лоты».',
    "up_positions_head": '📊 <b>Позиции</b>',
    "up_checked_at": '(проверено в {time})',
    "up_items_head": '🛍 <b>Отмеченные лоты</b>',
    "up_item_ok": '{pos} место ✅',
    "up_item_low": '{pos} место ⬆️ ({streak} из {need})',
    "up_item_unchecked": 'ещё не проверен',
    "up_item_waiting": 'ждёт интервала',
    "up_item_not_premium": '⚠️ не премиум — поднять нельзя',
    "up_item_not_active": '⚠️ не в продаже',
    "up_item_not_found": '⚠️ лот не найден',
    "up_item_error": '⚠️ не удалось проверить',
    "up_hint": '<i>Поднимаются только отмеченные премиум-лоты. Цена поднятия — по цене лота (9–75 ₽).</i>',
    "up_btn_on": '🟢 Включено',
    "up_btn_off": '🔴 Выключено',
    "up_btn_mode_position": '📊 Режим: по позиции',
    "up_btn_mode_interval": '⏰ Режим: по интервалу',
    "up_btn_pos": '📊 Место: {value}',
    "up_btn_chk": '⏱ Проверка: {value}',
    "up_btn_cd": '🕒 Кулдаун: {value}',
    "up_btn_streak": '🔁 Подряд: {value}',
    "up_btn_int": '⏰ Интервал: {value}',
    "up_btn_dl": '☀️ Лимит днём: {value}',
    "up_btn_dl_all": '💸 Лимит в сутки: {value}',
    "up_btn_res": '💰 Остаток: {value}',
    "up_btn_night_on": '🌙 Ночной режим: включён',
    "up_btn_night_off": '🌙 Ночной режим: выключен',
    "up_btn_nf": '🌙 С: {value}',
    "up_btn_nt": '🌅 По: {value}',
    "up_btn_npos": '🌙 Место ночью: {value}',
    "up_btn_nint": '🌙 Интервал ночью: {value}',
    "up_btn_nl": '🌙 Лимит ночью: {value}',
    "up_btn_lots": '🛍 Лоты ({count})',
    "up_in_pos": 'Место, ниже которого лот поднимается (от {lo} до {hi}).\nСейчас: <b>{current}</b>',
    "up_in_npos": 'Место ночью, ниже которого лот поднимается (от {lo} до {hi}).\nСейчас: <b>{current}</b>',
    "up_in_chk": 'Как часто проверять места (в минутах от {lo} до {hi}).\nСейчас: <b>{current}</b>',
    "up_in_cd": 'Не поднимать один лот чаще, чем раз в N минут.\nОт {lo} до {hi}; 0 — без кулдауна.\nСейчас: <b>{current}</b>',
    "up_in_int": 'Интервал поднятия в минутах (от {lo} до {hi}).\nСейчас: <b>{current}</b>',
    "up_in_nint": 'Время ночного интервала (от {lo} до {hi}).\nСейчас: <b>{current}</b>',
    "up_in_dl": 'Лимит трат на поднятия.\nДнём, или в сутки без ночного режима ₽ (0 — без лимита).\nСейчас: <b>{current}</b>',
    "up_in_nl": 'Лимит трат на поднятия ночью (0 ₽ — без лимита).\nСейчас: <b>{current}</b>',
    "up_in_res": 'Неснижаемый остаток баланса, ₽.\nБот не поднимает лот, если после списания на балансе останется меньше этой суммы. Это не лимит трат: лимит считает, сколько потрачено на поднятия, а остаток защищает деньги на балансе — например, отложенные на вывод.\n0 — можно тратить весь баланс.\nСейчас: <b>{current}</b>',
    "up_in_nf": 'Начало ночи (ЧЧ:ММ).\nСейчас: <b>{current}</b>',
    "up_in_nt": 'Конец ночи (ЧЧ:ММ).\nСейчас: <b>{current}</b>',
    "up_err_number": 'Нужно целое число.',
    "up_err_range": 'Число должно быть от {lo} до {hi}.',
    "up_err_time": 'Время в формате ЧЧ:ММ, например 23:00.',
    "up_refreshing": '🔄 Запрашиваю места у Playerok…',
    "up_lots_title": '🛍 <b>Лоты для автоподнятия</b>',
    "up_lots_hint": 'Нажмите на лот, чтобы отметить (✅) или снять отметку (▫️). Показаны активные премиум-лоты.\n⚙️ — настройки автоподнятия этого лота (🛠 — у лота уже свои настройки).',
    "up_lots_empty": 'Активных премиум-лотов нет.',
    "up_lots_regular": '<i>Обычных лотов не показано: {count} — их поднять нельзя.</i>',
    "up_lots_failed": '⚠️ Список лотов не загрузился: {error}',
    "up_lot_not_premium": 'Этот лот не премиум или не в продаже — его поднять нельзя.',
    "up_offline": '⚠️ Playerok не подключён. Список лотов доступен в онлайн-режиме.',
    "ul_title": '🤖 <b>Автоподнятие лота</b> {status} · {time}',
    "ul_name": '🎁 {name}',
    "ul_settings_own": '🛠 Настройки: свои (копия общих, дальше независимы)',
    "ul_settings_shared": '⚙️ Настройки: общие — первое же изменение создаст для лота свою копию',
    "ul_module_off": '⚠️ Автоподнятие выключено в общих настройках — лот не поднимается.',
    "ul_not_premium": '⚠️ Лот не премиум или не в продаже — автоподнятие для него не сработает.',
    "ul_now_line": '📍 Сейчас: {status}',
    "ul_hint": '<i>Любое изменение создаёт для лота собственные настройки. Общий лимит трат и общий неснижаемый остаток действуют на все лоты сразу.</i>',
    "ul_btn_on": '🟢 Автоподнятие лота: вкл',
    "ul_btn_off": '🔴 Автоподнятие лота: выкл',
    "ul_btn_drop": '↩️ Вернуть общие настройки',
    "ul_input_head": '🤖 <b>Автоподнятие лота</b>\n🎁 {name}',
    "ul_dropped": 'Лот снова работает по общим настройкам.',
    "ul_lot_gone": 'Лот не найден или не загрузился — проверьте связь с Playerok.',
    "raise_limit_scope_lot": '🎁 <b>Лот:</b> {item}\n',
    "menu_section_stats": "📈 Статистика",
    "menu_section_autodelivery": "📦 Авто-выдача",
    "menu_section_autoresponse": "⌨️ Быстрые ответы",
    "menu_section_blacklist": "🚫 Чёрный список",
    "menu_section_notifications": "🔔 Уведомления",
    "menu_section_plugins": "🧩 Модули",
    "menu_section_settings": "⚙️ Настройки",
    "btn_reply_menu": "Меню",
    "module_autodelivery": "Авто-выдача",
    "module_autoraise": "Автоподнятие",
    "module_online": "Вечный онлайн",
    "menu_balance_aged": "{balance} <i>(🕓 {age})</i>",
    "age_minutes": "{n} мин назад",
    "age_hours": "{n} ч назад",
    "age_days": "{n} дн назад",
    "module_digest": "Сводка дня",
    "module_night": 'Ночное сообщение',
    "night_btn_text": '✏️ Текст',
    "night_btn_reset": '↩️ Текст по умолчанию',
    "night_tz_server": 'пояс сервера — задайте [digest] timezone',
    "night_text_view": '🌙 <b>{title}</b>\n\n{about}\n\n<blockquote>{text}</blockquote>\n\nПришлите новый текст сообщением. {placeholders}',
    "night_texts_menu": '🌙 <b>Ночные сообщения</b>\nНочь: <b>{start}</b>–<b>{end}</b> ({tz})\n\n🛒 <b>После покупки</b> — в чат сделки, если лот оплатили ночью:\n<blockquote>{buy}</blockquote>\n\n💬 <b>Ответ на сообщение</b> — если покупатель пишет ночью (по любой сделке), не чаще раза в час на чат:\n<blockquote>{reply}</blockquote>',
    "night_btn_edit_buy": '✏️ После покупки',
    "night_btn_edit_reply": '✏️ Ответ на сообщение',
    "night_kind_buy_title": 'Ночное сообщение после покупки',
    "night_kind_buy": 'Покупатель, оплативший лот с <b>{start}</b> до <b>{end}</b> ({tz}), получит в чате сделки это сообщение (через пару секунд после товара):',
    "night_kind_reply_title": 'Ночной ответ на сообщение',
    "night_kind_reply": 'Если покупатель пишет вам с <b>{start}</b> до <b>{end}</b> ({tz}) — по старой или новой сделке, — бот ответит этим сообщением. Одному покупателю — не чаще раза в час:',
    "night_placeholders_buy": 'Можно вставить <code>$username</code> — ник покупателя и <code>$item</code> — название лота.',
    "night_placeholders_reply": 'Можно вставить <code>$username</code> — ник покупателя.',
    "night_text_saved": '✅ Текст ночного сообщения сохранён.',
    "night_text_empty": 'Пришлите текст сообщения (не пустой и не команду).',
    "night_text_too_long": 'Слишком длинно: не больше {limit} символов.',
    "module_toggled_on": "Модуль «{module}» включён.",
    "module_toggled_off": "Модуль «{module}» выключен.",

    # --- Глобальные переключатели ---
    "gl_placeholder": "➖",
    "gl_title": "🎛 <b>Глобальные переключатели</b>\n\nНажмите на модуль, чтобы включить или выключить его:",
    "gl_btn_read_all": "📖 Прочитать все",
    "gl_btn_read_all_n": "📖 Прочитать все ({count})",

    # --- «📖 Прочитать все» ---
    "ra_searching": "⏳ Ищу чаты с непрочитанными сообщениями…",
    "ra_confirm": (
        "📖 <b>Прочитать все</b>\n\n"
        "Чаты с непрочитанными сообщениями: <b>{count}</b>\n"
        "{chats}\n\n"
        "Отметить их прочитанными? В Playerok это не отменить."
    ),
    "ra_more": "…и ещё {count}",
    "ra_btn_go": "✅ Прочитать",
    "ra_btn_cancel": "❌ Отмена",
    "ra_progress": "⏳ Отмечаю прочитанными… {done}/{total}",
    "ra_done": "✅ Отмечено прочитанными чатов: <b>{count}</b>.",
    "ra_done_partial": "✅ Отмечено прочитанными: <b>{ok}</b> из {total}.\n⚠️ Не удалось: {failed} — см. лог.",
    "ra_none": "✅ Непрочитанных сообщений нет.",
    "ra_busy": "⏳ Уже отмечаю чаты прочитанными — подождите.",
    "ra_offline": "⚠️ Playerok не подключён.",
    "ra_search_failed": "⚠️ Не удалось получить список чатов от Playerok, см. лог.",

    # --- Время сводки дня ---
    "dg_btn_time": "🕒 {time}",
    "dg_time_view": (
        "🕒 <b>Время сводки дня</b>\n\n"
        "Сейчас: <b>{time}</b> ({tz})\n\n"
        "Пришлите новое время сообщением, например <code>20:30</code>."
    ),
    "dg_time_module_off": "<i>Сводка сейчас выключена — включите «Сводку дня», чтобы она приходила.</i>",
    "dg_time_saved": "✅ Сводка будет приходить в <b>{time}</b>.",
    "dg_time_bad": "Не понял время. Формат ЧЧ:ММ, например 20:30.",

    # --- Статистика ---
    "st_title": (
        '📈 <b>Статистика продаж</b>\n'
        '<i>по данным Playerok, последние 7 дней</i>\n'
    ),
    "digest_stocks_block": (
        '\n'
        '\n'
        '📦 Остатки складов авто-выдачи:\n'
        '{stocks}'
    ),
    "st_offline": (
        '⚠️ Playerok не подключён.\n'
        'Статистика и сводка доступны в онлайн-режиме.'
    ),
    "st_failed": '⚠️ Не удалось загрузить историю продаж с Playerok: {error}',
    "st_line_refunds": ' · ↩️ {count} ({amount})',
    "st_line": '• {day}: <b>{count}</b> шт. · {gross} (на руки {net})',
    "st_empty": 'За последние 7 дней продаж не было.',
    "st_total_week": 'За 7 дней: <b>{count}</b> шт. · <b>{gross}</b> (на руки {net})',
    "st_total_month": 'За 30 дней: <b>{count}</b> шт. · <b>{gross}</b> (на руки {net})',

    # --- Автовыдача: склады и лоты ---
    "ad_title": "📦 <b>Автовыдача</b>",
    "ad_module_off": "🔴 Модуль автовыдачи выключен — товар не выдаётся («Глобальные переключатели»).",
    "ad_no_stocks": "Складов пока нет. Создайте склад, затем привяжите к нему лоты: «🛍 Товары» → лот → «📦 Автовыдача».",
    "ad_stock_label": "Склад {number} ({name})",
    "ad_stock_line": "📦 <b>{label}</b> — {left}",
    "ad_stock_line_lot": "🎁 {name}",
    "ad_stock_line_no_lots": "<i>лотов нет</i>",
    "ad_hint": "Привязать лот: склад → «➕ Добавить лот» или «🛍 Товары» → лот → «📦 Автовыдача».",
    "ad_left": "{count} шт.",
    "ad_btn_new_stock": "➕ Новый склад",
    "ad_stock_title": (
        "📦 <b>{name}</b>\n"
        "Тип: {kind}\n"
        "Остаток: <b>{left}</b>\n"
        "Снимать с продажи, когда склад пуст: {deactivate}"
    ),
    "ad_kind_normal": "обычный",
    "ad_kind_infinite": "♾ бесконечный — одна позиция каждому покупателю",
    "ad_stock_lots": "Лоты ({count}):",
    "ad_stock_no_lots": "Лотов пока нет — «➕ Добавить лот».",
    "ad_lot_line": "• {mark}{name}",
    "ad_infinite_many": "⚠️ На складе позиций: {count} — выдаваться будет только первая.",
    "ad_btn_view": "👀 Показать склад",
    "ad_btn_refill": "➕ Пополнить",
    "ad_btn_set_item": "✏️ Задать позицию",
    "ad_btn_infinite": "♾ Бесконечный: {state}",
    "ad_btn_deactivate": "🛑 Автоснятие: {state}",
    "ad_btn_delete_stock": "🗑 Удалить склад",
    "ad_btn_add_lot": "➕ Добавить лот",
    "ad_add_lot_title": (
        "➕ <b>Добавить лот: {stock}</b>\n\n"
        "Выберите лот. Лот без склада начнёт выдаваться отсюда автоматически (склад станет основным). "
        "Лоту, у которого склад уже есть, этот склад добавится как доп. — выдача с него вручную.\n"
        "✅ — основной здесь, ➕ — доп. здесь, 📦N — основной склад N."
    ),
    "ad_add_lot_empty": "Лотов на Playerok не найдено.",
    "ad_lot_added": "✅ Лот привязан: {name}",
    "ad_lot_already": "Этот лот уже выдаётся с этого склада.",
    "ad_lot_already_extra": "Этот склад уже доп. у этого лота.",
    "ad_lot_added_extra": "➕ Склад добавлен как доп. для лота: {name}. Выдача с него — вручную, «📦 Выдать доп.».",
    "ad_stock_line_extra_lot": "➕ {name} <i>(доп.)</i>",
    "ad_stock_extra_lots": "➕ Доп. склад для лотов ({count}) — выдача вручную:",
    "ad_lot_extras": "➕ Доп. склады — выдача вручную («📦 Выдать доп.»):",
    "ad_lot_extra_line": "• {stock} ({left})",
    "ad_btn_open_extra": "➕ {stock}",
    "ad_btn_remove_extra": "✖️ Убрать",
    "ad_btn_add_extra": "➕ Доп. склад",
    "ad_choose_extra": (
        "Выберите доп. склад. С него товар выдаётся только вручную — кнопкой «📦 Выдать доп.» "
        "под «Новой сделкой» и в «⏳ Сделках в работе». Автовыдача остаётся с основного склада."
    ),
    "ad_extra_added": "➕ Доп. склад добавлен: {stock}.",
    "ad_extra_removed": "✖️ Доп. склад убран: {stock} (склад и позиции остались).",

    "ad_delete_confirm": (
        "🗑 Удалить {name}?\n"
        "Отвяжется лотов (основной склад): {lots}. Убирается как доп. у лотов: {extra}.\n"
        "Файл с позициями останется на диске: <code>{file}</code>"
    ),
    "ad_btn_delete_yes": "✅ Удалить",
    "ad_stock_deleted": "🗑 Склад «{name}» удалён.",
    "ad_stock_missing": "Склад не найден (возможно, конфиг изменился). Откройте раздел заново.",
    "ad_enter_stock_name": (
        "➕ <b>Новый склад</b>\n\n"
        "Отправьте название склада, например «Gemini 18 мес». Его видите только вы."
    ),
    "ad_btn_name_as_lot": "📝 Назвать как лот",
    "ad_bad_stock_name": "Нужно название текстом, до 60 символов.",
    "ad_stock_exists": "Склад «{name}» уже есть — выберите другое название.",
    "ad_stock_created": "✅ Склад «{name}» создан.",
    "ad_send_items": (
        "➕ <b>Пополнение склада «{name}»</b> — сейчас {left}\n\n"
        "Отправьте позицию сообщением: <b>всё сообщение целиком</b> — со всеми строками "
        "и пояснениями — станет одной позицией, его и получит покупатель.\n"
        "Позиции можно отправлять по одной подряд, затем «✅ Готово».\n\n"
        "Несколько позиций одним сообщением — разделите строкой <code>---</code>.\n"
        "Файл <code>.txt</code> — одна строка = одна позиция (или блоки через <code>---</code>)."
    ),
    "ad_send_infinite": (
        "✏️ <b>Позиция склада «{name}»</b>\n\n"
        "Отправьте текст, который получит каждый покупатель (можно в несколько строк). "
        "Он заменит текущую позицию."
    ),
    "ad_items_added": "✅ Добавлено позиций: <b>{count}</b>. Теперь на складе: <b>{left}</b>",
    "ad_item_added": "✅ Добавлена позиция {number}:\n<code>{value}</code>",
    "ad_item_set": "✅ Позиция сохранена.",
    "ad_no_items": "В сообщении нет ни одной позиции.",
    "ad_bad_file": "Нужен текстовый файл .txt.",
    "ad_view_title": "👀 <b>{name}</b> — позиций: <b>{total}</b>",
    "ad_view_empty": "Склад пуст.",
    "ad_btn_delete_items": "🗑 Удалить позицию",
    "ad_delete_prompt": "🗑 Отправьте номер позиции, которую удалить, например <code>4</code>. Можно по одной подряд.",
    "ad_item_deleted": "🗑 Удалена позиция {number}: <code>{value}</code>",
    "ad_bad_number": "Нужен номер позиции от 1 до {total}.",
    "ad_item_gone": "Позиции {number} уже нет на складе (её выдали или удалили) — список обновлён.",
    "ad_btn_done": "✅ Готово",
    "ad_lot_title": "📦 <b>Автовыдача лота</b>\n🎁 {name}",
    "ad_lot_on": "Статус: 🟢 включена — {stock} ({left})",
    "ad_lot_off": "Статус: 🔴 выключена",
    "ad_warn_module": "⚠️ Модуль автовыдачи выключен — товар не выдаётся («Глобальные переключатели»).",
    "ad_warn_status": "⚠️ Лот сейчас не продаётся: {status}.",
    "ad_warn_comment": (
        "⚠️ У лота заполнен «Комментарий» — Playerok покажет его покупателю и без бота. "
        "Если там тот же товар, покупатель получит его дважды."
    ),
    "ad_btn_enable": "🟢 Включить",
    "ad_btn_disable": "🔴 Выключить",
    "ad_btn_change_stock": "🔁 Сменить склад",
    "ad_btn_open_stock": "📦 {stock}",
    "ad_choose_stock": "Выберите склад для лота или создайте новый:",
    "ad_lot_enabled": "✅ Автовыдача включена: {stock}.",
    "ad_lot_disabled": "🔴 Автовыдача выключена (склад и позиции остались).",
    "ad_lot_not_found": "Лот не найден на Playerok.",
    "ad_legacy_title": (
        "📦 <b>Лот «{name}»</b>\n"
        "Привязан к складу «{stock}» по названию, на витрине не найден."
    ),
    "ad_btn_unbind": "🔗 Отвязать",
    "ad_offline": "⚠️ Playerok не подключён — лот не загрузить.",
    "it_btn_autodelivery": "📦 Автовыдача",
    "adn_btn_give": "📦 Выдать со склада",
    "adn_btn_again": "🔁 Выдать ещё раз",
    "adn_btn_done": "✅ Выдано",
    "adn_reason_empty": "склад «{stock}» пуст",
    "adn_reason_twin": (
        "лот похож на привязанный к складу «{stock}», но это другая карточка — "
        "привяжите её: «🛍 Товары» → лот → «📦 Автовыдача»"
    ),
    "adn_reason_no_chat": "не найден чат сделки",
    "adn_reason_network": "нет связи с Playerok (<code>{error}</code>)",
    "adn_reason_failed": "Playerok не принял сообщение (<code>{error}</code>)",
    "adn_given": "✅ Товар выдан вручную.",
    "adn_marked": "✅ Отмечено: покупатель получил товар.",

    # --- Быстрые ответы ---
    "ar_title": "⌨️ <b>Быстрые ответы</b>\n\nЗаготовки для покупателей: напишите в чат <code>!!команда</code> — уйдёт текст ответа.\n\nКоманды:",
    "ar_no_commands": "Пока нет ни одной команды.",
    "ar_btn_add": "➕ Добавить команду",
    "ar_command_view": "Команда: <code>{command}</code>\n\nОтвет:\n{response}",
    "ar_btn_delete": "🗑 Удалить",
    "ar_btn_edit": "✏️ Изменить ответ",
    "ar_enter_new_response": "Пришлите новый текст ответа для команды <code>{command}</code>.",
    "ar_edited": "✅ Ответ для <code>{command}</code> обновлён.",
    "ar_enter_command": "Отправьте команду (например <code>!!привет</code>):",
    "ar_enter_response": "Отправьте текст ответа. Переменные: <code>$username</code>, <code>$chat_id</code>, <code>$date</code>, <code>$time</code>.",
    "ar_added": "✅ Команда <code>{command}</code> добавлена.",
    "ar_deleted": "🗑 Команда <code>{command}</code> удалена.",
    "ar_missing": "Команда не найдена (возможно, конфиг изменился). Откройте раздел заново.",

    # --- Чёрный список ---
    "bl_title": (
        '🚫 <b>Чёрный список</b>\n'
        '\n'
        'О покупках этих покупателей приходит предупреждение. После первой сделки бот запоминает ID покупателя — смена ника не поможет.\n'
        'Нажмите на ник, чтобы убрать из списка:'
    ),
    "bl_empty": "Чёрный список пуст.",
    "bl_btn_add": "➕ Добавить ник",
    "bl_enter_username": "Отправьте ник покупателя Playerok (без учёта регистра):",
    "bl_added": "🚫 <code>{username}</code> добавлен в чёрный список.",
    "bl_already": "<code>{username}</code> уже в чёрном списке.",
    "bl_removed": "✅ {username} убран из чёрного списка.",
    "bl_missing": "Ник не найден (возможно, список изменился). Откройте раздел заново.",

    # --- Сводка дня ---
    "digest_text": (
        '📊 <b>Сводка за {date}</b>\n'
        '\n'
        '🛒 Продаж: <b>{sales}</b>\n'
        '💰 Выручка: <b>{revenue}</b> (на руки {net})\n'
        '↩️ Возвратов: <b>{refunds}</b>\n'
        '💳 Баланс: <b>{balance}</b>\n'
        '⏱ Аптайм: <b>{uptime}</b>{stocks}'
    ),
    "digest_stock_line": "• {name} — <b>{stock}</b>",
    "digest_unavailable": "Модуль сводки недоступен.",

    # --- Уведомления ---
    "nt_title": "🔔 <b>Уведомления</b>\n\nНажмите, чтобы переключить:",
    "nt_new_deal": "Новая сделка",
    "nt_delivery": "Выдача товара",
    "nt_new_message": "Новые сообщения",
    "nt_new_review": "Новые отзывы",
    "nt_deal_problem": "Проблемы в сделках",
    "nt_deal_confirmed": "Подтверждение сделок",
    "nt_deal_rolled_back": "Возвраты сделок",
    "nt_item_raised": "Поднятие лотов",
    "nt_insufficient_balance": "Поднятие: баланс и лимит",
    "nt_errors": "Ошибки",
    "nt_stock_empty": "Пустой склад",
    "nt_blacklist": "Сделки с ЧС",

    # --- Тексты уведомлений ---
    "notif_started": (
        "🐦 <b>FixerPlayerok запущен</b>\n"
        "👤 Аккаунт: <b>{username}</b>\n"
        "💰 Баланс: <b>{balance}</b>\n"
        "🌙 Пропущенные сделки: <b>{missed_deals}</b>\n"
        "📩 Новые сообщения: <b>{unread_messages}</b>\n"
        "🎛 Включено: {modules}"
    ),
    "notif_new_deal": (
        '🛒 <b>Новая сделка</b>\n'
        '\n'
        '📂 <b>Раздел:</b> {section}\n'
        '🎁 <b>Лот:</b> {item}\n'
        '👤 <b>Покупатель:</b> {buyer}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '💰 <b>Цена:</b> {price} ₽{autodelivery}\n'
        '🆔 <code>{chat_id}</code>'
    ),
    "menu_closed": '✖️ Меню закрыто.',
    "payout_line_balance": '💰 <b>Остаток:</b> {balance} ₽',
    "payout_line_date": '🕒 <b>Дата:</b> {date}',
    "payout_line_status": '📋 <b>Статус:</b> {status}',
    "payout_line_method": '🏦 <b>Способ:</b> {method}',
    "payout_line_amount": '💸 <b>Сумма:</b> <code>-{amount} ₽</code>',
    "notif_system_lot": (
        '\n'
        '\n'
        '🎁 <b>Лот:</b> {lot}'
    ),
    "notif_system_message": (
        '📢 <b>Уведомление Playerok</b>\n'
        '\n'
        '💬 {text}{lot}'
    ),
    "notif_place_deal_chat": '🛒 Чат с покупателем {buyer}',
    "notif_staff_finished": (
        '✅ <b>Чат завершён</b>\n'
        '{place}\n'
        '👤 {staff}'
    ),
    "notif_staff_started": (
        '👀 <b>Смотрим чат…</b>\n'
        '{place}\n'
        '👤 {staff}'
    ),
    "notif_support_message": (
        '🛟 <b>Поддержка Playerok</b>\n'
        '👤 {staff}\n'
        '\n'
        '💬 {text}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '<i>Ответ на сообщение, отвечает в чат поддержки</i>'
    ),
    "deal_confirm_offline": '⚠️ Playerok не подключён — подтвердить выдачу сейчас нельзя.',
    "deal_confirm_failed": '❌ Не удалось подтвердить выдачу: {error}',
    "deal_confirm_not_ready": '⏳ Playerok ещё не видит эту сделку. Нажмите «Подтвердить выдачу» ещё раз через минуту.',
    "deal_confirm_test": '✅ Выдача подтверждена (это тестовое уведомление — на Playerok ничего не отправлено).',
    "deal_confirm_ok": '✅ Выдача подтверждена.',
    "deal_btn_collapse": '➖ Свернуть',
    "deal_btn_confirm": '✅ Подтвердить выдачу',
    "deal_btn_confirm_short": '✅ Подтвердить',
    "deal_btn_extra": '📦 Выдать доп.',
    # --- Выдача с доп. склада (под «Новой сделкой» и в «⏳ Сделках в работе») ---
    "dx_title": "📦 <b>Выдача с доп. склада</b>\n🎁 {item}\n👤 Покупатель: {buyer}",
    "dx_choose": "📦 <b>Выдать с доп. склада</b> — выберите склад:",
    "dx_confirm": (
        "📦 <b>Выдать с доп. склада?</b>\n"
        "Склад: {stock}\n"
        "Покупатель получит одну позицию в чат сделки."
    ),
    "dx_btn_yes": '✅ Выдать',
    "dx_btn_back": '↩️ Назад',
    "dx_sample_stock": "Склад 2 (Бонус) · 5 шт.",
    "dx_none": '📦 У лота этой сделки нет доп. склада.',
    "dx_ok": '📦 Отправлено покупателю со склада «{stock}».',
    "dx_empty": '📦 Доп. склад «{stock}» пуст.',
    "dx_failed": '❌ Не отправлено, позиция вернулась на склад: {error}',
    "dx_doubtful": '⚠️ Playerok не ответил, дошло ли — неизвестно. Позиция снята со склада (текст в логе) — проверьте чат сделки.',
    "dx_test": '📦 Это тестовое уведомление — покупателю ничего не отправлено.',
    "notif_new_deal_short": (
        '🛒 <b>Раздел:</b> {section}\n'
        '🎁 <b>Лот:</b> {item}\n'
        '👤 <b>Купил:</b> {buyer}\n'
        '💰 <b>Цена:</b> {price}\n'
        '🆔 <code>{chat_id}</code>'
    ),
    "notif_new_deal_autodelivery": (
        '\n'
        '🤖 <i>Авто-выдача активна</i>'
    ),
    "notif_delivery_ok": (
        "📦 <b>Товар выдан</b>\n\n"
        "📂 <b>Раздел:</b> {section}\n"
        "🎁 <b>Лот:</b> {item}\n"
        "📊 <b>Остаток на складе:</b> {stock}"
    ),
    "notif_delivery_failed": (
        "⚠️ <b>Товар не выдан</b>\n\n"
        "📂 <b>Раздел:</b> {section}\n"
        "🎁 <b>Лот:</b> {item}\n"
        "👤 <b>Покупатель:</b> {buyer}\n"
        "❓ <b>Причина:</b> {reason}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "Покупатель ждёт товар. «📦 Выдать со склада» — отправить позицию ещё раз."
    ),
    "notif_delivery_interrupted": (
        "⚠️ <b>Выдача прервалась</b>\n\n"
        "📂 <b>Раздел:</b> {section}\n"
        "🎁 <b>Лот:</b> {item}\n"
        "👤 <b>Покупатель:</b> {buyer}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "Бот перезапустился посреди выдачи: позиция уже снята со склада, но неизвестно, "
        "дошла ли она до покупателя. Проверьте чат сделки.\n"
        "«🔁 Выдать ещё раз» — отправить новую позицию, «✅ Выдано» — покупатель её получил."
    ),
    "notif_delivery_doubtful": (
        "⚠️ <b>Выдача под вопросом</b>\n\n"
        "📂 <b>Раздел:</b> {section}\n"
        "🎁 <b>Лот:</b> {item}\n"
        "👤 <b>Покупатель:</b> {buyer}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "{why} Позиция снята со склада и закреплена за этой сделкой — другому покупателю она не уйдёт.\n"
        "Проверьте чат сделки:\n"
        "«✅ Дошло» — покупатель получил товар;\n"
        "«🔁 Отправить ещё раз» — отправить ему эту же позицию;\n"
        "«↩️ Вернуть на склад» — товар не дошёл, вернуть позицию в начало склада."
    ),
    "adn_why_restart": "Бот перезапустился посреди выдачи.",
    "adn_why_no_answer": "Playerok не ответил на отправку (<code>{error}</code>), проверить чат не удалось.",
    "adn_btn_arrived": "✅ Дошло",
    "adn_btn_resend": "🔁 Отправить ещё раз",
    "adn_btn_restore": "↩️ Вернуть на склад",
    "adn_resent": "✅ Позиция отправлена покупателю ещё раз.",
    "adn_restored": "↩️ Позиция возвращена на склад «{stock}».",
    "adn_already_done": "Эта выдача уже завершена ({state}).",
    "adn_no_item": "Позиция по этой сделке в журнале не найдена.",
    "adn_resend_failed": "❌ Не отправлено: {error}\nПозиция по-прежнему закреплена за сделкой.",
    "adn_still_doubtful": "⚠️ Playerok снова не ответил — неизвестно, дошло ли. Проверьте чат сделки.",
    "dw_give_doubtful": (
        "⚠️ Playerok не ответил — неизвестно, дошёл ли товар. Позиция закреплена за сделкой, "
        "решение — в уведомлении «Выдача под вопросом»."
    ),
    "notif_stock_low": (
        "📉 <b>На складе мало товара</b>\n\n"
        "📦 <b>Склад:</b> {stock}\n"
        "📊 <b>Осталось:</b> {left} шт.\n\n"
        "Пополните склад, пока он не опустел."
    ),
    "msg_photo_one": '🖼 <i>Фото</i>',
    "msg_photo_many": '🖼 <i>Фото: {count}</i>',
    "notif_new_message": (
        '💌 <b>Сообщение от {username}!</b>\n'
        '💬:{text}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '🎁 <b>Лот:</b> {item}{deal}'
    ),
    "notif_deal_id_line": '\n🆔 <b>ID:</b> <code>{deal_id}</code>',
    "notif_payout": (
        '💳 <b>Выплата с баланса</b>\n'
        '\n'
        '{details}━━━━━━━━━━━━━━━━━━━\n'
        '💬 {text}'
    ),
    "notif_item_expiring": (
        "⏳ <b>Лот скоро снимут с продажи</b>\n\n"
        "🎁 <b>Лот:</b> {item}\n"
        "📂 <b>Раздел:</b> {section}\n"
        "💰 <b>Цена:</b> {price}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💬 {text}"
    ),
    "notif_item_expiring_soon_text": (
        "Ваш товар будет снят с продажи {until} — через {left}.\n\n"
        "Обновите премиум, чтобы продлить срок выставления"
    ),
    "it_btn_renew_premium": "⬆️ Обновить премиум",
    "nt_item_expiring": "Снимут через сутки",
    "test_item_expiring_soon": "⏳ Снимут через сутки",
    "left_hours": "{hours} ч",
    "left_hours_minutes": "{hours} ч {minutes} мин",
    "left_minutes": "{minutes} мин",
    "notif_item_expiring_plain": (
        "⏳ <b>Лот скоро снимут с продажи</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💬 {text}"
    ),
    "notif_support_in_deal_chat": (
        '🛟 <b>Поддержка в сделке</b>\n'
        '👤 {staff}\n'
        '\n'
        '🛒 <b>Покупатель:</b> {buyer}\n'
        '🎁 <b>Лот:</b> {item}\n'
        '\n'
        '💬 {text}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '<i>Ответ на сообщение, отвечает в чат сделки</i>'
    ),
    "notif_new_review": (
        "⭐ <b>Новый отзыв</b>\n\n"
        "👤 <b>Автор:</b> {author}\n"
        "⭐ <b>Оценка:</b> {rating}/5\n\n"
        "💬 {text}"
    ),
    "notif_deal_problem": (
        "⚠️ <b>Проблема в сделке</b>\n\n"
        "📂 <b>Раздел:</b> {section}\n"
        "🎁 <b>Лот:</b> {item}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "🆔 <b>ID сделки:</b> <code>{deal_id}</code>"
    ),
    "notif_deal_problem_resolved": (
        "✅ <b>Проблема решена</b>\n\n"
        "📂 <b>Раздел:</b> {section}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "🆔 <b>ID сделки:</b> <code>{deal_id}</code>"
    ),
    "notif_deal_confirmed": (
        "🤝 <b>Сделка подтверждена</b>\n\n"
        "📂 <b>Раздел:</b> {section}\n"
        "🎁 <b>Лот:</b> {item}\n"
        "👤 <b>Покупатель:</b> {buyer}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💰 <b>Цена:</b> {price} ₽\n"
        "🆔 <code>{chat_id}</code>"
    ),
    "notif_deal_rolled_back": (
        "↩️ <b>Сделка возвращена</b>\n\n"
        "📂 <b>Раздел:</b> {section}\n"
        "🎁 <b>Лот:</b> {item}"
    ),
    "notif_item_raised": (
        "⬆️ <b>Лот поднят</b>\n\n"
        "🎁 <b>Лот:</b> {item}\n"
        "📊 <b>Место:</b> {place}\n"
        "💸 <b>Списано:</b> {spent} ₽\n"
        "🧾 {budget}"
    ),
    "notif_insufficient_balance": (
        "💸 <b>Не хватает баланса на поднятие</b>\n\n"
        "🎁 <b>Лот:</b> {item}\n"
        "💰 <b>Нужно:</b> {price} ₽\n"
        "📊 <b>Доступно:</b> {available} ₽"
    ),
    "notif_raise_limit": (
        "🛑 <b>Лимит автоподнятия исчерпан</b>\n\n"
        "{scope}🧾 {budget}\n"
        "⏳ Следующее поднятие — после {until}"
    ),
    "raise_place": "{before} → 1",
    "raise_place_unknown": "по интервалу",
    "raise_budget_limit": "Потрачено {window}: <b>{total} ₽</b> из {limit} ₽",
    "raise_budget_free": "Потрачено {window}: <b>{total} ₽</b> (без лимита)",
    "raise_window_day": "днём",
    "raise_window_night": "ночью",
    "raise_window_all": "сегодня",
    "notif_error": (
        "🚨 <b>Ошибка Fixer</b>\n\n"
        "<pre>{error}</pre>"
    ),
    "notif_stock_empty": (
        "📭 <b>Склад пуст</b>\n\n"
        "📦 <b>Склад:</b> {stock}\n\n"
        "Пополните склад, чтобы автовыдача продолжила работать."
    ),
    "notif_stock_empty_paused": "⏸ Лоты этого склада сняты с продажи, чтобы их не покупали без товара. Пополните склад и верните лоты в «🛍 Товарах».",
    "notif_item_expired": (
        "⌛ <b>Лот снят с продажи</b>\n\n"
        "🎁 <b>Лот:</b> {item}\n"
        "📂 <b>Раздел:</b> {section}\n"
        "💰 <b>Цена:</b> {price}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💬 {text}"
    ),
    "notif_item_expired_plain": (
        "⌛ <b>Лот снят с продажи</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💬 {text}"
    ),
    "notif_item_expired_bot_text": "Ваш товар снят с продажи, так как истек срок выставления (30 дней).",
    "nt_item_expired": "Лот истёк",
    "test_item_expired": "⌛ Лот истёк",
    "test_item_expired_plain": "⌛ Лот снят (без лота)",
    "notif_blacklist_deal": (
        "🚫 <b>Сделка с покупателем из ЧС</b>\n\n"
        "📂 <b>Раздел:</b> {section}\n"
        "👤 <b>Покупатель:</b> {buyer}\n"
        "🎁 <b>Лот:</b> {item}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "⚠️ Проверьте сделку вручную"
    ),
    "reply_sent": "✅ Отправлено в чат Playerok.",
    "reply_failed": "❌ Не удалось отправить: {error}",
    "reply_unknown": "Не понимаю, куда отправить: ответьте на уведомление о сообщении.",
    "reply_offline": "🤬 Нет связи с Playerok — сообщение не отправлено.",
    "reply_refused": "🤷 Playerok не принял сообщение. Посмотрите лог: Настройки → 📄 Логи.",

    # --- Система ---
    "settings_title": "⚙️ <b>Настройки</b>",
    "lg_title": '📄 <b>Логи</b> · {level}',
    "lg_empty": 'Под эти фильтры записей нет.',
    "lg_footer": '<i>Показано {shown} из {total} · стр. {page}/{pages} · файл {size} МБ</i>',
    "lg_lvl_all": '📜 Все',
    "lg_lvl_info": 'ℹ️ Инфо',
    "lg_lvl_warn": '⚠️ Предупр.',
    "lg_lvl_err": '❌ Ошибки',
    "lg_older": '◀️ Старее',
    "lg_newer": 'Новее ▶️',
    "lg_dl_filtered": '📥 Отфильтрованное',
    "lg_dl_all": '📥 Весь файл',
    "lg_dl_failed": '❌ Файл не отправлен: {error}',
    "sys_btn_logs": "📄 Логи",
    "bk_title": '💾 <b>Бэкап конфигов</b>',
    "bk_contents": (
        'В архив входит:\n'
        '• 🎛 Глобальные переключатели и все настройки бота\n'
        '• ⌨️ Быстрые ответы\n'
        '• 📦 Автовыдача: лоты и склады (сами позиции товара)\n'
        '• 🔔 Настройки уведомлений\n'
        '• 🔑 Аккаунт Playerok: cookies, user-agent, прокси аккаунта\n'
        '• ✈️ Токен Telegram-бота и список админов\n'
        '• 💳 Последний способ вывода\n'
        '• 🚫 Чёрный список\n'
        '• 🌙 Ночное сообщение, время сводки, часовой пояс, автоподнятие\n'
        '\n'
        'Не входит: журнал выдач, сохранённые прокси (🌐), кэши и логи.\n'
        '📥 Импорт: перед применением текущие настройки сохраняются в <code>storage/backups/</code>, '
        'затем бот перезапускается.'
    ),
    "bk_warning": '⚠️ Внутри cookies и токен бота — архив никому не пересылайте.',
    "bk_btn_import": '📥 Импорт',
    "bk_btn_export": '📤 Экспорт',
    "bk_export_caption": '💾 Бэкап конфигов Fixer.\n⚠️ Внутри cookies и токен бота — не пересылайте архив никому.',
    "bk_export_failed": '❌ Не удалось собрать архив: {error}',
    "bk_send_file": '📥 Пришлите архив бэкапа (<code>fixer-backup_….zip</code>) файлом в этот чат.',
    "bk_err": 'Архив не принят: {error}',
    "bk_err_apply": 'Не удалось применить архив: {error}',
    "bk_err_not_file": 'Нужен файл — архив бэкапа .zip.',
    "bk_applied": '✅ Бэкап от <b>{date}</b> (аккаунт <b>{account}</b>) применён.',
    "bk_stocks": '📦 Складов автовыдачи восстановлено: <b>{count}</b>',
    "bk_tg_same": '✈️ Токен бота и админы: без изменений',
    "bk_tg_changed": '✈️ Токен бота и/или админы заменены из архива',
    "bk_restarting": '🔄 Перезапускаюсь…',
    "bk_started_line": '✅ Бэкап от {date} применён',
    "sys_btn_backup": "💾 Бэкап конфигов",
    "sys_btn_update": "⬇️ Обновить с GitHub",
    "sys_update_checking": "⬇️ Проверяю версию на GitHub…",
    "sys_update_commit": "<code>{sha}</code> — {subject}",
    "sys_update_version_new": (
        "🆕 <b>Доступно обновление:</b> <code>{old}</code> → <code>{new}</code>\n\n"
        "Сейчас: {current}\n"
        "На GitHub: {latest}"
    ),
    "sys_update_version_latest": "✅ <b>Уже последняя версия</b>\nСейчас: {current}",
    "sys_update_version_current": "Сейчас: {current}",
    "sys_update_version_no_github": "⚠️ GitHub не ответил: <code>{error}</code>",
    "sys_update_version_unknown": "⚠️ Версию не определить: {error}",
    "sys_update_confirm": (
        "Скачать последнюю версию с GitHub (<code>{repo}</code>) и перезапустить Fixer?\n\n"
        "configs/, storage/ и ваши plugins/ не затираются."
    ),
    "sys_btn_update_yes": "Да, обновить",
    "sys_update_running": "⬇️ Скачиваю обновление с GitHub…",
    "sys_update_ok": "✅ {message}",
    "sys_update_ok_restart": (
        "✅ {message}\n{detail}\n\n🔁 Перезапускаюсь с новой версией… "
        "Панель вернётся через несколько секунд (/menu)."
    ),
    "sys_update_failed": "❌ Обновление не удалось: {message}",

    # --- Очистка уведомлений ---
    "sys_btn_clear": "🗑 Очистить уведомления",
    "clear_title": "🗑 <b>Очистка уведомлений</b>",
    "clear_today": "📅 За 24 часа",
    "clear_week": "📅 За 7 дней",
    "clear_all": "🗑 Все уведомления",
    "clear_result": "🗑 Удалено сообщений: {removed}\n⚠️ Ошибок: {failed}",

    # --- Тесты UI ---
    "sys_btn_tests": "🧪 Тесты",
    "test_title": "🧪 <b>Тесты уведомлений</b>",
    "test_user_message": "👤 Сообщение от Test",
    "test_support_message": '🛟 Чат поддержки',
    "test_support_in_deal": '🛟 Поддержка в сделке',
    "test_new_deal": "🛒 Новая сделка",
    "test_deal_confirmed": "🤝 Сделка подтверждена",
    "test_new_review": "⭐ Новый отзыв",
    "test_delivery_ok": "📦 Успешная доставка",
    "test_delivery_failed": "⚠️ Товар не выдан",
    "test_delivery_interrupted": "⚠️ Выдача прервалась",
    "test_delivery_doubtful": "⚠️ Выдача под вопросом",
    "test_stock_low": "📉 Мало на складе",
    "test_error": "🚨 Ошибка",
    "test_payout": "💳 Выплата",
    "test_item_expiring": "⏳ Снятие лота",
    "test_blacklist": '🚫 Сделка с ЧС',
    "test_system_notice": '📢 Уведомление Playerok',
    "test_staff_event": '👀 Смотрим чат',
    "test_staff_finished": "✅ Чат завершён",
    "test_item_expiring_plain": "⏳ Снятие (лот не найден)",
    "test_deal_problem": "⚠️ Проблема в сделке",
    "test_problem_resolved": "✅ Проблема решена",
    "test_rolled_back": "↩️ Сделка возвращена",
    "test_raise_limit": "🛑 Лимит поднятия",
    "test_item_raised": "📈 Лот поднят",
    "test_no_balance": "💸 Не хватает баланса",
    "test_stock_empty": "📭 Склад пуст",
    "test_started": "🐦 Бот запущен",
    "test_page_1": "📄 <b>Страница 1:</b> сообщения, поддержка, сделки",
    "test_page_2": "📄 <b>Страница 2:</b> проблемы, модули, служебные",

    # --- Модули (плагины из папки plugins/) ---
    "pl_title": "🧩 <b>Модули</b>\n\nЗагружены из папки <code>plugins/</code>:",
    "pl_no_plugins": "Модули не найдены.",
    "pl_line": "{state} {name} <i>{version}</i>",
    "pl_btn_install": "➕ Установить модуль",
    "pl_install_warning": (
        "⚠️ <b>Внимание!</b> Модуль — это исполняемый Python-код с полным доступом к вашему "
        "аккаунту и серверу. Устанавливайте только модули из доверенных источников.\n\n"
        "Отправьте файл <code>.py</code>, чтобы установить модуль."
    ),
    "pl_installed": "✅ Модуль «{name}» установлен и загружен.",
    "pl_install_failed": "❌ Не удалось установить модуль: {error}",
    "pl_toggled_on": "Модуль «{name}» включён.",
    "pl_toggled_off": "Модуль «{name}» выключен.",
    "pl_delete_confirm": "Удалить модуль «{name}»? Его хендлеры будут выгружены, файл удалён из папки plugins/.",
    "pl_btn_delete_yes": "Да, удалить",
    "pl_deleted": "🗑 Модуль «{name}» удалён.",

    # --- Связь с Playerok (playerok_link.py) ---
    "notif_playerok_unavailable": "⚠️ <b>Playerok недоступен</b>\n\nПробую подключиться снова: через 30 с, 1 мин, 2 мин, 5 мин и дальше каждые 5 мин. Сообщу, когда получится.\n\n<b>Причина:</b> <code>{reason}</code>",
    "notif_playerok_connected": "✅ <b>Успешное подключение к Playerok</b>\n\nСделки и сообщения снова отслеживаются.",
    "notif_playerok_lost": "⚠️ <b>Потеряна связь с Playerok</b>\n\nБольше 3 минут нет ответа. Переподключаюсь сам — сообщу, когда связь вернётся.",
    "notif_playerok_restored": "✅ <b>Связь с Playerok восстановлена</b>",
    "plink_btn_retry": "🔄 Повторить подключение",
    "plink_retry_started": "🔄 Пробую подключиться заново…",
    "plink_already_connected": "✅ Playerok уже подключён",
    # Сторож токена (token_watchdog.py) и ввод нового токена (tg/handlers/token_update.py)
    "notif_token_dead": "🔑 <b>Токен Playerok просрочен</b>\n\nАвтопродление по refresh-cookie не помогло. Бот слеп с {since}: сделки не видны, «Новая сделка» и реакции ⚡/👎 не работают.\n\nНажмите «Обновить токен» и пришлите куки token, access и refresh из браузера — с refresh бот дальше продлевает сессию сам.",
    "notif_token_restored": "✅ <b>Токен жив — бот снова видит Playerok</b>\n\nПростой: {downtime}.",
    "notif_token_refreshed": "🔑 <b>Токен продлён автоматически</b>\n\nСессия обновлена по refresh-cookie — бот продолжил работу без простоя. Ничего делать не нужно.",
    "token_btn_update": "🔑 Обновить токен",
    "token_input_prompt": "🔑 Пришлите куки <b>token</b>, <b>access</b> и <b>refresh</b>: DevTools (F12) → Хранилище / Storage → Cookies → playerok.com, скопируйте значение каждой. Одной строкой «token=…; access=…; refresh=…» или частями (строка большая, Telegram режет её на сообщения): token=…, потом access=…, потом refresh=… — применю сам, как только соберу; досрочно — кнопкой «Готово». Остальные куки (в т. ч. __ddg5_) останутся из прошлой сессии бота. Годится и голый токен (eyJ…), но без refresh бот не сможет продлевать сессию сам.\n\nСообщение попробую удалить сразу. Отменить — кнопкой ниже.",
    "token_btn_done": "✅ Готово",
    "token_part_ack": "🍪 Принял часть {n} ({chars} символов). Шлите следующую или нажмите «Готово», если это всё.",
    "token_part_soft": "🍪 Похоже, значение оборвалось посередине ({chars} символов). Пришлите продолжение или нажмите «Готово», если это всё.",
    "token_part_junk": "🤔 Это не похоже на куки (нет «имя=значение»). Пришлите часть вида token=… / access=… / refresh=… или нажмите «Готово».",
    "token_btn_cancel": "❌ Отменить ввод",
    "token_input_cancelled": "Ввод токена отменён.",
    "token_not_a_token": "это не похоже на cookies с token= и не на токен (eyJ…)",
    "token_bad_format": "🚫 Токен не принят: {reason}\n\nПришлите ещё раз следующим сообщением или нажмите «Отменить ввод».",
    "token_checking": "⏳ Проверяю токен на сервере Playerok…",
    "token_rejected": "🚫 Сервер не принял токен: {reason}\n\nПришлите ещё раз следующим сообщением или нажмите «Отменить ввод».",
    "token_network_error": "🌐 Сеть недоступна — проверить токен не удалось. Режим ввода остался активным, попробуйте позже.",
    "notif_token_applied": "✅ Токен принят ({username}) — сохранён, переподключаюсь к Playerok…",
    # Защита витрины и системные алерты (showcase.py, core._tg_polling, token_watchdog.py)
    "notif_showcase_anomaly": "⚠️ <b>Витрина: странный ответ сервера</b>\n\nПод запрос истёкших лотов вернулось {count} лотов в чужих статусах ({statuses}). Уведомления «лот снят» по ним не сланы — защита от ложных снятий.",
    "notif_expired_jump": "⚠️ <b>Витрина: резкий скачок снятых лотов</b> ({old} → {new}).\n\nПрежде чем слать уведомления, дождусь второго прохода: если набор повторится — пришлю всё.",
    "notif_dupe_detected": "🚨 <b>Похоже, запущен второй Fixer с этим же токеном бота</b>\n\nTelegram вернул конфликт getUpdates (409): опрос уже ведёт другой экземпляр. Панель этого экземпляра может работать нестабильно.\n\nЭтот экземпляр: {origin}",
    "notif_persisted_fallback": "🟨 <b>Сайт не принял хеш операции «{operation}»</b>\n\nЗапрос ушёл полным текстом (запасной путь), но хеши скоро надо обновить: tools/graphql/build_hashes.py.\n\nЭкземпляр: {origin}",
    "test_playerok_unavailable": "⚠️ Playerok недоступен",
    "test_playerok_lost": "⚠️ Потеря связи",
    "test_token_dead": "🔑 Токен просрочен",
    "test_token_refreshed": "🔑 Токен продлён автоматически",
    "test_token_restored": "✅ Токен жив",
    "test_playerok_then": "<i>↓ Когда связь появится, сообщение станет таким:</i>",
}
