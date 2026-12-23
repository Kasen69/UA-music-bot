"""Gemini API Service for generating music posts and analyzing images."""

import base64
import json
import logging
import mimetypes
import re
from pathlib import Path
from typing import Dict, Any, Optional, List

from shared.config import GEMINI_API_KEY, DEFAULT_MODEL

logger = logging.getLogger(__name__)


class GeminiService:
    """Interactions & models-based Gemini service for text and multimodal generation."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or GEMINI_API_KEY
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is not set. Please add it to your .env file.")

        self._client = None
        self.model = model or DEFAULT_MODEL

    @property
    def client(self):
        """Лінива ініціалізація клієнта Gemini для збереження пам'яті."""
        if self._client is None:
            from google import genai
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def _call_gemini_text(self, system_instruction: str, user_prompt: str) -> str:
        """
        Універсальний виклик Gemini API для тексту.
        Підтримує як Interactions API, так і класичний models.generate_content.
        """
        models_to_try = [self.model]
        for fallback in ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"]:
            if fallback not in models_to_try:
                models_to_try.append(fallback)

        last_error = None
        for current_model in models_to_try:
            # 1. Спроба через interactions.create (новий інтерфейс Google GenAI)
            try:
                if hasattr(self.client, "interactions") and hasattr(self.client.interactions, "create"):
                    interaction = self.client.interactions.create(
                        model=current_model,
                        system_instruction=system_instruction,
                        input=user_prompt,
                    )
                    out = getattr(interaction, "output_text", None) or getattr(interaction, "text", None)
                    if out:
                        return str(out)
            except Exception as e:
                logger.debug("interactions.create failed for %s: %s", current_model, e)
                last_error = e

            # 2. Спроба через models.generate_content (універсальний метод Google GenAI)
            try:
                from google.genai import types
                config = types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.75,
                    response_mime_type="application/json",
                )
                response = self.client.models.generate_content(
                    model=current_model,
                    contents=user_prompt,
                    config=config,
                )
                if response and response.text:
                    return response.text
            except Exception as e:
                logger.debug("models.generate_content with config failed for %s: %s", current_model, e)
                last_error = e

            # 3. Спроба без types.GenerateContentConfig
            try:
                full_prompt = f"System: {system_instruction}\n\nUser: {user_prompt}"
                response = self.client.models.generate_content(
                    model=current_model,
                    contents=full_prompt,
                )
                if response and response.text:
                    return response.text
            except Exception as e:
                logger.debug("models.generate_content basic failed for %s: %s", current_model, e)
                last_error = e

        raise RuntimeError(f"Не вдалося згенерувати відповідь через Gemini API: {last_error}")

    def _call_gemini_image(self, system_instruction: str, prompt_text: str, image_path: Path, mime_type: str) -> str:
        """
        Універсальний виклик Gemini API для мультимодальних зображень.
        """
        models_to_try = [self.model]
        for fallback in ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"]:
            if fallback not in models_to_try:
                models_to_try.append(fallback)

        last_error = None
        for current_model in models_to_try:
            # 1. Спроба через models.generate_content з PIL Image (швидко та надійно)
            try:
                from PIL import Image
                from google.genai import types

                with Image.open(image_path) as img:
                    img_copy = img.copy()

                config = types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.75,
                    response_mime_type="application/json",
                )
                response = self.client.models.generate_content(
                    model=current_model,
                    contents=[img_copy, prompt_text],
                    config=config,
                )
                if response and response.text:
                    return response.text
            except Exception as e:
                logger.debug("models.generate_content with PIL image failed for %s: %s", current_model, e)
                last_error = e

            # 2. Спроба через Files API + interactions.create
            try:
                if hasattr(self.client, "interactions") and hasattr(self.client.interactions, "create"):
                    uploaded_file = self.client.files.upload(file=str(image_path))
                    interaction = self.client.interactions.create(
                        model=current_model,
                        system_instruction=system_instruction,
                        input=[
                            {"type": "text", "text": prompt_text},
                            {
                                "type": "image",
                                "uri": uploaded_file.uri,
                                "mime_type": uploaded_file.mime_type or mime_type,
                            },
                        ],
                    )
                    out = getattr(interaction, "output_text", None) or getattr(interaction, "text", None)
                    if out:
                        return str(out)
            except Exception as e:
                logger.debug("interactions.create with uploaded file failed for %s: %s", current_model, e)
                last_error = e

        raise RuntimeError(f"Не вдалося проаналізувати зображення через Gemini API: {last_error}")

    def _parse_structured_post(self, raw_text: str, default_title: str) -> Dict[str, Any]:
        """Extract title, content, and hashtags from raw or JSON response."""
        cleaned = raw_text.strip()
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                return {
                    "title": data.get("title") or default_title,
                    "content": data.get("content") or cleaned,
                    "hashtags": data.get("hashtags") or [],
                }
            except Exception:
                pass

        try:
            data = json.loads(cleaned)
            if isinstance(data, dict):
                return {
                    "title": data.get("title") or default_title,
                    "content": data.get("content") or cleaned,
                    "hashtags": data.get("hashtags") or [],
                }
        except Exception:
            pass

        hashtags = re.findall(r"#\w+", raw_text)
        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]

        title = default_title
        if lines:
            first_line = lines[0].replace("#", "").replace("**", "").strip()
            if len(first_line) < 100:
                title = first_line

        return {
            "title": title,
            "content": raw_text.strip(),
            "hashtags": hashtags,
        }

    def generate_song_post(
        self,
        song_info: Dict[str, Any],
        custom_instructions: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate an engaging music review / social post about a song.
        """
        title = song_info.get("title", "Unknown Title")
        artist = song_info.get("artist", "")
        desc = song_info.get("description", "")
        url = song_info.get("url", "")

        system_instruction = (
            "Ти — редактор сучасного українського музичного Telegram-каналу UA Music. "
            "Пишеш так, як людина з хорошим музичним смаком ділиться знахідкою з друзями: живо, влучно, без канцеляризмів і штучного пафосу.\n\n"
            "ПРАВИЛА ПЕРЕВІРКИ ФАКТІВ (ОБОВ'ЯЗКОВО):\n"
            "1. Справжні автори: пиши виключно про виконавця/гурт, ігноруй назви сторонніх YouTube-каналів, перезаливів чи блогерів.\n"
            "2. Нерелевантне посилання: якщо передане посилання явно НЕ стосується музики (треку, кліпу, лайву, альбому), "
            "поверни у полі 'content' єдине речення: 'Це посилання не веде на музичний трек.'\n"
            "3. Жодних вигадок: НЕ вигадуй роки релізу, назви альбомів, факти біографії чи рядки пісні, якщо їх немає у вхідних даних або ти не впевнений на 100%.\n"
            "4. Адаптуй формат: якщо це окремий трек — пиши про трек, якщо альбом/EP — про реліз загалом.\n\n"
            "ЯК НАПИСАТИ ЦІКАВИЙ І ДОРЕЧНИЙ ТЕКСТ ('content'):\n"
            "- Довжина: суворо 400–750 символів (щоб пост разом із заголовком і хештегами комфортно влізав у ліміт підпису під фото Telegram — 1024 символи).\n"
            "- Структура з 3 частин:\n"
            "  1) Хук (1 короткий рядок): або справжня цитата з треку в «...» (ТІЛЬКИ якщо вона реально є в описі чи це дослівно відомий рядок), "
            "або свіже влучне спостереження про звучання/настрій без лапок.\n"
            "  2) Основа (1–2 короткі абзаци по 2–3 речення): чим саме чіпляє цей трек — саунд, вокал, інструменти, контраст, "
            "і для якого моменту дня чи стану він найкраще підходить.\n"
            "  3) Живе запитання в кінці (окремий рядок із 👇): конкретне й природне запитання під контекст треку, на яке хочеться відповісти в коментарях.\n"
            "- Емодзі: максимум 2–3 доречні емодзі на весь пост, не став їх у кожному реченні.\n\n"
            "СУВОРО ЗАБОРОНЕНІ ШІ-ШТАМПИ:\n"
            "Не використовуй фрази: «зануртесь у світ», «неповторна атмосфера», «візуальний маніфест», «унікальний вайб», "
            "«шукаєте музику...?», «не залишить байдужим», «музична подорож», «справжній смак життя», «гармонійне поєднання», «характерний стержень».\n\n"
            "АКТУАЛЬНІ ХЕШТЕГИ ('hashtags'):\n"
            "- Поверни масив із 4–6 точних, актуальних для пошуку в Telegram хештегів у форматі CamelCase (з # на початку, без пробілів і дефісів).\n"
            "- Склад тегів: 1) тег виконавця/гурту (наприклад #ОкеанЕльзи), 2) жанр українською (#УкраїнськийРок, #ІндіПоп, #Альтернатива, #Постпанк, #Електроніка, #Реп), "
            "3) релевантний тег спільноти/рубрики (#УкраїнськаМузика, #UAMusic, #НоваМузика або #УкраїнськаКласика / #Андеграунд / #НічнийПлейлист).\n"
            "- НЕ додавай сміттєві чи надто загальні англійські теги (#MusicBlog, #NewRock, #VisualAesthetic, #MusicRelease).\n\n"
            "ОРІЄНТИР СТИЛЮ (пиши в такому ж ритмі, не копіюй фрази):\n"
            "title: \"ДК Енергетик — Вулиця Схід\"\n"
            "content: \"Той випадок, коли три хвилини звучать як ціла нічна прогулянка спальним районом після дощу.\\n\\n"
            "🖤 У цьому треку все тримається на сухому басу, холодних гітарах і вокалі без зайвого надриву. "
            "Немає спроби сподобатися всім — є чесний настрій, який одразу впізнаєш із перших тактів.\\n\\n"
            "Найкраще заходить у навушниках пізно ввечері, коли місто вже стихло.\\n\\n"
            "👇 Який трек у вас зараз на повторі для вечірніх прогулянок?\"\n\n"
            "ФОРМАТ ВІДПОВІДІ:\n"
            "Повертай ТІЛЬКИ валідний JSON-об'єкт з полями:\n"
            "- 'title': короткий влучний заголовок українською (до 70 символів, бажано 'Виконавець — Назва' або яскравий короткий підзаголовок)\n"
            "- 'content': текст поста українською з чистими абзацами (\\n\\n)\n"
            "- 'hashtags': масив із 4–6 актуальних хештегів."
        )

        user_prompt = f"""
Дані про трек / реліз:
- Назва: {title}
- Виконавець / Джерело: {artist}
- Посилання: {url}
- Опис / Контекст: {desc[:900]}

Додаткові побажання редактора: {custom_instructions or "Напиши живий, доречний і цікавий пост для українського музичного Telegram-каналу без штампів."}

Поверни лише валідний JSON українською мовою.
"""
        raw_output = self._call_gemini_text(
            system_instruction=system_instruction,
            user_prompt=user_prompt,
        )
        return self._parse_structured_post(raw_output, default_title=f"Огляд: {title}")

    def analyze_image_and_generate_post(
        self,
        image_path: str,
        user_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Аналізує зображення (обкладинка альбому, постер, фото з концерту) та створює пост українською мовою.
        """
        path = Path(image_path)
        if not path.is_file():
            raise FileNotFoundError(f"Файл зображення не знайдено за шляхом: {image_path}")

        mime_type, _ = mimetypes.guess_type(str(path))
        if not mime_type or not mime_type.startswith("image/"):
            mime_type = "image/jpeg"

        system_instruction = (
            "Ти — редактор українського музичного Telegram-каналу UA Music. "
            "Тобі надсилають обкладинку релізу, постер або фото з концерту, і ти пишеш живий, доречний пост для підписників українською мовою.\n\n"
            "ПРАВИЛА:\n"
            "1. Зчитай контекст: якщо на зображенні є ім'я виконавця, назва треку/альбому чи афіша — обов'язково використай це в заголовку, тексті та хештегах.\n"
            "2. НЕ переказуй картинку буквально (підписник і так бачить фото перед очима). "
            "Замість сухого опису предметів передай емоцію, естетику, музичний настрій і асоціацію зі звучанням.\n"
            "3. Жодних вигадок: якщо артист чи реліз не підписані на зображенні — не вигадуй неіснуючу біографію чи назву альбому.\n"
            "4. Довжина 'content': суворо 350–650 символів (щоб ідеально влізало в підпис під фото Telegram). "
            "2 короткі живі абзаци + 1 природне запитання до підписників із 👇 в кінці. Максимум 2–3 емодзі.\n"
            "5. СУВОРО ЗАБОРОНЕНО ШІ-штампи: «зануртесь у світ», «візуальний маніфест», «витончений контраст», "
            "«неповторна атмосфера», «унікальний вайб», «не залишить байдужим».\n"
            "6. АКТУАЛЬНІ ХЕШТЕГИ (4–6 штук у CamelCase з #): тег артиста/релізу (якщо видно на фото), жанр/настрій українською "
            "та живі теги спільноти (#УкраїнськаМузика, #UAMusic, #Обкладинки, #НоваМузика тощо). Без сміттєвих англійських кліше.\n\n"
            "ФОРМАТ ВІДПОВІДІ:\n"
            "Повертай ТІЛЬКИ валідний JSON-об'єкт з полями:\n"
            "- 'title': короткий влучний заголовок українською (до 70 символів)\n"
            "- 'content': текст поста українською з чистими абзацами (\\n\\n)\n"
            "- 'hashtags': масив із 4–6 актуальних хештегів."
        )

        prompt_text = user_prompt or (
            "Проаналізуй цю обкладинку або музичне фото й напиши живий, атмосферний і доречний пост для українського музичного Telegram-каналу без кліше."
        )

        raw_output = self._call_gemini_image(
            system_instruction=system_instruction,
            prompt_text=prompt_text,
            image_path=path,
            mime_type=mime_type,
        )
        return self._parse_structured_post(
            raw_output,
            default_title=f"Аналіз зображення: {path.name}",
        )
