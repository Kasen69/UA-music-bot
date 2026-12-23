from pathlib import Path
from typing import Optional
from PIL import Image
from mutagen.id3 import ID3, ID3NoHeaderError, APIC, TIT2, TPE1
from mutagen.mp3 import MP3


ALLOWED_AUDIO_EXTENSIONS = {
    ".mp3",
    ".wav",
    ".flac",
    ".ogg",
    ".m4a",
    ".aac",
}


def is_mp3(filename: str) -> bool:
    return Path(filename).suffix.lower() == ".mp3"


def is_audio(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_AUDIO_EXTENSIONS


def is_image(filename: str) -> bool:
    return Path(filename).suffix.lower() in {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
    }


def check_mp3(path: Path) -> bool:
    try:
        audio = MP3(path)
        return audio.info is not None
    except Exception:
        return False


def extract_metadata(mp3_path: Path) -> tuple[str | None, str | None]:
    """Дістає назву та виконавця з ID3-тегів, якщо файл надіслали як документ."""
    try:
        tags = ID3(mp3_path)
        title = str(tags["TIT2"].text[0]) if "TIT2" in tags and tags["TIT2"].text else None
        performer = str(tags["TPE1"].text[0]) if "TPE1" in tags and tags["TPE1"].text else None
        return title, performer
    except Exception:
        return None, None


def has_embedded_cover(mp3_path: Path) -> bool:
    """Перевіряє, чи є вбудована обкладинка (APIC) у MP3-файлі."""
    try:
        tags = ID3(mp3_path)
        return bool(tags.getall("APIC"))
    except Exception:
        return False


def prepare_cover_images(source_path: Path, temp_dir: Path) -> tuple[Path, Path]:
    """
    Конвертує зображення у JPEG та створює два файли:
    1. embedded_path — для вшивання в ID3-тег MP3 (до 1000x1000 px).
    2. thumb_path — мініатюра для Telegram Bot API (до 320x320 px, < 200 КБ).
    """
    embedded_path = temp_dir / "embedded_cover.jpg"
    thumb_path = temp_dir / "tg_thumb.jpg"

    with Image.open(source_path) as img:
        if img.mode in ("RGBA", "LA", "P"):
            background = Image.new("RGB", img.size, (255, 255, 255))
            if img.mode == "P":
                img = img.convert("RGBA")
            background.paste(img, mask=img.split()[-1])
            img = background
        elif img.mode != "RGB":
            img = img.convert("RGB")

        # 1. Версія для вшивання в сам MP3-файл
        embedded_img = img.copy()
        embedded_img.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
        embedded_img.save(embedded_path, format="JPEG", quality=90, optimize=True)

        # 2. Мініатюра для відображення в плеєрі Telegram
        thumb_img = img.copy()
        thumb_img.thumbnail((320, 320), Image.Resampling.LANCZOS)
        thumb_img.save(thumb_path, format="JPEG", quality=85, optimize=True)

    return embedded_path, thumb_path


def update_mp3_metadata(
    mp3_path: Path,
    title: Optional[str] = None,
    performer: Optional[str] = None,
    jpeg_cover_path: Optional[Path] = None,
) -> None:
    """
    Оновлює вибрані ID3v2.3 метадані MP3-файлу (назву TIT2, автора TPE1 та/або обкладинку APIC),
    не зачіпаючи поля, які не передано.
    """
    try:
        tags = ID3(mp3_path)
    except ID3NoHeaderError:
        tags = ID3()

    if title is not None:
        tags.delall("TIT2")
        tags.add(TIT2(encoding=3, text=title))

    if performer is not None:
        tags.delall("TPE1")
        tags.add(TPE1(encoding=3, text=performer))

    if jpeg_cover_path is not None:
        tags.delall("APIC")
        tags.add(
            APIC(
                encoding=3,
                mime="image/jpeg",
                type=3,
                desc="Cover",
                data=jpeg_cover_path.read_bytes(),
            )
        )

    tags.save(
        mp3_path,
        v2_version=3,
    )


def replace_cover(
    mp3_path: Path,
    jpeg_cover_path: Path,
):
    """
    Замінює виключно обкладинку MP3 (ID3v2.3, JPEG),
    не зачіпаючи інші текстові метадані.
    """
    update_mp3_metadata(mp3_path=mp3_path, jpeg_cover_path=jpeg_cover_path)