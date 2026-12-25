from src.gui.pages.base_input_page import BaseInputPage
from src.utils.icons import set_theme_icon


class ChatPage(BaseInputPage):
    """Страница чата с текстовым и голосовым вводом."""

    def __init__(self):
        super().__init__()
        self.side_panel_btn.setText("Чат")
        set_theme_icon(self.side_panel_btn, "text.svg")
        self.send_box.addVoiceButton()
        self.send_box.showVoiceButton()
