"""Synchronous messaging boundary: command logic never imports Telegram."""
from abc import ABC,abstractmethod
from pathlib import Path
from typing import Any

Buttons=list[list[tuple[str,str]]]

class Messenger(ABC):
    @abstractmethod
    def send_text(self,text: str, *, code: bool = False) -> int:...
    @abstractmethod
    def send_photo(self,path: Path,caption: str = '') -> int:...
    @abstractmethod
    def send_video(self,path: Path,caption: str = '') -> int:...
    @abstractmethod
    def send_document(self,path: Path,caption: str = '') -> int:...
    @abstractmethod
    def edit_text(self,message_id: int,text: str,buttons: Buttons | None = None) -> None:...
    @abstractmethod
    def ask_buttons(self,text: str,buttons: Buttons) -> int:...

class FakeMessenger(Messenger):
    def __init__(self) -> None:self.events:list[dict[str,Any]]=[]
    def _send(self,kind: str,**data: Any) -> int:
        identifier=len(self.events)+1;self.events.append({'id':identifier,'kind':kind,**data});return identifier
    def send_text(self,text: str, *, code: bool = False) -> int:
        from guideforge.bot.formatting import split_text
        identifier=0
        for chunk in split_text(text):identifier=self._send('text',text=chunk,code=code)
        return identifier
    def send_photo(self,path: Path,caption: str = '') -> int:return self._send('photo',path=str(path),caption=caption)
    def send_video(self,path: Path,caption: str = '') -> int:return self._send('video',path=str(path),caption=caption)
    def send_document(self,path: Path,caption: str = '') -> int:return self._send('document',path=str(path),caption=caption)
    def edit_text(self,message_id: int,text: str,buttons: Buttons | None = None) -> None:self._send('edit',message_id=message_id,text=text,buttons=buttons)
    def ask_buttons(self,text: str,buttons: Buttons) -> int:return self._send('buttons',text=text,buttons=buttons)
