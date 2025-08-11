# ======================
# bot.py
# ======================
"""
Main Telegram Bot. Uses python-telegram-bot v20+ (async).
Features:
- Accept mood via emoji/text/voice
- Analyze mood (sentiment.py)
- Query TMDb (tmdb_client.py) for mood -> genre mapping -> recommendations
- Provide buttons and a Web App entry for watch party
- Contains modular functions and ample comments
"""
import os
import logging
import asyncio
from functools import partial
from dotenv import load_dotenv

load_dotenv()

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile, WebAppInfo
)
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
)

# local modules
from sentiment import analyze_text_mood, transcribe_voice_ogg
from tmdb_client import search_movies, get_movie_details, get_watch_providers, get_genre_map, discover_by_genres

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "YOUR_TELEGRAM_TOKEN")
MINIAPP_URL = os.getenv("MINIAPP_URL", "https://yourdomain.com")  # your webapp url

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# mapping mood -> TMDb genre ids (example mapping)
MOOD_TO_GENRES = {
    "joy": ["35", "10749"],       # comedy, romance
    "sad": ["18", "10752"],       # drama, war
    "angry": ["28", "53"],        # action, thriller
    "scared": ["27", "53"],       # horror, thriller
    "romantic": ["10749", "35"],  # romance, comedy
    "neutral": ["18", "12"]       # drama, adventure
}

