from flask import Flask, request, abort
from linebot import LineBotApi, WebhookHandler
from linebot.exceptions import InvalidSignatureError
from linebot.models import MessageEvent, TextMessage, TextSendMessage
import os
import requests
from datetime import datetime, timedelta

app = Flask(__name__)

# Renderの環境変数から取得
LINE_CHANNEL_ACCESS_TOKEN = os.environ['LINE_CHANNEL_ACCESS_TOKEN']
LINE_CHANNEL_SECRET = os.environ['LINE_CHANNEL_SECRET']
OPENWEATHER_API_KEY = os.environ['OPENWEATHER_API_KEY']
DEEPL_API_KEY = os.environ['DEEPL_API_KEY']

line_bot_api = LineBotApi(LINE_CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(LINE_CHANNEL_SECRET)

# 緯度経度取得
def get_lat_lon(city):
    url = f"http://api.openweathermap.org/geo/1.0/direct?q={city}&limit=1&appid={OPENWEATHER_API_KEY}"
    res = requests.get(url).json()
    if not res:
        return None, None
    return res[0]['lat'], res[0]['lon']

# 天気取得（今日と明日）
def get_weather(city):
    lat, lon = get_lat_lon(city)
    if lat is None:
        return "都市が見つかりませんでした。"

    url = f"https://api.openweathermap.org/data/2.5/onecall?lat={lat}&lon={lon}&exclude=minutely,alerts&units=metric&lang=ja&appid={OPENWEATHER_API_KEY}"
    data = requests.get(url).json()

    result = ""
    for i, day in enumerate([data['daily'][0], data['daily'][1]]):  # 今日と明日
        date = datetime.fromtimestamp(day['dt']).strftime("%Y-%m-%d")
        temp_max = day['temp']['max']
        temp_min = day['temp']['min']
        weather_desc = day['weather'][0]['description']
        result += f"{date}の天気: {weather_desc}\n最高気温: {temp_max}°C\n最低気温: {temp_min}°C\n"

        # 3時間ごとの降水確率
        result += "3時間ごとの降水確率:\n"
        # hourlyで今日or明日の時間帯だけ抽出
        start = 0 if i == 0 else 24
        end = 24 if i == 0 else 48
        for h in data['hourly'][start:end:3]:
            time = datetime.fromtimestamp(h['dt']).strftime("%H:%M")
            pop = int(h['pop'] * 100)
            result += f"{time}: {pop}%\n"
        result += "\n"

    return result.strip()

# DeepL翻訳
def translate_text(text, target_lang="EN"):
    url = "https://api-free.deepl.com/v2/translate"
    params = {
        "auth_key": DEEPL_API_KEY,
        "text": text,
        "target_lang": target_lang
    }
    res = requests.post(url, data=params).json()
    if "translations" in res:
        return res["translations"][0]["text"]
    return "翻訳に失敗しました。"

@app.route("/callback", methods=['POST'])
def callback():
    signature = request.headers['X-Line-Signature']
    body = request.get_data(as_text=True)
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    return 'OK'

@handler.add(MessageEvent, message=TextMessage)
def handle_message(event):
    text = event.message.text.strip()
    if text.endswith("天気"):
        city = text.replace("天気", "").strip()
        city_query = f"{city},JP"
        weather_jp = get_weather(city_query)
        weather_en = translate_text(weather_jp)
        reply = f"{weather_jp}\n\n(英訳)\n{weather_en}"
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
    else:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="「都市名 天気」と送ると今日と明日の天気（最高/最低気温、3時間ごとの降水確率）を返します。")
        )

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
