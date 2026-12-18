"""English locale for FixerPlayerok."""

STRINGS = {
    # --- Common / TG auth ---
    "unauthorized": "⛔ You are not authorized. Send the secret code from the Fixer console to bind yourself as an admin.",
    "auth_success": "✅ You are now a FixerPlayerok administrator.",
    "btn_back": "◀️ Back",
    "btn_home": "🏠 Main menu",
    "btn_chats": "💬 Buyer chats",
    "chats_empty": "No active chats.",
    "chats_view_title": "💬 <b>Chat with {username}</b>",
    "chats_hint": "<i>💬 Messages/photos go to the buyer.</i>",
    "quick_unknown": (
        "⚠️ No command «{text}» — nothing was sent to the buyer.\n"
        "Available: {commands}"
    ),
    "chats_title": "💬 <b>Buyer chats</b>\n\nChat list (refreshed on tap):",
    "chats_btn_prev_page": "⬅️ Prev",
    "chats_btn_next_page": "➡️ Next",
    "chats_btn_older": "⬆️ Older",
    "chats_btn_newer": "⬇️ Newer",
    "chats_btn_read": "✅ Mark read",
    "chats_btn_refresh": "🔄 Refresh",
    "chats_read_done": "✅ Chat marked as read.",
    "chats_read_failed": "⚠️ Failed to mark chat as read, see log.",
    "chats_read_slow": "⚠️ Playerok did not respond in time ({seconds} s), waiting…",
    "chats_read_late_ok": "✅ Responded, took {seconds} s.",
    "chats_read_late_failed": "❌ Failed to mark chat as read (after {seconds} s), see log.",
    "btn_items": "🛍 Items",
    "it_title": "🛍 <b>Items</b>\nOn sale: <b>{on_sale}</b> · In moderation: <b>{moderation}</b>\n\nChoose a section:",
    "it_empty": "No active items.",
    "it_btn_inactive": "⏸ Paused and blocked",
    "it_btn_refresh": "🔄 Refresh",
    "it_section_title": "📂 <b>{section}</b> — items: <b>{count}</b>\n\n🔁 — auto-relist is on",
    "it_inactive_title": "⏸ <b>Paused and blocked</b>\n⏸ Paused by you: <b>{discontinued}</b>\n⛔ Blocked: <b>{blocked}</b>\n🔴 Declined: <b>{declined}</b>\n🟠 Expired: <b>{expired}</b>",
    "it_inactive_empty": "No such items.",
    "it_card_title": "🎁 <b>{name}</b>",
    "it_card_section": "📂 {section}",
    "it_card_price": "💰 <b>{price} ₽</b> · {status} · {priority}",
    "it_card_until": "🗓 On sale until {until}",
    "it_card_stats": "👁 Views: {views} · 🛒 Sales: {deals}",
    "it_card_place": "📍 Place in listing: <b>{place}</b> of {total} · premium lots: {premium}",
    "it_card_place_short": "📍 Place in listing: <b>{place}</b>",
    "it_card_reason": "⚠️ <b>Reason:</b> {reason}",
    "it_card_comment": "💬 <b>Comment:</b>\n<blockquote expandable>{comment}</blockquote>",
    "it_card_no_comment": "💬 No comment",
    "it_card_keep": "🔁 Auto-relist: {state}",
    "it_card_autodelivery": "📦 Auto-delivery: {state}",
    "it_autodelivery_on": "on · stock \"{name}\" · {left}",
    "it_on": "on",
    "it_off": "off",
    "it_premium": "🚀 Premium",
    "it_free": "Regular",
    "it_status_approved": "On sale",
    "it_status_pending_moderation": "In moderation",
    "it_status_pending_approval": "Awaiting review",
    "it_status_expired": "Expired",
    "it_status_declined": "Declined",
    "it_status_blocked": "Blocked",
    "it_status_discontinued": "Paused",
    "it_status_sold": "Sold",
    "it_status_draft": "Draft",
    "it_btn_keep": "🔁 Auto-relist: {state}",
    "it_btn_autoraise": "🤖 Auto-raise: {state}",
    "it_btn_price": "💰 Price",
    "it_btn_raise": "⬆️ Raise",
    "it_btn_pause": "⏸ Pause",
    "it_btn_resume": "▶️ Resume",
    "it_btn_publish": "🔄 Relist",
    "it_btn_site": "🌐 Open on site",
    "it_btn_pay": "✅ {label} · {price} ₽",
    "it_raise_confirm": "⬆️ <b>Raise to top</b>\n🎁 {name}\n\nPaid from the Playerok balance. The 30-day listing period restarts.",
    "it_publish_confirm": "🔄 <b>Relist</b>\n🎁 {name}\n\nChoose a status. A paid one is charged to the Playerok balance.",
    "it_no_statuses": "Playerok offered no options — try on the site.",
    "it_pending_expired": "The payment screen is outdated — open the item again.",
    "it_raised": "✅ Item raised, {price} ₽ charged.",
    "it_published": "✅ Item relisted, {price} ₽ charged.",
    "it_keep_on": "🔁 Auto-relist on",
    "it_keep_off": "🔁 Auto-relist off",
    "it_keep_unknown": "Playerok did not report whether auto-relist is on for this item — nothing changed. Open it on the site.",
    "it_paused": "⏸ Item paused",
    "it_resumed": "▶️ Item is on sale again",
    "it_enter_price": "💰 Send the new <b>price</b> in rubles (number only).",
    "it_bad_price": "Send the price as a number, e.g. 330.",
    "it_price_saved": "✅ Price changed: {price} ₽.",
    "it_offline": "⚠️ Playerok is not connected — «Items» works online only.",
    "it_forbidden": "❌ Playerok does not allow this for an item in this status.",
    "it_failed": "❌ Failed: {error}",
    "it_load_failed": "🛍 <b>Items</b>\n\n❌ Could not load items: {error}",
    "it_not_found": "Item not found — it may have been deleted.",
    "btn_last_deals": "🕒 Recent deals",
    "wd_offline": (
        '⚠️ Playerok is not connected.\n'
        'The Balance section is available in online mode.'
    ),
    "wd_failed": '❌ Failed: {error}',
    "wd_status_confirmed": '✅ Paid out',
    "wd_status_processing": '🔄 Processing',
    "wd_status_pending": '⏳ Queued',
    "wd_status_rolled_back": '↩️ Returned',
    "wd_status_failed": '❌ Failed',
    "wd_history_entry": (
        '💸 <b>-{amount}</b> · {method}\n'
        '🕒 {date} · {status}'
    ),
    "wd_done": (
        '✅ <b>Withdrawal request created</b>\n'
        '\n'
        '💸 Amount: <b>{amount}</b>\n'
        '📍 To: {destination}\n'
        '📋 Status: {status}\n'
        '🆔 <code>{tx_id}</code>\n'
        '\n'
        "When Playerok pays it out you'll get a «Payout» notification."
    ),
    "wd_sending": '⏳ Creating the withdrawal request…',
    "wd_btn_go": '✅ Withdraw',
    "wd_confirm": (
        '💳 <b>Confirm withdrawal</b>\n'
        '\n'
        '💸 Amount: <b>{amount}</b>\n'
        '📍 To: {destination}\n'
        '🧾 Playerok fee ≈ {fee} ({fee_rule})\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '⚠️ After you tap «Withdraw» the request goes to Playerok.'
    ),
    "wd_usdt_estimate": '🪙 ≈ {usdt} USDT at {rate} ₽ (before fees)',
    "wd_err_provider_gone": 'This withdrawal method is not available on Playerok right now.',
    "wd_err_expired": 'Withdrawal data expired — start again: «💳 Balance».',
    "wd_err_balance": 'More than available to withdraw ({available}).',
    "wd_err_max": 'Above the maximum for this method ({max}).',
    "wd_err_min": 'Below the minimum for this method ({min}).',
    "wd_err_amount": 'Type a whole number of rubles, e.g. <code>2000</code>',
    "wd_btn_cancel": '✖️ Cancel',
    "wd_btn_all": 'Everything — {amount}',
    "wd_amount_prompt": (
        '💳 <b>Withdraw</b> → {destination}\n'
        '\n'
        '💰 Available: <b>{available}</b>\n'
        '📏 Method limits: {min} – {max}\n'
        '\n'
        'Type an amount in rubles or tap the button:'
    ),
    "wd_err_usdt": "That doesn't look like a TRC20 address: it starts with <code>T</code> and has 34 characters.",
    "wd_enter_usdt": (
        '🪙 Type a <b>USDT (TRC20)</b> wallet address — starts with <code>T</code>, 34 characters.\n'
        '\n'
        '⚠️ A transfer to a wrong address cannot be returned — double-check it.'
    ),
    "wd_no_cards": (
        '💳 No cards are linked on Playerok.\n'
        'Link a card in the website wallet and come back.'
    ),
    "wd_choose_card": (
        '💳 <b>Card</b>\n'
        '\n'
        'Pick a card linked on Playerok:'
    ),
    "wd_err_phone": "That doesn't look like a Russian phone number. Example: <code>+79001234567</code>",
    "wd_enter_phone": (
        '📱 No SBP phone number is saved on the website.\n'
        'Type the phone number linked to the bank (e.g. <code>+79001234567</code>):'
    ),
    "wd_err_bank_not_found": 'Bank not found — try another name.',
    "wd_enter_bank": '🔍 Type part of the bank name:',
    "wd_choose_bank": (
        '🏦 <b>Recipient bank (SBP)</b>\n'
        '\n'
        'Pick a bank or search by name:'
    ),
    "wd_btn_bank_search": '🔍 Find another bank',
    "wd_btn_repeat": '⚡ Last: {label}',
    "wd_site_only": '<i>website only</i>',
    "wd_methods_header": '<b>Methods</b> (fee · limits):',
    "wd_available": '📤 Available to withdraw: <b>{amount}</b>',
    "wd_title": '💳 <b>Balance</b>',
    "btn_withdraw": '💳 Balance',
    "wd_balance": '💰 Balance: <b>{amount}</b>',
    "wd_btn_topup": '➕ Top up',
    "wd_btn_withdraw": '💸 Withdraw',
    "wd_out_title": '💸 <b>Withdraw</b>',
    "wd_history_header": '<b>Withdrawals</b> {first}–{last} of {total}:',
    "wd_history_empty": 'No withdrawals yet.',
    "wd_btn_method": '💸 Withdraw: {name}',
    # --- Balance top-up ---
    "tp_title": '➕ <b>Top up balance</b>',
    "tp_methods_header": '<b>Methods</b> (amount from – to):',
    "tp_fee_note": '<i>The gateway adds its fee on top — the bot shows the exact amount before you pay.</i>',
    "tp_choose_submethod": '➕ <b>Top-up · {method}</b>\n\nChoose how to pay:',
    "tp_amount_prompt": (
        '➕ <b>Top-up · {method}</b>\n\n'
        'How much to add? Send a whole number of rubles, e.g. <code>500</code>\n'
        'From {min} to {max}.'
    ),
    "tp_err_amount": 'Send a whole number of rubles, e.g. <code>500</code>',
    "tp_err_min": 'Less than the minimum for this method ({min}).',
    "tp_err_max": 'More than the maximum for this method ({max}).',
    "tp_err_create": 'Playerok did not create the payment: {error}',
    "tp_err_gone": 'This top-up method is not available on Playerok now.',
    "tp_err_no_payment": 'Payment not found — create a new one: «💳 Balance» → «➕ Top up».',
    "tp_payment": (
        '➕ <b>Top-up of {amount}</b> · {method}\n'
        '{pay}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '📱 On a phone — «🏦 Pay in the bank app»: your bank opens with the amount filled in.\n'
        '💻 On a computer — «🔗 Payment page»: it shows a QR code.\n\n'
        'The bot notices the deposit itself and sends «✅ Balance topped up».'
    ),
    "tp_to_pay": '💳 To pay with fee: <b>{amount}</b>',
    "tp_to_pay_unknown": '💳 The payment page shows the amount with the fee.',
    "tp_btn_bank": '🏦 Pay in the bank app',
    "tp_btn_page": '🔗 Payment page',
    "tp_btn_check": '🔄 Check payment',
    "tp_not_yet": 'No payment yet. If you have already paid, wait a minute.',
    "tp_failed_alert": 'The payment failed. Create a new one: «➕ Top up».',
    "tp_done": '✅ <b>Balance topped up by {amount}</b> · {method}\n💰 Balance: <b>{balance}</b>',
    "tp_failed": '❌ <b>Top-up of {amount} failed</b>\nNo money was taken or it will be returned — create a new payment.',
    "ld_failed": '⚠️ Could not load deals: {error}',
    "ld_offline": (
        '⚠️ Playerok is not connected.\n'
        'Recent deals are available in online mode.'
    ),
    "ld_btn_refresh": '🔄 Refresh',
    "ld_page": '<i>📄 Page {page}</i>',
    "ld_empty": 'No sales yet.',
    "ld_entry": (
        '📂 <b>Section:</b> {section}\n'
        '🎁 <b>Item:</b> {item}\n'
        '👤 <b>Buyer:</b> {buyer} | 💰 <b>Price:</b> {price}\n'
        '{state}{date}'
    ),
    "ld_date": '\n🗓 {date}',
    "ld_title": '🕒 <b>Recent deals</b>',
    "ld_review": ' · ⭐ {rating}',
    "ld_state_unknown": '❔ {status}',
    "ld_state_problem": '⚠️ Problem in the deal',
    "ld_state_rolled_back": '↩️ Refunded',
    "ld_state_auto": '✅ Completed automatically',
    "ld_state_confirmed": '✅ Completed',
    "ld_state_sent": '⏳ Not confirmed yet',
    "ld_state_paid": '💰 Paid, waiting for delivery',
    "btn_deals_in_work": '⏳ Deals in progress',
    "dw_btn_count": '⏳ Deals in progress ({count})',
    "dw_title": '⏳ <b>Deals in progress: {count}</b>',
    "dw_empty": 'Everything is confirmed, no disputes.',
    "dw_syncing": '<i>Syncing with Playerok — press «🔄 Refresh» in a couple of seconds.</i>',
    "dw_entry": (
        '{n}. <b>{item}</b>\n'
        '📂 {section}\n'
        '👤 {buyer} · 💰 {price}\n'
        '🕒 {date}{problem}'
    ),
    "dw_problem": ' · ⚠️ Dispute',
    "dw_offline": '⚠️ Playerok is not connected. «Deals in progress» works in online mode.',
    "dw_card_title": '⏳ <b>Deal in progress</b>',
    "dw_card_done_title": '✅ <b>Delivery confirmed</b>',
    "dw_card": (
        '🎁 <b>Item:</b> {item}\n'
        '📂 <b>Section:</b> {section}\n'
        '👤 <b>Buyer:</b> {buyer} | 💰 <b>Price:</b> {price}\n'
        '🕒 <b>Paid:</b> {date}\n'
        '🆔 <code>{chat_id}</code>'
    ),
    "dw_card_problem": '⚠️ <b>Dispute opened</b>',
    "dw_card_sent": '✅ Delivery confirmed, waiting for the dispute to be resolved',
    "dw_btn_confirmed": '✅ Confirmed',
    "dw_btn_give": '📦 Deliver',
    "dw_btn_given": '📦 Delivered',
    "dw_btn_confirm": '✅ Confirm',
    "dw_btn_refund": '↩️ Refund',
    "dw_btn_refund_yes": '✅ Refund',
    "dw_refund_confirm": (
        '↩️ <b>Refund the buyer?</b>\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '🎁 <b>Item:</b> {item}\n'
        '👤 <b>Buyer:</b> {buyer}\n'
        '💰 <b>Amount:</b> {price}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        'The deal will be cancelled and the money returned to the buyer. This cannot be undone.'
    ),
    "dw_card_refunded_title": '↩️ <b>Refunded</b>',
    "dw_refund_failed": 'Playerok did not process the refund: {error}',
    "dw_btn_find": '🔎 Find by ID',
    "dw_find_prompt": (
        '🔎 <b>Find a deal</b>\n\n'
        'Send the deal ID — copy it from the notification («🆔 Deal ID»). '
        'The chat ID from the deal card works too.'
    ),
    "dw_find_bad": 'No ID found — it looks like 1f1d6faf-6864-6a00-726e-34195bd780d6.',
    "dw_find_not_found": 'No deal with this ID.',
    "dw_find_purchase": 'This is your purchase, not a sale.',
    "dw_card_closed_title": '🤝 <b>Deal completed</b>',
    "deal_btn_card": '📋 Deal card',
    "dw_gone": 'This deal is no longer in progress.',
    "dw_already_sent": 'Delivery for this deal is already confirmed — waiting for the dispute to be resolved.',
    "dw_give_ok": '📦 The item was sent to the buyer in the deal chat.',
    "dw_give_none": '📦 Auto-delivery is not set up for this item.',
    "dw_give_empty": '📦 This item\'s stock is empty.',
    "dw_give_given": '📦 The item for this deal has already been delivered.',
    "dw_give_no_chat": '⚠️ Could not find the deal chat.',
    "dw_give_failed": '❌ The item was not sent: {error}\nIt was returned to stock.',
    "btn_close": "❌ Close",
    "cancelled": "Action cancelled.",
    "btn_cancel": "Cancel",

    # --- Main menu ---
    "menu_title": (
        "🐦 <b>FixerPlayerok</b>\n\n"
        "👤 Account: <b>{username}</b>\n"
        "💰 Balance: <b>{balance}</b>\n"
        "📩 New messages: <b>{unread_messages}</b>\n"
        "⏱ Uptime: <b>{uptime}</b>"
    ),
    "menu_section_toggles": "🎛 Global toggles",
    "menu_section_profile": "👤 Profile",
    "pf_title": '👤 <b>Profile</b>',
    "pf_name": '👤 <b>{username}</b>',
    "pf_id": '🆔 <code>{id}</code>',
    "pf_email": '📪 {email}',
    "pf_rating": '⭐ Rating: <b>{rating}</b> · 💬 Reviews: <b>{reviews}</b>',
    "pf_verified_yes": '✅ Verified',
    "pf_verified_no": '☑️ Not verified',
    "pf_blocked": '⛔ <b>Account is blocked</b>',
    "pf_blocked_until": '⛔ <b>Blocked until {until}</b>',
    "pf_created": '🗓 On Playerok since {date}',
    "pf_balance": '💰 Balance: <b>{value}</b>',
    "pf_available": '・ 👜 Available: {value}',
    "pf_withdrawable": '・ 💸 Withdrawable: {value}',
    "pf_pending": '・ ⌛ Processing: {value}',
    "pf_frozen": '・ ❄️ Frozen: {value}',
    "pf_items": '📦 Items: on sale <b>{active}</b> · removed and expired <b>{inactive}</b>',
    "pf_sales": '🛒 Sales: <b>{total}</b> · ✅ completed {done} · ⏳ in progress {active} · ↩️ refunds {refund}',
    "pf_purchases": '🛍 Purchases: <b>{total}</b>',
    "pf_failed": '⚠️ Could not load the profile: {error}',
    "pf_offline": '⚠️ Playerok is not connected. The profile works in online mode.',
    "menu_section_autoraise": "🤖 Auto-raise",
    "up_title": '🤖 <b>Auto-raise</b> {status} · {time}',
    "up_title_short": '🤖 <b>Auto-raise</b>',
    "up_on": '🟢 On',
    "up_off": '🔴 Off',
    "up_day": '☀️ Day',
    "up_night": '🌙 Night',
    "up_allday": '🕒 24 h',
    "up_mode_position_line": '📊 Mode: by position — keep in top-<b>{position}</b>',
    "up_check_line": '⏱️ Check: every {check}',
    "up_cooldown_line": '🕒 Cooldown: {cooldown}',
    "up_streak_line": '🔁 Checks in a row: {streak}',
    "up_limit_value": 'Limit {limit}',
    "up_no_limit_cap": 'No limit',
    "up_mode_interval_line": '⏰ Mode: by interval — every <b>{interval}</b>',
    "up_next_run": '⏭ Next raise: {time}',
    "up_night_pos": 'top-{position}',
    "up_night_int": 'every {interval}',
    "up_night_line": '🌙 Night {start}–{end}: {value} | {limit}',
    "up_spent_line": '💸 Spent {window}: <b>{spent}</b> | {limit}',
    "up_reserve_line": '💰 Minimum balance: {reserve}',
    "up_no_limit": 'no limit',
    "up_no_items": 'No items selected — press «🛍 Items».',
    "up_positions_head": '📊 <b>Positions</b>',
    "up_checked_at": '(checked at {time})',
    "up_items_head": '🛍 <b>Selected items</b>',
    "up_item_ok": 'place {pos} ✅',
    "up_item_low": 'place {pos} ⬆️ ({streak} of {need})',
    "up_item_unchecked": 'not checked yet',
    "up_item_waiting": 'waiting for the interval',
    "up_item_not_premium": '⚠️ not premium — cannot be raised',
    "up_item_not_active": '⚠️ not on sale',
    "up_item_not_found": '⚠️ item not found',
    "up_item_error": '⚠️ check failed',
    "up_hint": '<i>Only selected premium items are raised. The raise price depends on the item price (9–75 ₽).</i>',
    "up_btn_on": '🟢 On',
    "up_btn_off": '🔴 Off',
    "up_btn_mode_position": '📊 Mode: by position',
    "up_btn_mode_interval": '⏰ Mode: by interval',
    "up_btn_pos": '📊 Place: {value}',
    "up_btn_chk": '⏱ Check: {value}',
    "up_btn_cd": '🕒 Cooldown: {value}',
    "up_btn_streak": '🔁 In a row: {value}',
    "up_btn_int": '⏰ Interval: {value}',
    "up_btn_dl": '☀️ Day limit: {value}',
    "up_btn_dl_all": '💸 Daily limit: {value}',
    "up_btn_res": '💰 Keep: {value}',
    "up_btn_night_on": '🌙 Night mode: on',
    "up_btn_night_off": '🌙 Night mode: off',
    "up_btn_nf": '🌙 From: {value}',
    "up_btn_nt": '🌅 To: {value}',
    "up_btn_npos": '🌙 Night place: {value}',
    "up_btn_nint": '🌙 Night interval: {value}',
    "up_btn_nl": '🌙 Night limit: {value}',
    "up_btn_lots": '🛍 Items ({count})',
    "up_in_pos": 'Place below which an item is raised ({lo} to {hi}).\nNow: <b>{current}</b>',
    "up_in_npos": 'Night place below which an item is raised ({lo} to {hi}).\nNow: <b>{current}</b>',
    "up_in_chk": 'How often to check places (minutes, {lo} to {hi}).\nNow: <b>{current}</b>',
    "up_in_cd": 'Do not raise one item more often than every N minutes.\n{lo} to {hi}; 0 — no cooldown.\nNow: <b>{current}</b>',
    "up_in_int": 'Raise interval in minutes ({lo} to {hi}).\nNow: <b>{current}</b>',
    "up_in_nint": 'Night interval ({lo} to {hi}).\nNow: <b>{current}</b>',
    "up_in_dl": 'Spending limit for raises.\nDay, or per 24 h without night mode, ₽ (0 — no limit).\nNow: <b>{current}</b>',
    "up_in_nl": 'Night spending limit for raises (0 ₽ — no limit).\nNow: <b>{current}</b>',
    "up_in_res": 'Minimum balance, ₽.\nThe bot does not raise an item if less than this amount would remain on the balance after paying. This is not a spending limit: the limit counts what was spent on raises, the minimum protects the money on the balance — e.g. set aside for a withdrawal.\n0 — the whole balance may be spent.\nNow: <b>{current}</b>',
    "up_in_nf": 'Night start (HH:MM).\nNow: <b>{current}</b>',
    "up_in_nt": 'Night end (HH:MM).\nNow: <b>{current}</b>',
    "up_err_number": 'A whole number is needed.',
    "up_err_range": 'The number must be from {lo} to {hi}.',
    "up_err_time": 'Time as HH:MM, e.g. 23:00.',
    "up_refreshing": '🔄 Asking Playerok for places…',
    "up_lots_title": '🛍 <b>Items for auto-raise</b>',
    "up_lots_hint": 'Tap an item to select (✅) or unselect (▫️). Active premium items are shown.\n⚙️ — auto-raise settings of this item (🛠 — it already has its own settings).',
    "up_lots_empty": 'No active premium items.',
    "up_lots_regular": '<i>Regular items not shown: {count} — they cannot be raised.</i>',
    "up_lots_failed": '⚠️ Items did not load: {error}',
    "up_lot_not_premium": 'This item is not premium or not on sale — it cannot be raised.',
    "up_offline": '⚠️ Playerok is not connected. The item list works in online mode.',
    "ul_title": '🤖 <b>Item auto-raise</b> {status} · {time}',
    "ul_name": '🎁 {name}',
    "ul_settings_own": '🛠 Settings: its own (a copy of the common ones, independent from now on)',
    "ul_settings_shared": '⚙️ Settings: common — the first change creates a copy just for this item',
    "ul_module_off": '⚠️ Auto-raise is off in the common settings — the item is not raised.',
    "ul_not_premium": '⚠️ The item is not premium or not on sale — auto-raise will not work for it.',
    "ul_now_line": '📍 Now: {status}',
    "ul_hint": '<i>Any change creates separate settings for this item. The common spending limit and the common minimum balance apply to all items at once.</i>',
    "ul_btn_on": '🟢 Item auto-raise: on',
    "ul_btn_off": '🔴 Item auto-raise: off',
    "ul_btn_drop": '↩️ Back to common settings',
    "ul_input_head": '🤖 <b>Item auto-raise</b>\n🎁 {name}',
    "ul_dropped": 'The item works by the common settings again.',
    "ul_lot_gone": 'Item not found or did not load — check the Playerok connection.',
    "raise_limit_scope_lot": '🎁 <b>Item:</b> {item}\n',
    "menu_section_stats": "📈 Statistics",
    "menu_section_autodelivery": "📦 Auto-delivery",
    "menu_section_autoresponse": "⌨️ Quick replies",
    "menu_section_blacklist": "🚫 Blacklist",
    "menu_section_notifications": "🔔 Notifications",
    "menu_section_plugins": "🧩 Modules",
    "menu_section_settings": "⚙️ Settings",
    "btn_reply_menu": "Menu",
    "module_autodelivery": "Auto-delivery",
    "module_autoraise": "Auto-raise",
    "module_online": "Always online",
    "menu_balance_aged": "{balance} <i>(🕓 {age})</i>",
    "age_minutes": "{n} min ago",
    "age_hours": "{n} h ago",
    "age_days": "{n} d ago",
    "module_digest": "Daily digest",
    "module_night": 'Night message',
    "night_btn_text": '✏️ Text',
    "night_btn_reset": '↩️ Default text',
    "night_tz_server": 'server time zone — set [digest] timezone',
    "night_text_view": '🌙 <b>{title}</b>\n\n{about}\n\n<blockquote>{text}</blockquote>\n\nSend the new text as a message. {placeholders}',
    "night_texts_menu": '🌙 <b>Night messages</b>\nNight: <b>{start}</b>–<b>{end}</b> ({tz})\n\n🛒 <b>After a purchase</b> — to the deal chat if the item was paid at night:\n<blockquote>{buy}</blockquote>\n\n💬 <b>Reply to a message</b> — if a buyer writes at night (about any deal), at most once an hour per chat:\n<blockquote>{reply}</blockquote>',
    "night_btn_edit_buy": '✏️ After a purchase',
    "night_btn_edit_reply": '✏️ Reply to a message',
    "night_kind_buy_title": 'Night message after a purchase',
    "night_kind_buy": 'A buyer who pays from <b>{start}</b> to <b>{end}</b> ({tz}) gets this message in the deal chat (a few seconds after the item):',
    "night_kind_reply_title": 'Night reply to a message',
    "night_kind_reply": 'If a buyer writes to you from <b>{start}</b> to <b>{end}</b> ({tz}) — about an old or a new deal — the bot replies with this message. At most once an hour per buyer:',
    "night_placeholders_buy": 'You can use <code>$username</code> — buyer nickname and <code>$item</code> — item name.',
    "night_placeholders_reply": 'You can use <code>$username</code> — buyer nickname.',
    "night_text_saved": '✅ Night message text saved.',
    "night_text_empty": 'Send the message text (not empty and not a command).',
    "night_text_too_long": 'Too long: {limit} characters max.',
    "module_toggled_on": "Module \"{module}\" enabled.",
    "module_toggled_off": "Module \"{module}\" disabled.",

    # --- Global toggles ---
    "gl_placeholder": "➖",
    "gl_title": "🎛 <b>Global toggles</b>\n\nTap a module to enable or disable it:",
    "gl_btn_read_all": "📖 Read all",
    "gl_btn_read_all_n": "📖 Read all ({count})",

    # --- «📖 Read all» ---
    "ra_searching": "⏳ Looking for chats with unread messages…",
    "ra_confirm": (
        "📖 <b>Read all</b>\n\n"
        "Chats with unread messages: <b>{count}</b>\n"
        "{chats}\n\n"
        "Mark them as read? This can't be undone on Playerok."
    ),
    "ra_more": "…and {count} more",
    "ra_btn_go": "✅ Read",
    "ra_btn_cancel": "❌ Cancel",
    "ra_progress": "⏳ Marking as read… {done}/{total}",
    "ra_done": "✅ Chats marked as read: <b>{count}</b>.",
    "ra_done_partial": "✅ Marked as read: <b>{ok}</b> of {total}.\n⚠️ Failed: {failed} — see the log.",
    "ra_none": "✅ No unread messages.",
    "ra_busy": "⏳ Already marking chats as read — please wait.",
    "ra_offline": "⚠️ Playerok is not connected.",
    "ra_search_failed": "⚠️ Couldn't get the chat list from Playerok, see the log.",

    # --- Digest time ---
    "dg_btn_time": "🕒 {time}",
    "dg_time_view": (
        "🕒 <b>Daily digest time</b>\n\n"
        "Now: <b>{time}</b> ({tz})\n\n"
        "Send the new time as a message, e.g. <code>20:30</code>."
    ),
    "dg_time_module_off": "<i>The digest is off — turn on «Daily digest» to receive it.</i>",
    "dg_time_saved": "✅ The digest will arrive at <b>{time}</b>.",
    "dg_time_bad": "Couldn't read the time. Use HH:MM, e.g. 20:30.",

    # --- Statistics ---
    "st_title": (
        '📈 <b>Sales statistics</b>\n'
        '<i>from Playerok, last 7 days</i>\n'
    ),
    "digest_stocks_block": (
        '\n'
        '\n'
        '📦 Auto-delivery stock:\n'
        '{stocks}'
    ),
    "st_offline": (
        '⚠️ Playerok is not connected.\n'
        'Statistics and the digest are available in online mode.'
    ),
    "st_failed": '⚠️ Could not load sales history from Playerok: {error}',
    "st_line_refunds": ' · ↩️ {count} ({amount})',
    "st_line": '• {day}: <b>{count}</b> pcs · {gross} (net {net})',
    "st_empty": 'No sales in the last 7 days.',
    "st_total_week": '7 days: <b>{count}</b> pcs · <b>{gross}</b> (net {net})',
    "st_total_month": '30 days: <b>{count}</b> pcs · <b>{gross}</b> (net {net})',

    # --- Auto-delivery: stocks and lots ---
    "ad_title": "📦 <b>Auto-delivery</b>",
    "ad_module_off": "🔴 The auto-delivery module is off — nothing is delivered («Global toggles»).",
    "ad_no_stocks": "No stocks yet. Create a stock, then link items to it: «🛍 Items» → item → «📦 Auto-delivery».",
    "ad_stock_label": "Stock {number} ({name})",
    "ad_stock_line": "📦 <b>{label}</b> — {left}",
    "ad_stock_line_lot": "🎁 {name}",
    "ad_stock_line_no_lots": "<i>no items</i>",
    "ad_hint": "Link an item: stock → «➕ Add item» or «🛍 Items» → item → «📦 Auto-delivery».",
    "ad_left": "{count} pcs.",
    "ad_btn_new_stock": "➕ New stock",
    "ad_stock_title": (
        "📦 <b>{name}</b>\n"
        "Type: {kind}\n"
        "Left: <b>{left}</b>\n"
        "Take off sale when empty: {deactivate}"
    ),
    "ad_kind_normal": "regular",
    "ad_kind_infinite": "♾ infinite — one entry for every buyer",
    "ad_stock_lots": "Items ({count}):",
    "ad_stock_no_lots": "No items yet — «➕ Add item».",
    "ad_lot_line": "• {mark}{name}",
    "ad_infinite_many": "⚠️ Entries in stock: {count} — only the first one will be delivered.",
    "ad_btn_view": "👀 View stock",
    "ad_btn_refill": "➕ Refill",
    "ad_btn_set_item": "✏️ Set entry",
    "ad_btn_infinite": "♾ Infinite: {state}",
    "ad_btn_deactivate": "🛑 Auto-pause: {state}",
    "ad_btn_delete_stock": "🗑 Delete stock",
    "ad_btn_add_lot": "➕ Add item",
    "ad_add_lot_title": (
        "➕ <b>Add item: {stock}</b>\n\n"
        "Pick an item. An item without a stock will be auto-delivered from here (this becomes its main stock). "
        "For an item that already has a stock, this one is added as an extra stock — manual delivery only.\n"
        "✅ — main here, ➕ — extra here, 📦N — main stock N."
    ),
    "ad_add_lot_empty": "No items found on Playerok.",
    "ad_lot_added": "✅ Item linked: {name}",
    "ad_lot_already": "This item is already delivered from this stock.",
    "ad_lot_already_extra": "This stock is already an extra stock of this item.",
    "ad_lot_added_extra": "➕ Added as an extra stock for: {name}. Manual delivery only — «📦 Extra».",
    "ad_stock_line_extra_lot": "➕ {name} <i>(extra)</i>",
    "ad_stock_extra_lots": "➕ Extra stock for items ({count}) — manual delivery:",
    "ad_lot_extras": "➕ Extra stocks — manual delivery («📦 Extra»):",
    "ad_lot_extra_line": "• {stock} ({left})",
    "ad_btn_open_extra": "➕ {stock}",
    "ad_btn_remove_extra": "✖️ Remove",
    "ad_btn_add_extra": "➕ Extra stock",
    "ad_choose_extra": (
        "Pick an extra stock. It is delivered from manually only — the «📦 Extra» button under "
        "«New deal» and in «⏳ Deals in progress». Auto-delivery stays on the main stock."
    ),
    "ad_extra_added": "➕ Extra stock added: {stock}.",
    "ad_extra_removed": "✖️ Extra stock removed: {stock} (the stock and its entries remain).",

    "ad_delete_confirm": (
        "🗑 Delete {name}?\n"
        "Items to unlink (main stock): {lots}. Removed as extra from items: {extra}.\n"
        "The stock file stays on disk: <code>{file}</code>"
    ),
    "ad_btn_delete_yes": "✅ Delete",
    "ad_stock_deleted": "🗑 Stock \"{name}\" deleted.",
    "ad_stock_missing": "Stock not found (config may have changed). Re-open the section.",
    "ad_enter_stock_name": (
        "➕ <b>New stock</b>\n\n"
        "Send a stock name, e.g. \"Gemini 18 months\". Only you see it."
    ),
    "ad_btn_name_as_lot": "📝 Name it after the item",
    "ad_bad_stock_name": "Send a text name, up to 60 characters.",
    "ad_stock_exists": "Stock \"{name}\" already exists — pick another name.",
    "ad_stock_created": "✅ Stock \"{name}\" created.",
    "ad_send_items": (
        "➕ <b>Refill stock \"{name}\"</b> — now {left}\n\n"
        "Send an entry as a message: <b>the whole message</b> — all lines and notes — becomes "
        "one entry, and that is what the buyer gets.\n"
        "Send entries one by one, then «✅ Done».\n\n"
        "Several entries in one message — separate them with a <code>---</code> line.\n"
        "A <code>.txt</code> file — one line = one entry (or blocks separated by <code>---</code>)."
    ),
    "ad_send_infinite": (
        "✏️ <b>Entry of stock \"{name}\"</b>\n\n"
        "Send the text every buyer will get (multi-line is fine). It replaces the current entry."
    ),
    "ad_items_added": "✅ Entries added: <b>{count}</b>. Now in stock: <b>{left}</b>",
    "ad_item_added": "✅ Entry {number} added:\n<code>{value}</code>",
    "ad_item_set": "✅ Entry saved.",
    "ad_no_items": "The message has no entries.",
    "ad_bad_file": "A .txt text file is needed.",
    "ad_view_title": "👀 <b>{name}</b> — entries: <b>{total}</b>",
    "ad_view_empty": "The stock is empty.",
    "ad_btn_delete_items": "🗑 Delete entry",
    "ad_delete_prompt": "🗑 Send the number of the entry to delete, e.g. <code>4</code>. One at a time.",
    "ad_item_deleted": "🗑 Entry {number} deleted: <code>{value}</code>",
    "ad_bad_number": "Send an entry number from 1 to {total}.",
    "ad_item_gone": "Entry {number} is no longer in stock (delivered or deleted) — the list is refreshed.",
    "ad_btn_done": "✅ Done",
    "ad_lot_title": "📦 <b>Item auto-delivery</b>\n🎁 {name}",
    "ad_lot_on": "Status: 🟢 on — {stock} ({left})",
    "ad_lot_off": "Status: 🔴 off",
    "ad_warn_module": "⚠️ The auto-delivery module is off — nothing is delivered («Global toggles»).",
    "ad_warn_status": "⚠️ The item is not on sale now: {status}.",
    "ad_warn_comment": (
        "⚠️ The item has a «Comment» — Playerok shows it to the buyer even without the bot. "
        "If it holds the same goods, the buyer gets them twice."
    ),
    "ad_btn_enable": "🟢 Turn on",
    "ad_btn_disable": "🔴 Turn off",
    "ad_btn_change_stock": "🔁 Change stock",
    "ad_btn_open_stock": "📦 {stock}",
    "ad_choose_stock": "Pick a stock for the item or create a new one:",
    "ad_lot_enabled": "✅ Auto-delivery on: {stock}.",
    "ad_lot_disabled": "🔴 Auto-delivery off (the stock and its entries are kept).",
    "ad_lot_not_found": "Item not found on Playerok.",
    "ad_legacy_title": (
        "📦 <b>Item \"{name}\"</b>\n"
        "Linked to stock \"{stock}\" by name, not found on the storefront."
    ),
    "ad_btn_unbind": "🔗 Unlink",
    "ad_offline": "⚠️ Playerok is not connected — cannot load the item.",
    "it_btn_autodelivery": "📦 Auto-delivery",
    "adn_btn_give": "📦 Deliver from stock",
    "adn_btn_again": "🔁 Deliver again",
    "adn_btn_done": "✅ Delivered",
    "adn_reason_empty": "stock \"{stock}\" is empty",
    "adn_reason_twin": (
        "the item looks like one linked to stock \"{stock}\" but is a different card — "
        "link it: «🛍 Items» → item → «📦 Auto-delivery»"
    ),
    "adn_reason_no_chat": "deal chat not found",
    "adn_reason_network": "no connection to Playerok (<code>{error}</code>)",
    "adn_reason_failed": "Playerok rejected the message (<code>{error}</code>)",
    "adn_given": "✅ Delivered manually.",
    "adn_marked": "✅ Marked: the buyer got the item.",

    # --- Quick replies ---
    "ar_title": "⌨️ <b>Quick replies</b>\n\nTemplates for buyers: type <code>!!command</code> in a chat and the response text is sent.\n\nCommands:",
    "ar_no_commands": "No commands yet.",
    "ar_btn_add": "➕ Add command",
    "ar_command_view": "Command: <code>{command}</code>\n\nResponse:\n{response}",
    "ar_btn_delete": "🗑 Delete",
    "ar_btn_edit": "✏️ Edit response",
    "ar_enter_new_response": "Send the new response text for command <code>{command}</code>.",
    "ar_edited": "✅ Response for <code>{command}</code> updated.",
    "ar_enter_command": "Send the command (e.g. <code>!hello</code>):",
    "ar_enter_response": "Send the response text. Variables: <code>$username</code>, <code>$chat_id</code>, <code>$date</code>, <code>$time</code>.",
    "ar_added": "✅ Command <code>{command}</code> added.",
    "ar_deleted": "🗑 Command <code>{command}</code> deleted.",
    "ar_missing": "Command not found (config may have changed). Re-open the section.",

    # --- Blacklist ---
    "bl_title": (
        '🚫 <b>Blacklist</b>\n'
        '\n'
        "Purchases by these buyers trigger a warning. After their first deal the bot remembers the buyer's ID, so changing the username won't help.\n"
        'Tap a username to remove it:'
    ),
    "bl_empty": "The blacklist is empty.",
    "bl_btn_add": "➕ Add username",
    "bl_enter_username": "Send the Playerok buyer username (case-insensitive):",
    "bl_added": "🚫 <code>{username}</code> added to the blacklist.",
    "bl_already": "<code>{username}</code> is already blacklisted.",
    "bl_removed": "✅ {username} removed from the blacklist.",
    "bl_missing": "Username not found (the list may have changed). Re-open the section.",

    # --- Daily digest ---
    "digest_text": (
        '📊 <b>Digest for {date}</b>\n'
        '\n'
        '🛒 Sales: <b>{sales}</b>\n'
        '💰 Revenue: <b>{revenue}</b> (net {net})\n'
        '↩️ Refunds: <b>{refunds}</b>\n'
        '💳 Balance: <b>{balance}</b>\n'
        '⏱ Uptime: <b>{uptime}</b>{stocks}'
    ),
    "digest_stock_line": "• {name} — <b>{stock}</b>",
    "digest_unavailable": "The digest module is unavailable.",

    # --- Notifications ---
    "nt_title": "🔔 <b>Notifications</b>\n\nTap to toggle:",
    "nt_new_deal": "New deal",
    "nt_delivery": "Delivery",
    "nt_new_message": "New messages",
    "nt_new_review": "New reviews",
    "nt_deal_problem": "Deal problems",
    "nt_deal_confirmed": "Deal confirmations",
    "nt_deal_rolled_back": "Deal rollbacks",
    "nt_item_raised": "Item raised",
    "nt_insufficient_balance": "Raise: balance and limit",
    "nt_errors": "Errors",
    "nt_stock_empty": "Empty stock",
    "nt_blacklist": "Blacklist deals",

    # --- Notification texts ---
    "notif_started": (
        "🐦 <b>FixerPlayerok started</b>\n"
        "👤 Account: <b>{username}</b>\n"
        "💰 Balance: <b>{balance}</b>\n"
        "🌙 Missed deals: <b>{missed_deals}</b>\n"
        "📩 New messages: <b>{unread_messages}</b>\n"
        "🎛 Enabled: {modules}"
    ),
    "notif_new_deal": (
        '🛒 <b>New deal</b>\n'
        '\n'
        '📂 <b>Section:</b> {section}\n'
        '🎁 <b>Item:</b> {item}\n'
        '👤 <b>Buyer:</b> {buyer}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '💰 <b>Price:</b> {price} ₽{autodelivery}\n'
        '🆔 <code>{chat_id}</code>'
    ),
    "menu_closed": '✖️ Menu closed.',
    "payout_line_balance": '💰 <b>Balance:</b> {balance} ₽',
    "payout_line_date": '🕒 <b>Date:</b> {date}',
    "payout_line_status": '📋 <b>Status:</b> {status}',
    "payout_line_method": '🏦 <b>Method:</b> {method}',
    "payout_line_amount": '💸 <b>Amount:</b> <code>-{amount} ₽</code>',
    "notif_system_lot": (
        '\n'
        '\n'
        '🎁 <b>Item:</b> {lot}'
    ),
    "notif_system_message": (
        '📢 <b>Playerok notice</b>\n'
        '\n'
        '💬 {text}{lot}'
    ),
    "notif_place_deal_chat": '🛒 Chat with buyer {buyer}',
    "notif_staff_finished": (
        '✅ <b>Chat finished</b>\n'
        '{place}\n'
        '👤 {staff}'
    ),
    "notif_staff_started": (
        '👀 <b>Looking at the chat…</b>\n'
        '{place}\n'
        '👤 {staff}'
    ),
    "notif_support_in_deal_chat": (
        '🛟 <b>Support in a deal</b>\n'
        '👤 {staff}\n'
        '\n'
        '🛒 <b>Buyer:</b> {buyer}\n'
        '🎁 <b>Item:</b> {item}\n'
        '\n'
        '💬 {text}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '<i>Reply to this message to answer in the deal chat</i>'
    ),
    "notif_support_message": (
        '🛟 <b>Playerok support</b>\n'
        '👤 {staff}\n'
        '\n'
        '💬 {text}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '<i>Reply to this message to answer support</i>'
    ),
    "deal_confirm_offline": '⚠️ Playerok is not connected — delivery cannot be confirmed now.',
    "deal_confirm_failed": '❌ Could not confirm delivery: {error}',
    "deal_confirm_not_ready": "⏳ Playerok doesn't see this deal yet. Press «Confirm delivery» again in a minute.",
    "deal_confirm_test": '✅ Delivery confirmed (test notification — nothing was sent to Playerok).',
    "deal_confirm_ok": '✅ Delivery confirmed.',
    "deal_btn_collapse": '➖ Collapse',
    "deal_btn_confirm": '✅ Confirm delivery',
    "deal_btn_confirm_short": '✅ Confirm',
    "deal_btn_extra": '📦 Extra',
    "dx_title": "📦 <b>Delivery from an extra stock</b>\n🎁 {item}\n👤 Buyer: {buyer}",
    "dx_choose": "📦 <b>Deliver from an extra stock</b> — pick a stock:",
    "dx_confirm": (
        "📦 <b>Deliver from the extra stock?</b>\n"
        "Stock: {stock}\n"
        "The buyer will get one entry in the deal chat."
    ),
    "dx_btn_yes": '✅ Deliver',
    "dx_btn_back": '↩️ Back',
    "dx_sample_stock": "Stock 2 (Bonus) · 5 pcs",
    "dx_none": '📦 The item of this deal has no extra stock.',
    "dx_ok": '📦 Sent to the buyer from «{stock}».',
    "dx_empty": '📦 Extra stock «{stock}» is empty.',
    "dx_failed": '❌ Not sent, the entry went back to the stock: {error}',
    "dx_doubtful": '⚠️ Playerok did not respond, delivery is unknown. The entry was taken from the stock (text in the log) — check the deal chat.',
    "dx_test": '📦 This is a test notification — nothing was sent to the buyer.',
    "notif_new_deal_short": (
        '🛒 <b>Section:</b> {section}\n'
        '🎁 <b>Item:</b> {item}\n'
        '👤 <b>Bought by:</b> {buyer}\n'
        '💰 <b>Price:</b> {price}\n'
        '🆔 <code>{chat_id}</code>'
    ),
    "notif_new_deal_autodelivery": (
        '\n'
        '🤖 <i>Auto-delivery is active</i>'
    ),
    "notif_delivery_ok": (
        '📦 <b>Item delivered</b>\n'
        '\n'
        '📂 <b>Section:</b> {section}\n'
        '🎁 <b>Item:</b> {item}\n'
        '📊 <b>Left in stock:</b> {stock}'
    ),
    "notif_delivery_failed": (
        "⚠️ <b>Item not delivered</b>\n\n"
        "📂 <b>Section:</b> {section}\n"
        "🎁 <b>Item:</b> {item}\n"
        "👤 <b>Buyer:</b> {buyer}\n"
        "❓ <b>Reason:</b> {reason}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "The buyer is waiting. «📦 Deliver from stock» sends an entry again."
    ),
    "notif_delivery_interrupted": (
        "⚠️ <b>Delivery interrupted</b>\n\n"
        "📂 <b>Section:</b> {section}\n"
        "🎁 <b>Item:</b> {item}\n"
        "👤 <b>Buyer:</b> {buyer}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "The bot restarted mid-delivery: the entry was taken from stock, but it is unknown "
        "whether it reached the buyer. Check the deal chat.\n"
        "«🔁 Deliver again» sends a new entry, «✅ Delivered» means the buyer got it."
    ),
    "notif_delivery_doubtful": (
        "⚠️ <b>Delivery uncertain</b>\n\n"
        "📂 <b>Section:</b> {section}\n"
        "🎁 <b>Lot:</b> {item}\n"
        "👤 <b>Buyer:</b> {buyer}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "{why} The item was taken from stock and is held for this deal — it won't go to another buyer.\n"
        "Check the deal chat: «✅ Arrived», «🔁 Send again» (the same item) or «↩️ Return to stock»."
    ),
    "adn_why_restart": "The bot restarted in the middle of delivery.",
    "adn_why_no_answer": "Playerok did not answer (<code>{error}</code>) and the chat could not be checked.",
    "adn_btn_arrived": "✅ Arrived",
    "adn_btn_resend": "🔁 Send again",
    "adn_btn_restore": "↩️ Return to stock",
    "adn_resent": "✅ The item was sent to the buyer again.",
    "adn_restored": "↩️ The item was returned to stock «{stock}».",
    "adn_already_done": "This delivery is already finished ({state}).",
    "adn_no_item": "No item for this deal in the delivery log.",
    "adn_resend_failed": "❌ Not sent: {error}\nThe item is still held for the deal.",
    "adn_still_doubtful": "⚠️ Playerok did not answer again — unknown whether it arrived. Check the deal chat.",
    "dw_give_doubtful": "⚠️ Playerok did not answer — unknown whether the item arrived. It is held for the deal.",
    "notif_stock_low": (
        "📉 <b>Stock is running low</b>\n\n"
        "📦 <b>Stock:</b> {stock}\n"
        "📊 <b>Left:</b> {left} pcs.\n\n"
        "Refill the stock before it runs out."
    ),
    "msg_photo_one": '🖼 <i>Photo</i>',
    "msg_photo_many": '🖼 <i>Photos: {count}</i>',
    "notif_new_message": (
        '💌 <b>Message from {username}!</b>\n'
        '💬:{text}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '🎁 <b>Item:</b> {item}{deal}'
    ),
    "notif_deal_id_line": '\n🆔 <b>ID:</b> <code>{deal_id}</code>',
    "notif_payout": (
        '💳 <b>Payout</b>\n'
        '\n'
        '{details}━━━━━━━━━━━━━━━━━━━\n'
        '💬 {text}'
    ),
    "notif_item_expiring": (
        "⏳ <b>Item will be delisted soon</b>\n\n"
        "🎁 <b>Item:</b> {item}\n"
        "📂 <b>Section:</b> {section}\n"
        "💰 <b>Price:</b> {price}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💬 {text}"
    ),
    "notif_item_expiring_soon_text": (
        "Your item will be taken off sale {until} — in {left}.\n\n"
        "Renew premium to extend the listing period"
    ),
    "it_btn_renew_premium": "⬆️ Renew premium",
    "nt_item_expiring": "Expires in a day",
    "test_item_expiring_soon": "⏳ Expires in a day",
    "left_hours": "{hours} h",
    "left_hours_minutes": "{hours} h {minutes} min",
    "left_minutes": "{minutes} min",
    "notif_item_expiring_plain": (
        "⏳ <b>Item will be delisted soon</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💬 {text}"
    ),
    "notif_new_review": (
        '⭐ <b>New review</b>\n'
        '\n'
        '👤 <b>Author:</b> {author}\n'
        '⭐ <b>Rating:</b> {rating}/5\n'
        '\n'
        '💬 {text}'
    ),
    "notif_deal_problem": (
        '⚠️ <b>Deal problem</b>\n'
        '\n'
        '📂 <b>Section:</b> {section}\n'
        '🎁 <b>Item:</b> {item}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '🆔 <b>Deal ID:</b> <code>{deal_id}</code>'
    ),
    "notif_deal_problem_resolved": (
        '✅ <b>Problem resolved</b>\n'
        '\n'
        '📂 <b>Section:</b> {section}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '🆔 <b>Deal ID:</b> <code>{deal_id}</code>'
    ),
    "notif_deal_confirmed": (
        "🤝 <b>Deal confirmed</b>\n\n"
        "📂 <b>Section:</b> {section}\n"
        "🎁 <b>Item:</b> {item}\n"
        "👤 <b>Buyer:</b> {buyer}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💰 <b>Price:</b> {price} ₽\n"
        "🆔 <code>{chat_id}</code>"
    ),
    "notif_deal_rolled_back": (
        '↩️ <b>Deal refunded</b>\n'
        '\n'
        '📂 <b>Section:</b> {section}\n'
        '🎁 <b>Item:</b> {item}'
    ),
    "notif_item_raised": (
        "⬆️ <b>Item raised</b>\n\n"
        "🎁 <b>Item:</b> {item}\n"
        "📊 <b>Place:</b> {place}\n"
        "💸 <b>Charged:</b> {spent} ₽\n"
        "🧾 {budget}"
    ),
    "notif_insufficient_balance": (
        "💸 <b>Not enough balance to raise</b>\n\n"
        "🎁 <b>Item:</b> {item}\n"
        "💰 <b>Needed:</b> {price} ₽\n"
        "📊 <b>Available:</b> {available} ₽"
    ),
    "notif_raise_limit": (
        "🛑 <b>Auto-raise limit reached</b>\n\n"
        "{scope}🧾 {budget}\n"
        "⏳ Next raise — after {until}"
    ),
    "raise_place": "{before} → 1",
    "raise_place_unknown": "by interval",
    "raise_budget_limit": "Spent {window}: <b>{total} ₽</b> of {limit} ₽",
    "raise_budget_free": "Spent {window}: <b>{total} ₽</b> (no limit)",
    "raise_window_day": "during the day",
    "raise_window_night": "at night",
    "raise_window_all": "today",
    "notif_error": (
        '🚨 <b>Fixer error</b>\n'
        '\n'
        '<pre>{error}</pre>'
    ),
    "notif_stock_empty": (
        '📭 <b>Stock is empty</b>\n'
        '\n'
        '📦 <b>Stock:</b> {stock}\n'
        '\n'
        'Refill the stock so auto-delivery keeps working.'
    ),
    "notif_stock_empty_paused": "⏸ This stock's items were taken off sale so nobody buys them without goods. Refill the stock and resume them in «🛍 Items».",
    "notif_item_expired": (
        "⌛ <b>Item taken off sale</b>\n\n"
        "🎁 <b>Item:</b> {item}\n"
        "📂 <b>Section:</b> {section}\n"
        "💰 <b>Price:</b> {price}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💬 {text}"
    ),
    "notif_item_expired_plain": (
        "⌛ <b>Item taken off sale</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💬 {text}"
    ),
    "notif_item_expired_bot_text": "Your item was taken off sale because the listing period (30 days) ended.",
    "nt_item_expired": "Item expired",
    "test_item_expired": "⌛ Item expired",
    "test_item_expired_plain": "⌛ Delisted (no item)",
    "notif_blacklist_deal": (
        '🚫 <b>Deal with a blacklisted buyer</b>\n'
        '\n'
        '📂 <b>Section:</b> {section}\n'
        '👤 <b>Buyer:</b> {buyer}\n'
        '🎁 <b>Item:</b> {item}\n'
        '━━━━━━━━━━━━━━━━━━━\n'
        '⚠️ Check the deal manually'
    ),
    "reply_sent": "✅ Sent to the Playerok chat.",
    "reply_failed": "❌ Failed to send: {error}",
    "reply_unknown": "Not sure where to send this: reply to a message notification.",
    "reply_offline": "🤬 No connection to Playerok — message not sent.",
    "reply_refused": "🤷 Playerok did not accept the message. Check the log: Settings → 📄 Logs.",

    # --- Settings ---
    "settings_title": "⚙️ <b>Settings</b>",
    "lg_title": '📄 <b>Logs</b> · {level}',
    "lg_empty": 'No records match these filters.',
    "lg_footer": '<i>Shown {shown} of {total} · page {page}/{pages} · file {size} MB</i>',
    "lg_lvl_all": '📜 All',
    "lg_lvl_info": 'ℹ️ Info',
    "lg_lvl_warn": '⚠️ Warnings',
    "lg_lvl_err": '❌ Errors',
    "lg_older": '◀️ Older',
    "lg_newer": 'Newer ▶️',
    "lg_dl_filtered": '📥 Filtered',
    "lg_dl_all": '📥 Whole file',
    "lg_dl_failed": '❌ File not sent: {error}',
    "sys_btn_logs": "📄 Logs",
    "bk_title": '💾 <b>Config backup</b>',
    "bk_contents": (
        'The archive contains:\n'
        '• 🎛 Global toggles and all bot settings\n'
        '• ⌨️ Quick replies\n'
        '• 📦 Auto-delivery: items and stock (the goods themselves)\n'
        '• 🔔 Notification settings\n'
        '• 🔑 Playerok account: cookies, user-agent, account proxy\n'
        '• ✈️ Telegram bot token and admin list\n'
        '• 💳 Last withdrawal method\n'
        '• 🚫 Blacklist\n'
        '• 🌙 Night message, digest time, timezone, auto-raise\n'
        '\n'
        'Not included: delivery ledger, saved proxies (🌐), caches and logs.\n'
        '📥 Import: current settings are saved to <code>storage/backups/</code> first, '
        'then the bot restarts.'
    ),
    "bk_warning": '⚠️ It contains cookies and the bot token — never share the archive.',
    "bk_btn_import": '📥 Import',
    "bk_btn_export": '📤 Export',
    "bk_export_caption": '💾 Fixer config backup.\n⚠️ It contains cookies and the bot token — never share it.',
    "bk_export_failed": '❌ Could not build the archive: {error}',
    "bk_send_file": '📥 Send the backup archive (<code>fixer-backup_….zip</code>) as a file to this chat.',
    "bk_err": 'Archive rejected: {error}',
    "bk_err_apply": 'Could not apply the archive: {error}',
    "bk_err_not_file": 'A file is needed — the .zip backup archive.',
    "bk_applied": '✅ Backup from <b>{date}</b> (account <b>{account}</b>) applied.',
    "bk_stocks": '📦 Auto-delivery stocks restored: <b>{count}</b>',
    "bk_tg_same": '✈️ Bot token and admins: unchanged',
    "bk_tg_changed": '✈️ Bot token and/or admins replaced from the archive',
    "bk_restarting": '🔄 Restarting…',
    "bk_started_line": '✅ Backup from {date} applied',
    "sys_btn_backup": "💾 Config backup",
    "sys_btn_update": "⬇️ Update from GitHub",
    "sys_update_checking": "⬇️ Checking the version on GitHub…",
    "sys_update_commit": "<code>{sha}</code> — {subject}",
    "sys_update_version_new": (
        "🆕 <b>Update available:</b> <code>{old}</code> → <code>{new}</code>\n\n"
        "Installed: {current}\n"
        "On GitHub: {latest}"
    ),
    "sys_update_version_latest": "✅ <b>Already up to date</b>\nInstalled: {current}",
    "sys_update_version_current": "Installed: {current}",
    "sys_update_version_no_github": "⚠️ GitHub did not respond: <code>{error}</code>",
    "sys_update_version_unknown": "⚠️ Cannot tell the version: {error}",
    "sys_update_confirm": (
        "Download the latest version from GitHub (<code>{repo}</code>) and restart Fixer?\n\n"
        "configs/, storage/, and your plugins/ are kept."
    ),
    "sys_btn_update_yes": "Yes, update",
    "sys_update_running": "⬇️ Downloading update from GitHub…",
    "sys_update_ok": "✅ {message}",
    "sys_update_ok_restart": (
        "✅ {message}\n{detail}\n\n🔁 Restarting with the new version… "
        "The panel will be back in a few seconds (/menu)."
    ),
    "sys_update_failed": "❌ Update failed: {message}",

    # --- UI Tests ---
    "sys_btn_tests": "🧪 Tests",
    "test_title": "🧪 <b>Notification Tests</b>",
    "test_user_message": "👤 Message from Test",
    "test_support_message": '🛟 Support chat',
    "test_new_deal": "🛒 New Deal",
    "test_deal_confirmed": "🤝 Deal Confirmed",
    "test_new_review": "⭐ New Review",
    "test_delivery_ok": "📦 Successful Delivery",
    "test_delivery_failed": "⚠️ Not delivered",
    "test_delivery_interrupted": "⚠️ Delivery interrupted",
    "test_delivery_doubtful": "⚠️ Delivery uncertain",
    "test_stock_low": "📉 Low stock",
    "test_error": "🚨 Error",
    "test_payout": "💳 Payout",
    "test_item_expiring": "⏳ Item delisting",
    "test_blacklist": '🚫 Blacklisted deal',
    "test_system_notice": '📢 Playerok notice',
    "test_staff_event": '👀 Viewing chat',
    "test_staff_finished": "✅ Chat finished",
    "test_item_expiring_plain": "⏳ Delisting (no item)",
    "test_deal_problem": "⚠️ Deal problem",
    "test_problem_resolved": "✅ Problem resolved",
    "test_rolled_back": "↩️ Deal refunded",
    "test_raise_limit": "🛑 Raise limit",
    "test_item_raised": "📈 Item raised",
    "test_no_balance": "💸 Low balance",
    "test_stock_empty": "📭 Stock empty",
    "test_started": "🐦 Bot started",
    "test_page_1": "📄 <b>Page 1:</b> messages, support, deals",
    "test_page_2": "📄 <b>Page 2:</b> problems, modules, service",
    "test_support_in_deal": '🛟 Support in a deal',

    # --- Plugins ---
    "pl_title": "🧩 <b>Plugins</b>\n\nLoaded from <code>plugins/</code>:",
    "pl_no_plugins": "No plugins found.",
    "pl_line": "{state} {name} <i>{version}</i>",
    "pl_btn_install": "➕ Install plugin",
    "pl_install_warning": (
        "⚠️ <b>Warning!</b> A plugin is executable Python code with full access to your "
        "account and server. Install plugins only from trusted sources.\n\n"
        "Send a <code>.py</code> file to install a plugin."
    ),
    "pl_installed": "✅ Plugin \"{name}\" installed and loaded.",
    "pl_install_failed": "❌ Failed to install plugin: {error}",
    "pl_toggled_on": "Plugin \"{name}\" enabled.",
    "pl_toggled_off": "Plugin \"{name}\" disabled.",
    "pl_delete_confirm": "Delete plugin \"{name}\"? Its handlers will be unloaded and the file removed from plugins/.",
    "pl_btn_delete_yes": "Yes, delete",
    "pl_deleted": "🗑 Plugin \"{name}\" deleted.",
    "sys_btn_clear": '🗑 Clear notifications',
    "clear_title": '🗑 <b>Clearing notifications</b>',
    "clear_today": '📅 Last 24 hours',
    "clear_week": '📅 Last 7 days',
    "clear_all": '🗑 All notifications',
    "clear_result": (
        '🗑 Messages deleted: {removed}\n'
        '⚠️ Errors: {failed}'
    ),

    # --- Связь с Playerok (playerok_link.py) ---
    "notif_playerok_unavailable": "⚠️ <b>Playerok is unavailable</b>\n\nRetrying in 30 s, 1 min, 2 min, 5 min and then every 5 min. I will let you know when it works.\n\n<b>Reason:</b> <code>{reason}</code>",
    "notif_playerok_connected": "✅ <b>Connected to Playerok</b>\n\nDeals and messages are tracked again.",
    "notif_playerok_lost": "⚠️ <b>Lost connection to Playerok</b>\n\nNo response for over 3 minutes. Reconnecting automatically — I will let you know when it is back.",
    "notif_playerok_restored": "✅ <b>Connection to Playerok restored</b>",
    "plink_btn_retry": "🔄 Retry connection",
    "plink_retry_started": "🔄 Retrying now…",
    "plink_already_connected": "✅ Playerok is already connected",
    # Token watchdog (token_watchdog.py) and new token input (tg/handlers/token_update.py)
    "notif_token_dead": "🔑 <b>Playerok token expired</b>\n\nAutomatic refresh via the refresh-cookie did not help. The bot is blind since {since}: deals are not visible, «New deal» and ⚡/👎 reactions are not working.\n\nTap «Update token» and paste the token, access and refresh cookies from your browser — with refresh the bot extends the session on its own.",
    "notif_token_restored": "✅ <b>Token is alive — the bot sees Playerok again</b>\n\nDowntime: {downtime}.",
    "notif_token_refreshed": "🔑 <b>Token refreshed automatically</b>\n\nThe session was renewed via the refresh-cookie — the bot kept working without downtime. No action needed.",
    "token_btn_update": "🔑 Update token",
    "token_input_prompt": "🔑 Send the cookies <b>token</b>, <b>access</b> and <b>refresh</b>: DevTools (F12) → Storage → Cookies → playerok.com, copy each value. One line «token=…; access=…; refresh=…», or in parts (the line is big, Telegram splits it into messages): token=…, then access=…, then refresh=… — I will apply everything myself once collected; tap «Done» to apply early. Other cookies (incl. __ddg5_) stay from the bot's previous session. A bare token (eyJ…) works too, but without refresh the bot cannot extend the session on its own.\n\nI will try to delete your message right away. Tap the button below to cancel.",
    "token_btn_done": "✅ Done",
    "token_part_ack": "🍪 Got part {n} ({chars} chars). Send the next one, or tap «Done» if that was all.",
    "token_part_soft": "🍪 A value seems cut off mid-way ({chars} chars). Send the continuation, or tap «Done» if that was all.",
    "token_part_junk": "🤔 This does not look like cookies (no «name=value»). Send a part like token=… / access=… / refresh=…, or tap «Done».",
    "token_btn_cancel": "❌ Cancel input",
    "token_input_cancelled": "Token input cancelled.",
    "token_not_a_token": "this does not look like cookies with token= or a token (eyJ…)",
    "token_bad_format": "🚫 Token rejected: {reason}\n\nSend it again as the next message or tap «Cancel input».",
    "token_checking": "⏳ Checking the token against the Playerok server…",
    "token_rejected": "🚫 The server rejected the token: {reason}\n\nSend it again as the next message or tap «Cancel input».",
    "token_network_error": "🌐 Network is down — could not verify the token. Input mode stays active, try again later.",
    "notif_token_applied": "✅ Token accepted ({username}) — saved, reconnecting to Playerok…",
    # Showcase guards and system alerts (showcase.py, core._tg_polling, token_watchdog.py)
    "notif_showcase_anomaly": "⚠️ <b>Showcase: strange server response</b>\n\nThe expired-items query returned {count} lots with foreign statuses ({statuses}). No «item expired» notifications were sent for them — this is the false-expiry guard.",
    "notif_expired_jump": "⚠️ <b>Showcase: sharp jump in expired lots</b> ({old} → {new}).\n\nBefore notifying, I will wait for a second pass: if the set repeats, everything will be sent.",
    "notif_dupe_detected": "🚨 <b>A second Fixer seems to be running with the same bot token</b>\n\nTelegram returned a getUpdates conflict (409): another instance is already polling. This instance's panel may be unstable.\n\nThis instance: {origin}",
    "notif_persisted_fallback": "🟨 <b>The site did not accept the hash of the «{operation}» operation</b>\n\nThe request went through with the full query text (fallback), but the hashes need an update soon: tools/graphql/build_hashes.py.\n\nInstance: {origin}",
    "test_playerok_unavailable": "⚠️ Playerok unavailable",
    "test_playerok_lost": "⚠️ Connection lost",
    "test_token_dead": "🔑 Token expired",
    "test_token_refreshed": "🔑 Token refreshed automatically",
    "test_token_restored": "✅ Token is alive",
    "test_playerok_then": "<i>↓ Once connected, the message turns into:</i>",
}
