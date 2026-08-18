from aiogram.fsm.state import State, StatesGroup

class CreateVideo(StatesGroup):
    waiting_audio = State()
    custom_style = State()
    edit_concept = State()
    edit_scene_prompt = State()
    edit_scene_style = State()
