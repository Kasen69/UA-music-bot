import asyncio
import html
import logging
import re
import shutil
import tempfile
from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from bot.services.files import download_telegram_file
from bot.states import MusicState
from shared.config import DONATE_URL
from shared.logs import LogStorage
from shared.memory import free_memory
from shared.models import LogCategory, LogLevel
from shared.services.music import (
    check_mp3,
    extract_metadata,
    has_embedded_cover,
    is_image,
    is_mp3,
    prepare_cover_images,
    update_mp3_metadata,
)

logger = logging.getLogger(__name__)
router = Router(name="music")

_log_storage: LogStorage | None = None


def _get_logs() -> LogStorage:
    global _log_storage
    if _log_storage is None:
        _log_storage = LogStorage()
    return _log_storage


def _actor_name(user) -> str:
    if not user:
        return "Telegram Bot"
    if user.username:
        return f"@{user.username}"
    return user.full_name or f"TG:{user.id}"


def _cleanup_state_dir(data: dict) -> None:
    temp_dir = data.get("temp_dir")
    if temp_dir:
        shutil.rmtree(temp_dir, ignore_errors=True)


def _metadata_keyboard(has_changes: bool) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(text="✏️ Змінити назву", callback_data="mp3:edit_title"),
            InlineKeyboardButton(text="👤 Змінити автора", callback_data="mp3:edit_performer"),
        ],
        [
            InlineKeyboardButton(text="🖼 Змінити обкладинку", callback_data="mp3:edit_cover"),
        ],
        [
            InlineKeyboardButton(
                text="✅ Зберегти та надіслати MP3" if has_changes else "💾 Надіслати MP3",
                callback_data="mp3:save",
            ),
        ],
        [
            InlineKeyboardButton(text="❌ Скасувати", callback_data="mp3:cancel"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад до меню треку", callback_data="mp3:back")]
        ]
    )


def build_support_keyboard(donate_url: str | None = None) -> InlineKeyboardMarkup | None:
    """Return an inline URL button for voluntary project support if DONATE_URL is set."""
    raw_url = DONATE_URL if donate_url is None else donate_url
    url = raw_url.strip()
    if not url:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="☕ Підтримати проєкт", url=url)]
        ]
    )


def _format_metadata_card(data: dict) -> str:
    filename = html.escape(str(data.get("filename") or "track.mp3"))
    title = data.get("title")
    performer = data.get("performer")
    changed_title = bool(data.get("changed_title"))
    changed_performer = bool(data.get("changed_performer"))
    changed_cover = bool(data.get("changed_cover"))
    has_cover = bool(data.get("has_cover"))

    title_display = html.escape(str(title)) if title else "<i>не вказано</i>"
    if changed_title:
        title_display += " ✏️"

    performer_display = html.escape(str(performer)) if performer else "<i>не вказано</i>"
    if changed_performer:
        performer_display += " ✏️"

    if changed_cover:
        cover_display = "нова обкладинка ✅"
    elif has_cover:
        cover_display = "вбудована (без змін)"
    else:
        cover_display = "<i>відсутня</i>"

    return (
        "🎧 <b>Редактор метаданих MP3</b>\n\n"
        f"📁 <b>Файл:</b> <code>{filename}</code>\n"
        f"🎼 <b>Назва:</b> {title_display}\n"
        f"👤 <b>Автор:</b> {performer_display}\n"
        f"🖼 <b>Обкладинка:</b> {cover_display}\n\n"
        "Оберіть, що потрібно змінити, а потім натисніть <b>«Зберегти та надіслати MP3»</b>."
    )


def _build_output_filename(data: dict) -> str:
    original = str(data.get("filename") or "track.mp3")
    if data.get("changed_title") or data.get("changed_performer"):
        performer = (data.get("performer") or "").strip()
        title = (data.get("title") or "").strip()
        if performer and title:
            raw_name = f"{performer} - {title}.mp3"
        elif title:
            raw_name = f"{title}.mp3"
        else:
            raw_name = original
        cleaned = re.sub(r'[\\/:*?"<>|]+', "_", raw_name).strip()
        return cleaned if cleaned.lower().endswith(".mp3") else f"{cleaned}.mp3"
    return original


