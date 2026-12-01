import io
import os
import threading
import requests
import speech_recognition as sr
from flask import Flask, request, jsonify

app = Flask(__name__)
recognizer = sr.Recognizer()

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

FRAUD_KEYWORDS = [
    # Казахский
    "құпия код", "құпия сөз", "смс код", "кодты айтыңыз", "код айтыңыз",
    "эцп", "эцқ", "кілтіңіз", "кілт", "банк қызметкері", "қауіпсіздік қызметі",
    "қауіпсіз шот", "шотты бұғаттау", "шотыңыз бұғатталды", "бұғатталды",
    "ақша аудару", "ақша аударыңыз", "несие рәсімдеу", "жеке дерек",
    "карта нөмірі", "жсн", "иин", "ұлттық банк", "код", "смс", "құпия",
    "тез арада", "шұғыл", "айтыңыз", "жіберіңіз",
    # Русский
    "секретный код", "смс код", "скажите код", "назовите код", "код из смс",
    "сотрудник банка", "безопасный счет", "безопасный счёт", "переведите деньги",
    "оформляют кредит", "номер карты", "эцп", "служба безопасности"
]


def find_keywords(text: str):
    return [kw for kw in FRAUD_KEYWORDS if kw in text]


def _post_telegram_message(message: str) -> None:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("[TG_SKIP] TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is empty", flush=True)
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        resp = requests.post(
            url,
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": message,
                "parse_mode": "Markdown",
            },
            timeout=5,
        )
        if resp.status_code != 200:
            print(f"[TG_ERROR] HTTP {resp.status_code}: {resp.text}", flush=True)
        else:
            print("[TG_OK] Alert sent to Telegram", flush=True)
    except Exception as e:
        print(f"[TG_EXC] {e}", flush=True)


def send_telegram_alert(transcript: str, matched: list[str]) -> None:
    matched_str = ", ".join(matched) if matched else "не указано"
    text_str = transcript if transcript else "не разобрано"
    message = (
        "🚨 *SAFECALL: ҚАУІПТІ ҚОҢЫРАУ / ТРЕВОГА!*\n"
        f"🔑 Совпадения: `{matched_str}`\n"
        f"🗣 Распознано: `{text_str}`"
    )
    threading.Thread(target=_post_telegram_message, args=(message,), daemon=True).start()


@app.route("/", methods=["GET"])
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "mode": "speech-to-text"}), 200


@app.route("/check-audio", methods=["POST"])
def check_audio():
    wav_bytes = request.get_data()
    if not wav_bytes or len(wav_bytes) < 1000:
        return jsonify({"alert": False, "reason": "empty_audio"}), 200

    recognized_texts = []
    matched_words = []

    try:
        with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
            audio_data = recognizer.record(source)

        # 1. Сначала казахский
        try:
            text_kk = recognizer.recognize_google(audio_data, language="kk-KZ").lower()
            if text_kk:
                recognized_texts.append(f"[kk-KZ] {text_kk}")
                matched_words.extend(find_keywords(text_kk))
        except sr.UnknownValueError:
            pass
        except sr.RequestError as e:
            print(f"[STT_ERROR] kk-KZ: {e}", flush=True)

        # 2. Русский вызываем только если совпадений ещё нет
        if not matched_words:
            try:
                text_ru = recognizer.recognize_google(audio_data, language="ru-RU").lower()
                if text_ru:
                    recognized_texts.append(f"[ru-RU] {text_ru}")
                    matched_words.extend(find_keywords(text_ru))
            except sr.UnknownValueError:
                pass
            except sr.RequestError as e:
                print(f"[STT_ERROR] ru-RU: {e}", flush=True)

    except Exception as e:
        print(f"[WAV_ERROR] {e}", flush=True)
        return jsonify({"alert": False, "error": str(e)}), 200

    # Убираем дубли в найденных словах, сохраняя порядок
    matched_words = list(dict.fromkeys(matched_words))
    alert = len(matched_words) > 0
    full_transcript = " | ".join(recognized_texts)

    if alert:
        print(f"[FRAUD DETECTED] Text: {full_transcript} | Matched: {matched_words}", flush=True)
        send_telegram_alert(full_transcript, matched_words)
    else:
        print(f"[CLEAN] Text: {full_transcript or 'noise/silence'}", flush=True)

    return jsonify({
        "alert": alert,
        "text": full_transcript,
        "matched": matched_words
    }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
