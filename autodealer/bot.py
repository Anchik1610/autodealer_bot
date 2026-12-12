"""Запуск Telegram-бота через стандартную библиотеку Python 3.11."""
import json
import os
import secrets
from html import escape
import time
from getpass import getpass
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from game import Dealer

ROOT = Path(__file__).resolve().parent
COMMANDS = {"start": "Мой салон", "market": "Авторынок", "garage": "Гараж",
            "catalog": "Каталог машин", "top": "Рейтинг дилеров",
            "quiz": "Викторина про машины", "fun": "Автомемы", "help": "Правила"}


class TelegramError(Exception):
    def __init__(self, data):
        self.code = data.get("error_code", 0)
        self.description = data.get("description", "")
        self.delay = data.get("parameters", {}).get("retry_after", 3)
        super().__init__(self.description)


def get_token():
    path = ROOT / ".env"
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token and path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("BOT_TOKEN="):
                token = line.partition("=")[2].strip().strip("'").strip('"')
    if not token:
        token = getpass("Вставь токен от @BotFather и нажми Enter (ввод скрыт): ").strip()
    number, _, secret = token.partition(":")
    if not number.isdigit() or not secret or not secret.replace("_", "").replace("-", "").isalnum():
        raise SystemExit("Проверь токен. В файле .env нужна строка BOT_TOKEN=твой_токен")
    return token


class Telegram:
    def __init__(self, token):
        self.base = "https://api.telegram.org/bot" + token + "/"
        self.files = {}

    def call(self, method, upload=None, **params):
        if upload is None:
            data = json.dumps(params).encode()
            mime = "application/json"
        else:
            boundary = secrets.token_hex(16)
            mime = "multipart/form-data; boundary=" + boundary
            parts = []
            for name, value in params.items():
                encoded = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
                parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"'
                              f'\r\n\r\n{encoded}\r\n').encode())
            parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="picture"; '
                          'filename="car.jpg"\r\nContent-Type: image/jpeg\r\n\r\n').encode())
            parts.extend([upload.read_bytes(), f"\r\n--{boundary}--\r\n".encode()])
            data = b"".join(parts)
        req = Request(self.base + method, data, {"Content-Type": mime})
        try:
            with urlopen(req, timeout=45) as response:
                result = json.load(response)
        except HTTPError as error:
            result = json.load(error)
        if not result.get("ok"):
            raise TelegramError(result)
        return result["result"]

    def process(self, game, update):
        callback = update.get("callback_query")
        if callback:
            try:
                self.call("answerCallbackQuery", callback_query_id=callback["id"])
            except TelegramError:
                pass
            message = callback.get("message", {})
            action = callback.get("data", "")
            if "|" not in action or callback["from"]["id"] != message.get("chat", {}).get("id"):
                return
        else:
            message = update.get("message", {})
            cmd = message.get("text", "").partition(" ")[0].partition("@")[0].lstrip("/")
            action = cmd if cmd in COMMANDS else "home"
        chat = message.get("chat", {})
        if chat.get("type") != "private":
            return
        text, rows, image = game.screen(chat["id"], action)
        keys = {"inline_keyboard": [
            [{"text": label, "callback_data": key} for label, key in row] for row in rows
        ]}
        first, _, rest = escape(text).partition("\n")
        caption = f"<b>{first}</b>\n{rest}"
        path = ROOT / "images" / (image + ".jpg")
        editing = bool(callback and message.get("photo"))
        if path.is_file():
            for _ in range(3):
                cached = self.files.get(image)
                source = cached or "attach://picture"
                upload = None if cached else path
                try:
                    if editing:
                        media = dict(type="photo", media=source, caption=caption, parse_mode="HTML")
                        sent = self.call("editMessageMedia", upload=upload, chat_id=chat["id"],
                                         message_id=message["message_id"], media=media, reply_markup=keys)
                    else:
                        sent = self.call("sendPhoto", upload=upload, chat_id=chat["id"],
                                         photo=source, caption=caption, parse_mode="HTML", reply_markup=keys)
                    if isinstance(sent, dict) and sent.get("photo"):
                        self.files[image] = sent["photo"][-1]["file_id"]
                    return
                except TelegramError as error:
                    if error.code != 400:
                        raise
                    if "message is not modified" in error.description:
                        return
                    if cached:
                        del self.files[image]
                    elif editing:
                        editing = False
                    else:
                        break
        # Текстовое меню доступно даже при отсутствии папки с иллюстрациями.
        self.call("sendMessage", chat_id=chat["id"], text=caption, parse_mode="HTML", reply_markup=keys)

    def run(self, game):
        me = self.call("getMe")
        if self.call("getWebhookInfo").get("url"):
            raise SystemExit("Этот бот уже подключён к webhook. Используй отдельного игрового бота.")
        self.call("setMyCommands", commands=[{"command": k, "description": v} for k, v in COMMANDS.items()])
        print(f"Запущен @{me['username']}. Открой его в Telegram и отправь /start. Остановка — Ctrl+C.")
        offset = 0
        while True:
            try:
                updates = self.call("getUpdates", offset=offset, timeout=25,
                                    allowed_updates=["message", "callback_query"])
                for update in updates:
                    try:
                        self.process(game, update)
                    except TelegramError as error:
                        if error.code not in (400, 403):
                            raise
                    offset = update["update_id"] + 1
            except TelegramError as error:
                if error.code in (401, 404, 409):
                    raise
                print("Telegram временно недоступен. Повторяю запрос.")
                time.sleep(error.delay)
            except (OSError, ValueError):
                print("Проверяю соединение с Telegram…")
                time.sleep(4)


def main():
    token = get_token()
    try:
        Telegram(token).run(Dealer())
    except TelegramError as error:
        if error.code == 409:
            raise SystemExit("Останови вторую копию бота.") from None
        raise SystemExit(f"Telegram вернул ошибку {error.code}. Проверь токен и подключение.") from None
    except (OSError, ValueError):
        raise SystemExit("Не удалось подключиться к Telegram. Проверь интернет.") from None
    except KeyboardInterrupt:
        print("Бот остановлен.")


if __name__ == "__main__":
    main()
    main()
