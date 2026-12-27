"""Провайдер ИИ. Чтобы сменить ИИ, меняется только этот файл."""
import os
import requests

SYSTEM = ("Ты личный ИИ-помощник. Отвечай на языке пользователя, понятно, в Markdown. "
          "Отделяй факты от предположений и ничего не выдумывай. Поиска в интернете у тебя нет: "
          "цены давай только примерным диапазоном и предупреждай, что они могут быть устаревшими.")


class AIError(Exception):
    pass


def ask(messages, image=None):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise AIError("На сервере не задан GEMINI_API_KEY.")
    contents = [{"role": "model" if m["role"] == "ai" else "user",
                 "parts": [{"text": m["text"]}]} for m in messages]
    if image:  # фото добавляем к последнему вопросу
        contents[-1]["parts"].append({"inline_data": {"mime_type": "image/jpeg", "data": image}})
    model = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
    try:
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": key}, timeout=100,
            json={"systemInstruction": {"parts": [{"text": SYSTEM}]}, "contents": contents})
    except requests.RequestException:
        raise AIError("Нет связи с ИИ. Попробуй ещё раз.")
    if r.status_code == 429:
        raise AIError("Бесплатный лимит исчерпан. Подожди и повтори позже.")
    if not r.ok:
        print("Gemini:", r.status_code, r.text[:500], flush=True)  # ключа здесь нет
        raise AIError(f"Ошибка ИИ {r.status_code}. Подробности в логах Render.")
    try:
        parts = r.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)
    except (KeyError, IndexError, ValueError):
        raise AIError("ИИ не дал ответа. Переформулируй вопрос.")