async def _send_metadata_card(target_message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    has_changes = bool(
        data.get("changed_title") or data.get("changed_performer") or data.get("changed_cover")
    )
    await state.set_state(MusicState.editing_metadata)
    await target_message.answer(
        _format_metadata_card(data),
        reply_markup=_metadata_keyboard(has_changes),
    )


# ==========================================
# /start, /mp3 (/meta), /cancel
# ==========================================


@router.message(Command("start"))
async def start_command(message: Message, state: FSMContext):
    data = await state.get_data()
    _cleanup_state_dir(data)
    await state.clear()

    support_kb = build_support_keyboard()
    support_line = (
        "\n\n☕ <b>Підтримка спільноти:</b>\n"
        "• <code>/support</code> — добровільно підтримати проєкт"
        if support_kb
        else ""
    )

    await message.answer(
        "👋 <b>Вітаємо у UA Music Bot!</b>\n\n"
        "🎧 <b>Метадані MP3 (тільки в Telegram):</b>\n"
        "• <code>/mp3</code> (або <code>/meta</code>) — змінити назву, автора та обкладинку MP3-файлу\n\n"
        "🤖 <b>AI-генератор постів (Gemini):</b>\n"
        "• <code>/song &lt;посилання на YouTube або назва&gt;</code> — створення посту/огляду\n"
        "• Надішліть будь-яке <b>фото</b> — аналіз зображення та генерація посту\n"
        "• <code>/help</code> — повний список команд"
        f"{support_line}",
        reply_markup=support_kb,
    )


@router.message(Command("support"))
async def support_command(message: Message):
    """Надсилає посилання на добровільну підтримку проєкту (Монобанка)."""
    support_kb = build_support_keyboard()
    if not support_kb:
        await message.answer("Наразі посилання на підтримку проєкту не налаштовано.")
        return

    await message.answer(
        "☕ <b>Добровільна підтримка UA Music</b>\n\n"
        "Якщо вам подобається те, що ми робимо для української музики, "
        "ви можете підтримати розвиток проєкту за кнопкою нижче. Дякуємо! 🖤",
        reply_markup=support_kb,
    )


@router.message(Command("mp3", "meta"))
async def mp3_command(message: Message, state: FSMContext):
    """Окрема команда для редагування метаданих (назви, автора, обкладинки) MP3-файлу."""
    data = await state.get_data()
    _cleanup_state_dir(data)
    await state.clear()

    await state.set_state(MusicState.waiting_for_mp3)
    await message.answer(
        "🎧 <b>Редактор метаданих MP3</b>\n\n"
        "Надішли <b>MP3-файл</b> (як аудіо або документ).\n"
        "Після завантаження ти зможеш змінити:\n"
        "• <b>Назву треку</b>\n"
        "• <b>Автора / виконавця</b>\n"
        "• <b>Обкладинку</b>\n\n"
        "<i>Для скасування в будь-який момент — /cancel.</i>"
    )


@router.message(Command("cancel"))
async def cancel_command(message: Message, state: FSMContext):
    data = await state.get_data()
    _cleanup_state_dir(data)
    free_memory()
    await state.clear()

    await message.answer(
        "❌ Операцію скасовано.\n\n"
        "Щоб відредагувати метадані MP3, введи /mp3."
    )


# ==========================================
# ОТРИМАННЯ MP3 (AUDIO / DOCUMENT)
# ==========================================


@router.message(MusicState.waiting_for_mp3, F.audio)
async def receive_mp3_audio(message: Message, state: FSMContext):
    audio = message.audio
    if not audio:
        return

    filename = audio.file_name or f"{audio.title or 'music'}.mp3"
    if not is_mp3(filename):
        await message.answer("❌ Потрібен саме MP3-файл.")
        return

    await save_mp3(
        file_id=audio.file_id,
        filename=filename,
        message=message,
        state=state,
        title=audio.title,
        performer=audio.performer,
    )


@router.message(MusicState.waiting_for_mp3, F.document)
async def receive_mp3_document(message: Message, state: FSMContext):
    document = message.document
    if not document:
        return

    filename = document.file_name or ""
    if not is_mp3(filename):
        await message.answer("❌ Потрібен саме MP3-файл.")
        return

    await save_mp3(
        file_id=document.file_id,
        filename=filename,
        message=message,
        state=state,
    )


async def save_mp3(
    file_id: str,
    filename: str,
    message: Message,
    state: FSMContext,
    title: str | None = None,
    performer: str | None = None,
):
    temp_dir = Path(tempfile.mkdtemp(prefix="music_meta_bot_"))
    filename = Path(filename.replace("\\", "/")).name
    mp3_path = temp_dir / filename

    try:
        await message.answer("⏳ Завантажую MP3 та читаю метадані...")

        await download_telegram_file(message.bot, file_id, mp3_path)

        is_valid = await asyncio.to_thread(check_mp3, mp3_path)
        if not is_valid:
            shutil.rmtree(temp_dir, ignore_errors=True)
            await message.answer("❌ Не вдалося прочитати цей MP3-файл.")
            return

        tag_title, tag_performer = await asyncio.to_thread(extract_metadata, mp3_path)
        has_cover = await asyncio.to_thread(has_embedded_cover, mp3_path)

        await state.update_data(
            temp_dir=str(temp_dir),
            mp3_path=str(mp3_path),
            filename=filename,
            title=tag_title or title,
            performer=tag_performer or performer,
            has_cover=has_cover,
            cover_path=None,
            changed_title=False,
            changed_performer=False,
            changed_cover=False,
        )

        await _send_metadata_card(message, state)

    except Exception:
        logger.exception("Помилка під час завантаження MP3")
        shutil.rmtree(temp_dir, ignore_errors=True)
        await message.answer("❌ Сталася помилка під час завантаження MP3.")


# ==========================================
# INLINE-МЕНЮ РЕДАГУВАННЯ МЕТАДАНИХ
# ==========================================


@router.callback_query(F.data == "mp3:edit_title")
async def cb_edit_title(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if not data.get("mp3_path"):
        await callback.answer("Сесія редагування завершилась. Введіть /mp3.", show_alert=True)
        return

    await state.set_state(MusicState.waiting_for_title)
    await callback.answer()
    if callback.message:
        current = html.escape(str(data.get("title") or "не вказано"))
        await callback.message.answer(
            f"✏️ <b>Введіть нову назву треку</b>\n<i>Поточна: {current}</i>",
            reply_markup=_back_keyboard(),
        )


@router.callback_query(F.data == "mp3:edit_performer")
async def cb_edit_performer(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if not data.get("mp3_path"):
        await callback.answer("Сесія редагування завершилась. Введіть /mp3.", show_alert=True)
        return

    await state.set_state(MusicState.waiting_for_performer)
    await callback.answer()
    if callback.message:
        current = html.escape(str(data.get("performer") or "не вказано"))
        await callback.message.answer(
            f"👤 <b>Введіть нового автора / виконавця</b>\n<i>Поточний: {current}</i>",
            reply_markup=_back_keyboard(),
        )


@router.callback_query(F.data == "mp3:edit_cover")
async def cb_edit_cover(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if not data.get("mp3_path"):
        await callback.answer("Сесія редагування завершилась. Введіть /mp3.", show_alert=True)
        return

    await state.set_state(MusicState.waiting_for_cover)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "🖼 <b>Надішліть нову обкладинку</b> (як фото або JPG/PNG/WEBP документ).",
            reply_markup=_back_keyboard(),
        )


@router.callback_query(F.data == "mp3:back")
async def cb_back_to_menu(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if not data.get("mp3_path"):
        await callback.answer("Сесія редагування завершилась. Введіть /mp3.", show_alert=True)
        return

    await callback.answer()
    if callback.message:
        await _send_metadata_card(callback.message, state)


@router.callback_query(F.data == "mp3:cancel")
async def cb_cancel_mp3(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    _cleanup_state_dir(data)
    free_memory()
    await state.clear()
    await callback.answer("Скасовано")
    if callback.message:
        await callback.message.answer("❌ Редагування MP3 скасовано. Для нового треку введи /mp3.")


@router.callback_query(F.data == "mp3:save")
async def cb_save_mp3(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if not data.get("mp3_path"):
        await callback.answer("Сесія редагування завершилась. Введіть /mp3.", show_alert=True)
        return

    has_changes = bool(
        data.get("changed_title") or data.get("changed_performer") or data.get("changed_cover")
    )
    if not has_changes:
        await callback.answer(
            "Спочатку змініть назву, автора або обкладинку!",
            show_alert=True,
        )
        return

    await callback.answer("Зберігаю метадані...")
    if callback.message:
        await finish(
            message=callback.message,
            state=state,
            actor=_actor_name(callback.from_user),
        )


# ==========================================
# ВВЕДЕННЯ НОВОЇ НАЗВИ / АВТОРА / ОБКЛАДИНКИ
# ==========================================


@router.message(MusicState.waiting_for_title, F.text)
async def receive_new_title(message: Message, state: FSMContext):
    new_title = (message.text or "").strip()
    if not new_title:
        await message.answer("⚠️ Назва не може бути порожньою. Введіть назву треку:")
        return

    await state.update_data(title=new_title[:200], changed_title=True)
    await _send_metadata_card(message, state)


@router.message(MusicState.waiting_for_performer, F.text)
async def receive_new_performer(message: Message, state: FSMContext):
    new_performer = (message.text or "").strip()
    if not new_performer:
        await message.answer("⚠️ Ім'я автора не може бути порожнім. Введіть автора:")
        return

    await state.update_data(performer=new_performer[:200], changed_performer=True)
    await _send_metadata_card(message, state)


@router.message(MusicState.waiting_for_cover, F.photo)
async def receive_cover_photo(message: Message, state: FSMContext):
    if not message.photo:
        return

    photo = message.photo[-1]
    data = await state.get_data()
    temp_dir = Path(data["temp_dir"])
    cover_path = temp_dir / "cover_raw.jpg"

    try:
        await download_telegram_file(message.bot, photo.file_id, cover_path)
        await state.update_data(cover_path=str(cover_path), changed_cover=True)
        await _send_metadata_card(message, state)
    except Exception:
        logger.exception("Помилка під час завантаження фото обкладинки")
        await message.answer("❌ Не вдалося завантажити фотографію. Спробуйте ще раз.")


@router.message(MusicState.waiting_for_cover, F.document)
async def receive_cover_document(message: Message, state: FSMContext):
    document = message.document
    if not document:
        return

    filename = document.file_name or ""
    if not is_image(filename):
        await message.answer("❌ Надішли фотографію або JPG/PNG/WEBP-файл.")
        return

    data = await state.get_data()
    temp_dir = Path(data["temp_dir"])
    extension = Path(filename).suffix.lower()
    cover_path = temp_dir / f"cover_raw{extension}"

    try:
        await download_telegram_file(message.bot, document.file_id, cover_path)
        await state.update_data(cover_path=str(cover_path), changed_cover=True)
        await _send_metadata_card(message, state)
    except Exception:
        logger.exception("Помилка під час завантаження файлу обкладинки")
        await message.answer("❌ Не вдалося завантажити обкладинку. Спробуйте ще раз.")


# ==========================================
# ЗБЕРЕЖЕННЯ МЕТАДАНИХ ТА ВІДПРАВЛЕННЯ MP3
# ==========================================


async def finish(
    message: Message,
    state: FSMContext,
    actor: str = "Telegram Bot",
):
    data = await state.get_data()
    temp_dir = Path(data["temp_dir"])
    mp3_path = Path(data["mp3_path"])
    out_filename = _build_output_filename(data)

    changed_title = bool(data.get("changed_title"))
    changed_performer = bool(data.get("changed_performer"))
    changed_cover = bool(data.get("changed_cover"))
    raw_cover = data.get("cover_path")

    try:
        await message.answer("⏳ Записую оновлені метадані у MP3...")

        embedded_cover: Path | None = None
        tg_thumb: Path | None = None
        if changed_cover and raw_cover:
            embedded_cover, tg_thumb = await asyncio.to_thread(
                prepare_cover_images,
                Path(raw_cover),
                temp_dir,
            )

        await asyncio.to_thread(
            update_mp3_metadata,
            mp3_path,
            data.get("title") if changed_title else None,
            data.get("performer") if changed_performer else None,
            embedded_cover,
        )

        logger.info("Метадані MP3 успішно оновлено: %s", mp3_path)

        await message.answer_audio(
            audio=FSInputFile(mp3_path, filename=out_filename),
            thumbnail=FSInputFile(tg_thumb) if tg_thumb else None,
            title=data.get("title"),
            performer=data.get("performer"),
        )

        changed_fields = []
        if changed_title:
            changed_fields.append("назва")
        if changed_performer:
            changed_fields.append("автор")
        if changed_cover:
            changed_fields.append("обкладинка")

        _get_logs().add(
            action="bot.mp3_metadata_updated",
            message=f'Оновлено метадані MP3 "{out_filename}" ({", ".join(changed_fields)})',
            user=actor,
            level=LogLevel.SUCCESS,
            category=LogCategory.AUDIO,
            details={
                "filename": out_filename,
                "title": data.get("title"),
                "performer": data.get("performer"),
                "changed": changed_fields,
            },
        )
    except Exception:
        logger.exception("Помилка під час збереження метаданих MP3")
        await message.answer("❌ Не вдалося оновити метадані цього MP3-файлу.")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        free_memory()
        await state.clear()
        await message.answer("🔄 Готово! Щоб відредагувати інший трек, введи /mp3.")


# ==========================================
# ПОВІДОМЛЕННЯ ПРО НЕПРАВИЛЬНИЙ ВВІД
# ==========================================


@router.message(MusicState.waiting_for_mp3)
async def wrong_mp3(message: Message):
    await message.answer(
        "🎵 Я очікую MP3-файл.\n\n"
        "Надішли його як аудіо або документ (або /cancel для скасування)."
    )


@router.message(MusicState.waiting_for_cover)
async def wrong_cover(message: Message):
    await message.answer(
        "🖼 Я очікую фотографію.\n\n"
        "Надішли її як фото або JPG/PNG/WEBP-файл.",
        reply_markup=_back_keyboard(),
    )


@router.message(MusicState.waiting_for_title)
async def wrong_title(message: Message):
    await message.answer("✏️ Надішли нову назву треку текстом.", reply_markup=_back_keyboard())


@router.message(MusicState.waiting_for_performer)
async def wrong_performer(message: Message):
    await message.answer("👤 Надішли нового автора текстом.", reply_markup=_back_keyboard())
