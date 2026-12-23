"""Unit tests verifying bot wiring, handlers, and bot-specific utilities."""

from types import SimpleNamespace

from bot.bot import create_dispatcher
from bot.handlers.channel import is_music_post
from bot.handlers.music import _build_output_filename
from bot.handlers.team import _has_access
from bot.services.team_service import build_announcement_messages
from bot.states import MusicState
from shared.config import ADMIN_IDS


def test_dispatcher_includes_all_routers():
    dp = create_dispatcher()
    router_names = [router.name for router in dp.sub_routers]
    assert router_names == ["rules", "channel", "music", "autobot", "team"]


def test_music_fsm_states_defined():
    assert MusicState.waiting_for_mp3 is not None
    assert MusicState.editing_metadata is not None
    assert MusicState.waiting_for_title is not None
    assert MusicState.waiting_for_performer is not None
    assert MusicState.waiting_for_cover is not None


def test_mp3_output_filename_builder():
    assert _build_output_filename({"filename": "raw.mp3", "changed_title": False, "changed_performer": False}) == "raw.mp3"
    assert (
        _build_output_filename(
            {
                "filename": "raw.mp3",
                "title": "Вулиця Схід",
                "performer": "ДК Енергетик",
                "changed_title": True,
                "changed_performer": True,
            }
        )
        == "ДК Енергетик - Вулиця Схід.mp3"
    )


def test_team_announcement_builder_chunks_and_escapes():
    mentions = [f"@user{i}" for i in range(1, 8)]
    messages = build_announcement_messages(
        text="Зідзвон <сьогодні> о 20:00 & планування",
        mentions=mentions,
        chunk_size=5,
    )

    assert len(messages) == 3
    assert messages[0] == "Зідзвон &lt;сьогодні&gt; о 20:00 &amp; планування"
    assert messages[1] == "@user1 @user2 @user3 @user4 @user5"
    assert messages[2] == "@user6 @user7"


def test_team_access_control():
    admin_id = next(iter(ADMIN_IDS))
    assert _has_access(admin_id, None) is True
    assert _has_access(999999, "Kasen69") is True
    assert _has_access(999999, "kasen69") is True
    assert _has_access(999999, "random_stranger") is False
    assert _has_access(999999, None) is False


def test_channel_is_music_post():
    audio_msg = SimpleNamespace(audio=object(), document=None)
    assert is_music_post(audio_msg) is True

    mp3_doc_msg = SimpleNamespace(
        audio=None,
        document=SimpleNamespace(file_name="song.mp3", mime_type="application/octet-stream"),
    )
    assert is_music_post(mp3_doc_msg) is True

    audio_mime_doc = SimpleNamespace(
        audio=None,
        document=SimpleNamespace(file_name="track.ogg", mime_type="audio/ogg"),
    )
    assert is_music_post(audio_mime_doc) is True

    text_msg = SimpleNamespace(audio=None, document=None)
    assert is_music_post(text_msg) is False
