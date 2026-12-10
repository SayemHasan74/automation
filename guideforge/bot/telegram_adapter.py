"""Thin synchronous Messenger bridge onto python-telegram-bot's event loop."""
import asyncio
import html
from pathlib import Path
from typing import Any
from guideforge.bot.messenger import Messenger,Buttons
from guideforge.bot.formatting import split_text

class TelegramMessenger(Messenger):
    def __init__(self,bot: Any,user_id: int,loop: asyncio.AbstractEventLoop) -> None:self.bot=bot;self.user_id=user_id;self.loop=loop
    def call(self,coroutine: Any) -> Any:return asyncio.run_coroutine_threadsafe(coroutine,self.loop).result(timeout=180)
    def markup(self,buttons: Buttons | None) -> Any:
        if buttons is None:return None
        from telegram import InlineKeyboardButton,InlineKeyboardMarkup
        return InlineKeyboardMarkup([[InlineKeyboardButton(label,callback_data=data) for label,data in row] for row in buttons])
    def send_text(self,text: str, *, code: bool = False) -> int:
        identifier=0
        for chunk in split_text(text):
            message='<pre>'+html.escape(chunk)+'</pre>' if code else chunk
            identifier=self.call(self.bot.send_message(self.user_id,message,parse_mode='HTML' if code else None)).message_id
        return identifier
    def send_photo(self,path: Path,caption: str = '') -> int:
        with path.open('rb') as stream:return self.call(self.bot.send_photo(self.user_id,stream,caption=caption)).message_id
    def send_video(self,path: Path,caption: str = '') -> int:
        with path.open('rb') as stream:return self.call(self.bot.send_video(self.user_id,stream,caption=caption,supports_streaming=True,read_timeout=120,write_timeout=120)).message_id
    def send_document(self,path: Path,caption: str = '') -> int:
        with path.open('rb') as stream:return self.call(self.bot.send_document(self.user_id,stream,caption=caption)).message_id
    def edit_text(self,message_id: int,text: str,buttons: Buttons | None = None) -> None:self.call(self.bot.edit_message_text(text,chat_id=self.user_id,message_id=message_id,reply_markup=self.markup(buttons)))
    def ask_buttons(self,text: str,buttons: Buttons) -> int:return self.call(self.bot.send_message(self.user_id,text,reply_markup=self.markup(buttons))).message_id
