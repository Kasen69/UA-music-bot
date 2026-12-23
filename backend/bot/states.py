from aiogram.fsm.state import State, StatesGroup


class MusicState(StatesGroup):
    waiting_for_mp3 = State()
    editing_metadata = State()
    waiting_for_title = State()
    waiting_for_performer = State()
    waiting_for_cover = State()