# --------------------
# Helpers
# --------------------
async def send_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Show a friendly menu with options to input mood, open mini app, or request watch party.
    """
    kb = [
        [InlineKeyboardButton("Send mood (emoji/text)", callback_data="mood_input")],
        [InlineKeyboardButton("Open Mini App", web_app=WebAppInfo(url=MINIAPP_URL))],
        [InlineKeyboardButton("Start Watch Party", callback_data="start_watchparty")]
    ]
    await update.effective_chat.send_message(
        "Hey! I'm your Mood-Based Movie Matchmaker 💖\nTell me how you're feeling (emoji, short note, or voice).",
        reply_markup=InlineKeyboardMarkup(kb)
    )

# --------------------
# Command handlers
# --------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_menu(update, context)

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "I can recommend movies based on how you feel.\n"
        "Send me an emoji, text like 'feeling sad', or a voice message. "
        "Use /start to see the menu."
    )

# --------------------
# Mood input handling
# --------------------
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    mood, score = analyze_text_mood(text)
    logger.info(f"Detected mood {mood} (score={score}) from text: {text}")
    await present_recommendations(update, context, mood, reason=f"text: {text}")

async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Telegram voice messages come as 'voice' (ogg) or 'audio'
    voice = update.message.voice or update.message.audio
    if not voice:
        await update.message.reply_text("Couldn't find a voice message in that update.")
        return

    # download file
    file = await context.bot.get_file(voice.file_id)
    tmp_path = f"/tmp/{voice.file_id}.ogg"
    await file.download_to_drive(tmp_path)

    # transcribe and analyze
    text = transcribe_voice_ogg(tmp_path)
    if not text:
        await update.message.reply_text("Sorry, I couldn't transcribe your voice message. Could you try a short text or emoji?")
        return
    mood, score = analyze_text_mood(text)
    logger.info(f"Transcribed voice -> '{text}' -> mood {mood}")
    await present_recommendations(update, context, mood, reason=f"voice: {text}")

# --------------------
# Recommendations pipeline
# --------------------
async def present_recommendations(update: Update, context: ContextTypes.DEFAULT_TYPE, mood: str, reason: str = ""):
    """
    Given a mood, map to genres and fetch 3-5 recommendations from TMDb.
    Send results with streaming provider links if available and watch party options.
    """
    await update.effective_chat.send_message(f"Detected mood: *{mood}* (via {reason})", parse_mode="Markdown")
    genre_ids = MOOD_TO_GENRES.get(mood, MOOD_TO_GENRES["neutral"])
    # TMDb expects ints, our mapping stored strings - convert:
    genre_ids_int = [int(g) for g in genre_ids]

    # discover movies by genre
    try:
        results = discover_by_genres(genre_ids_int, page=1)[:5]
    except Exception as e:
        logger.exception("Failed to fetch discover results")
        await update.effective_chat.send_message("Sorry, I couldn't reach the movie service. Try again later.")
        return

    if not results:
        await update.effective_chat.send_message("Hmm, I couldn't find movies for that mood. Want to try a different mood?")
        return

    # Build response messages with buttons to open mini app for details and watch party creation link
    for movie in results:
        title = movie.get("title")
        overview = movie.get("overview", "")[:280] + "..."
        tmdb_id = movie.get("id")
        providers = get_watch_providers(tmdb_id)  # may be empty
        provider_text = "No streaming info found."
        provider_button = None
        if providers:
            # try to extract flatrate / link
            flatrate = providers.get("flatrate") or providers.get("rent") or providers.get("buy")
            if flatrate:
                # list provider names
                names = ", ".join([p.get("provider_name") for p in flatrate])
                provider_text = f"Available via: {names}"
                # Some providers include link; otherwise link to TMDb page
        # Create inline buttons
        kb = [
            [InlineKeyboardButton("Open in Mini App", web_app=WebAppInfo(url=f"{MINIAPP_URL}/movie/{tmdb_id}"))],
            [InlineKeyboardButton("Start Watch Party", callback_data=f"watchparty_create:{tmdb_id}")]
        ]
        text = f"*{title}*\n{overview}\n\n{provider_text}"
        await update.effective_chat.send_message(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))

# --------------------
# Callback query handlers (menus)
# --------------------
async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    if data == "mood_input":
        await query.message.reply_text("Send an emoji, a short phrase (e.g., 'feeling sad'), or record a voice note and send it to me.")
    elif data == "start_watchparty":
        await query.message.reply_text("Pick a movie from my recommendations first, or send me a title to search with /search <title>.")
    elif data.startswith("watchparty_create:"):
        tmdb_id = int(data.split(":")[1])
        # call the webapp to create room
        # For demo: instruct user to open Mini App with a URL with create_room
        create_url = f"{MINIAPP_URL}/create_room"
        await query.message.reply_text(
            f"To create a watch party for movie id {tmdb_id}, open the Mini App and tap Create Watch Party.\n"
            f"Or use this direct miniapp: {MINIAPP_URL}/watchparty (open via the Mini App button)."
        )
    else:
        await query.message.reply_text(f"Unknown action: {data}")

# --------------------
# Search command
# --------------------
async def search_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = " ".join(context.args) if context.args else ""
    if not q:
        await update.message.reply_text("Usage: /search <movie or show name>")
        return
    results = search_movies(q)[:5]
    if not results:
        await update.message.reply_text("No results found.")
        return
    kb = []
    for m in results:
        kb.append([InlineKeyboardButton(m.get("title"), callback_data=f"open_movie:{m.get('id')}")])
    await update.message.reply_text("Search results:", reply_markup=InlineKeyboardMarkup(kb))

async def open_movie_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    if data.startswith("open_movie:"):
        mid = int(data.split(":")[1])
        # send a quick card and mini app link
        details = get_movie_details(mid)
        title = details.get("title")
        overview = details.get("overview", "")[:400] + "..."
        kb = [[InlineKeyboardButton("Open Details (Mini App)", web_app=WebAppInfo(url=f"{MINIAPP_URL}/movie/{mid}"))]]
        await q.message.reply_text(f"*{title}*\n{overview}", parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))

# --------------------
# Main
# --------------------
def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("search", search_cmd))
    app.add_handler(CallbackQueryHandler(callback_router))
    app.add_handler(CallbackQueryHandler(open_movie_callback, pattern=r"^open_movie:"))
    # Text messages
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    # Voice messages
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, handle_voice))

    logger.info("Starting Mood-Based Movie Matchmaker Bot...")
    app.run_polling()

if __name__ == "__main__":
    main()
