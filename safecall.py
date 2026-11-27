import time
from flask import Flask, request, jsonify

app = Flask(__name__)

# Храним историю всплесков по device_id: {device_id: [timestamps]}
recent_spikes = {}

# Порог уровня звука на стороне сервера (подстраивается под реальный уровень INMP441)
SERVER_AMPLITUDE_THRESHOLD = 1800
# Сколько превышений порога нужно за WINDOW_SEC секунд для включения тревоги
SPIKES_REQUIRED = 3
WINDOW_SEC = 4.0


@app.route("/", methods=["GET"])
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "safecall"}), 200


@app.route("/check-audio", methods=["POST"])
def check_audio():
    data = request.get_json(silent=True) or {}
    device_id = str(data.get("device_id", "safecall_01"))
    try:
        amplitude = int(data.get("amplitude", 0))
    except (TypeError, ValueError):
        amplitude = 0

    now = time.time()
    history = recent_spikes.get(device_id, [])
    # Оставляем только свежие срабатывания в пределах окна времени
    history = [t for t in history if now - t <= WINDOW_SEC]

    if amplitude >= SERVER_AMPLITUDE_THRESHOLD:
        history.append(now)

    recent_spikes[device_id] = history
    alert = len(history) >= SPIKES_REQUIRED

    if alert:
        print(f"[ALERT] device={device_id} amplitude={amplitude} spikes={len(history)}", flush=True)
        # Сбрасываем счётчик после выдачи тревоги, чтобы не спамить подряд
        recent_spikes[device_id] = []
    else:
        print(f"[OK] device={device_id} amplitude={amplitude} spikes={len(history)}", flush=True)

    return jsonify({
        "alert": alert,
        "amplitude": amplitude,
        "spikes": len(history)
    }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
