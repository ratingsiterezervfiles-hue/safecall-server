import io
import speech_recognition as sr
from flask import Flask, request, jsonify

app = Flask(__name__)
recognizer = sr.Recognizer()

# Словарь фраз мошенников (казахский + русский, в нижнем регистре)
FRAUD_KEYWORDS = [
    # Казахский язык
    "құпия код", "құпия сөз", "смс код", "кодты айтыңыз", "код айтыңыз",
    "эцп", "эцқ", "кілтіңіз", "банк қызметкері", "қауіпсіз шот",
    "шотты бұғаттау", "ақша аудару", "ақша аударыңыз", "несие рәсімдеу",
    "жеке дерек", "карта нөмірі", "жсн", "иин", "ұлттық банк", 
    "құпия код", "құпия сөз", "смс код", "кодты айтыңыз", "код айтыңыз",
    "эцп", "эцқ", "кілтіңіз", "кілт", "банк қызметкері", "қауіпсіздік қызметі",
    "қауіпсіз шот", "шотты бұғаттау", "шотыңыз бұғатталды", "бұғатталды",
    "ақша аудару", "ақша аударыңыз", "несие рәсімдеу", "жеке дерек",
    "карта нөмірі", "жсн", "иин", "ұлттық банк", "код", "смс", "құпия",
    "тез арада", "шұғыл", "айтыңыз", "жіберіңіз",
    # Русский язык
    "секретный код", "смс код", "скажите код", "назовите код", "код из смс",
    "сотрудник банка", "безопасный счет", "безопасный счёт", "переведите деньги",
    "оформляют кредит", "номер карты", "эцп", "служба безопасности", "секретный код", "смс код", "скажите код", "назовите код", "код из смс",
    "сотрудник банка", "безопасный счет", "безопасный счёт", "переведите деньги",
    "оформляют кредит", "номер карты", "эцп", "служба безопасности"
]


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

        # Проверяем распознавание сначала на казахском, затем на русском
        for lang in ("kk-KZ", "ru-RU"):
            try:
                text = recognizer.recognize_google(audio_data, language=lang).lower()
                if text:
                    recognized_texts.append(f"[{lang}] {text}")
                    for kw in FRAUD_KEYWORDS:
                        if kw in text and kw not in matched_words:
                            matched_words.append(kw)
            except sr.UnknownValueError:
                # Речь не распознана (просто шум/стук) -> игнорируем
                pass
            except sr.RequestError as e:
                print(f"[STT_ERROR] {lang}: {e}", flush=True)

    except Exception as e:
        print(f"[WAV_ERROR] {e}", flush=True)
        return jsonify({"alert": False, "error": str(e)}), 200

    alert = len(matched_words) > 0
    full_transcript = " | ".join(recognized_texts)

    if alert:
        print(f"[FRAUD DETECTED] Text: {full_transcript} | Matched: {matched_words}", flush=True)
    else:
        print(f"[CLEAN] Text: {full_transcript or 'noise/silence'}", flush=True)

    return jsonify({
        "alert": alert,
        "text": full_transcript,
        "matched": matched_words
    }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
