"""Провайдер ИИ: GigaChat. Чтобы сменить ИИ, меняется только этот файл."""
import base64
import os
import tempfile
import uuid
from pathlib import Path

import requests

AUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
API = "https://gigachat.devices.sberbank.ru/api/v1"
CA_URL = "https://gu-st.ru/content/Other/doc/russian_trusted_root_ca.cer"
CA_FILE = Path(tempfile.gettempdir()) / "russian_ca.pem"
SYSTEM = ("Ты личный ИИ-помощник. Отвечай на языке пользователя, понятно, в Markdown. "
          "Отделяй факты от предположений и ничего не выдумывай. Поиска в интернете у тебя нет: "
          "цены давай только примерным диапазоном и предупреждай, что они могут быть устаревшими.")


class AIError(Exception):
    pass


def certificate():
    """Сбер использует сертификат Минцифры: скачиваем его один раз."""
    if not CA_FILE.exists():
        r = requests.get(CA_URL, timeout=30)
        r.raise_for_status()
        if "BEGIN CERTIFICATE" not in r.text:
            raise AIError("Не удалось скачать сертификат для GigaChat.")
        CA_FILE.write_text(r.text)
    return str(CA_FILE)


def call(url, **kwargs):
    r = requests.post(url, verify=certificate(), timeout=90, **kwargs)
    if r.status_code == 429:
        raise AIError("Слишком много запросов. Подожди немного и повтори.")
    if not r.ok:
        print("GigaChat:", r.status_code, r.text[:500], flush=True)  # ключа здесь нет
        hints = {401: "проверь GIGACHAT_AUTH_KEY", 402: "закончились токены"}
        raise AIError(f"Ошибка GigaChat {r.status_code}: {hints.get(r.status_code, 'смотри логи Render')}.")
    return r.json()


def ask(messages, image=None):
    key = os.getenv("GIGACHAT_AUTH_KEY")
    if not key:
        raise AIError("На сервере не задан GIGACHAT_AUTH_KEY.")
    try:
        token = call(AUTH_URL, data={"scope": "GIGACHAT_API_PERS"},
                     headers={"Authorization": f"Basic {key}", "RqUID": str(uuid.uuid4())})["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        history = [{"role": "system", "content": SYSTEM}]
        history += [{"role": "assistant" if m["role"] == "ai" else "user", "content": m["text"]}
                    for m in messages]
        file_id = None
        if image:  # фото сначала загружается, потом прикрепляется к вопросу
            photo = ("photo.jpg", base64.b64decode(image), "image/jpeg")
            file_id = call(f"{API}/files", headers=headers,
                           files={"file": photo}, data={"purpose": "general"})["id"]
            history[-1]["attachments"] = [file_id]
        try:
            answer = call(f"{API}/chat/completions", headers=headers,
                          json={"model": os.getenv("GIGACHAT_MODEL", "GigaChat-2-Pro"),
                                "messages": history})
            return answer["choices"][0]["message"]["content"]
        finally:
            if file_id:  # удаляем фото из хранилища Сбера
                try:
                    call(f"{API}/files/{file_id}/delete", headers=headers)
                except (AIError, requests.RequestException, ValueError):
                    pass
    except requests.exceptions.SSLError:
        raise AIError("Ошибка сертификата при связи с GigaChat.")
    except requests.RequestException:
        raise AIError("Сервер не смог связаться с GigaChat.")
    except (KeyError, IndexError, ValueError):
        raise AIError("GigaChat вернул непонятный ответ. Попробуй ещё раз.")
