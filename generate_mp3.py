#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《時代華語》第一冊第16課〈在台灣旅行〉— 本機一次性批次生成 MP3 語音包腳本
========================================================================
功能特色：
1. 內建完整音檔清單（對話1/2、短文、聽力5題與20個選項、漫畫5頁、生詞49個）。
2. 自動建立 `audio/` 資料夾，檔名與 `lesson16_review.html` 內的 `AUDIO_CONFIG` 完全對應。
3. 具備「斷點續傳／自動跳過」機制：已經存在的 MP3 不會重複呼叫 API，省下額度。
4. 支援台灣腔調男聲與女聲（zh-TW-HsiaoChenNeural / zh-TW-YunJheNeural）。
"""

import os
import time
from urllib.parse import urlparse

try:
    import azure.cognitiveservices.speech as speechsdk
except ImportError:
    print("❌ 找不到 azure-cognitiveservices-speech 套件！")
    print("請先在終端機執行安裝指令：pip install azure-cognitiveservices-speech")
    raise SystemExit(1)

# ==============================================================================
# 1. 設定區（已套用您的 Foundry 端點，請填入真實的 API Key）
# ==============================================================================
FOUNDRY_TTS_ENDPOINT = "https://foundrydemoeddie.cognitiveservices.azure.com/"
API_KEY = "<...請填入您的 Foundry TTS API Key...>"

# 解析出 base_endpoint（與官方範例一致）
parsed = urlparse(FOUNDRY_TTS_ENDPOINT)
BASE_ENDPOINT = f"{parsed.scheme}://{parsed.netloc}"

# 台灣腔調聲線設定（Azure / Foundry 常用台灣國語語音名稱）
VOICE_FEMALE = "zh-TW-HsiaoChenNeural"  # 台灣溫柔女聲（旁白、短文、生詞）
VOICE_MALE = "zh-TW-YunJheNeural"       # 台灣自然男聲（對話、部分聽力題）

# 輸出資料夾（會自動建立在與此腳本相同的位置）
OUTPUT_DIR = "audio"

# 每次呼叫 API 後的間隔秒數（避免觸發頻率限制 Rate Limit）
REQUEST_DELAY_SEC = 0.5

# ==============================================================================
# 2. 完整語音清單（與 lesson16_review.html 的 AUDIO_CONFIG / VOCAB_BANK 完全對應）
# ==============================================================================
AUDIO_ITEMS = [
    # --- 對話一、對話二與短文 ---
    ("dialogue1", VOICE_FEMALE, "中明：國安，這次學校放假你有什麼計畫？國安：我還沒打算要做什麼，這次放假沒有上次放得那麼久，只放三天假，我不知道去哪裡比較好。中明：我覺得太魯閣不錯，有山又有河。國安：在哪裡？離台北遠不遠？中明：在花蓮，花蓮在台灣東部，離台北有點兒遠。你可以坐火車去，也可以開車去，差不多四個小時。國安：你去過嗎？中明：我小學六年級的時候去過，我很喜歡那裡。國安：那你打算去哪裡玩？中明：我想去合歡山，報紙上寫這幾天可能會下雪。國安：下雪！我還沒看過雪。合歡山在哪裡？中明：在臺灣的中部，日月潭也在附近。國安：日月潭很有名，我在書上看過，離合歡山近嗎？中明：不遠，我想去玩三天兩夜，先去日月潭，再去合歡山。國安：你記得多照一些相片給我看。"),
    ("dialogue2", VOICE_FEMALE, "中明：放假的時候，你去太魯閣了嗎？國安：我本來要去那裡，可是因為沒有車票了，所以後來決定去高雄玩。中明：高雄好玩嗎？國安：很好玩。我坐了三個半小時的火車，下了火車就坐捷運去西子灣了，那裡風景很漂亮。中明：你應該搭高鐵去，這樣更快，只需要一個半小時。國安：好，我下次一定要坐高鐵。你呢？這次旅行怎麼樣？中明：我玩得很開心，可是旅館的房間有點兒問題，浴室沒有水。國安：沒有水！那你怎麼洗澡？中明：後來我換了房間，旅館老闆說付一半的錢就好了。國安：合歡山下雪了嗎？冷不冷？中明：下雪了，很冷，風也很大，可是很好玩。你看，這是我照的相片。國安：你笑得好開心，風景真漂亮！"),
    ("reading", VOICE_FEMALE, "台灣四邊都是海，西邊有中國大陸、南邊有菲律賓；夏天沒有菲律賓那麼熱，冬天沒有中國北部那麼冷。台灣不大，比荷蘭小一點兒，從北到南只有三百八十五公里，但是有山、有海，風景漂亮的地方很多，而且交通很方便，從山上到海邊不需要太多時間，有的外國人覺得這樣很有意思。台灣最有名的城市是台北，台北的捷運又方便又乾淨，搭捷運上班、上學的人很多，來旅行的人也很喜歡搭台北的捷運。每年有很多外國人到台灣來旅行，他們喜歡去夜市，因為那裡的食物跟飲料非常多，也很熱鬧，還可以玩很多好玩的遊戲。最有名的食物是小籠包、牛肉麵跟珍珠奶茶，台灣人喜歡，很多外國人也很喜歡。"),

    # --- 漫畫 5 頁語音 ---
    ("comic_page1", VOICE_MALE, "中明：國安，這次學校放假你有什麼計畫？國安：我還沒打算要做什麼，這次放假沒有上次放得那麼久，只放三天假，我不知道去哪裡比較好。中明：我覺得太魯閣不錯，有山又有河。國安：在哪裡？離台北遠不遠？中明：在花蓮，花蓮在台灣東部，離台北有點兒遠。你可以坐火車去，也可以開車去，差不多四個小時。國安：你去過嗎？中明：我小學六年級的時候去過，我很喜歡那裡。"),
    ("comic_page2", VOICE_MALE, "國安：那你打算去哪裡玩？中明：我想去合歡山，報紙上寫這幾天可能會下雪。國安：下雪！我還沒看過雪。合歡山在哪裡？中明：在臺灣的中部，日月潭也在附近。國安：日月潭很有名，我在書上看過，離合歡山近嗎？中明：不遠，我想去玩三天兩夜，先去日月潭，再去合歡山。國安：你記得多照一些相片給我看。"),
    ("comic_page3", VOICE_MALE, "中明：放假的時候，你去太魯閣了嗎？國安：我本來要去那裡，可是因為沒有車票了，所以後來決定去高雄玩。中明：高雄好玩嗎？國安：很好玩。我坐了三個半小時的火車，下了火車就坐捷運去西子灣了，那裡風景很漂亮。中明：你應該搭高鐵去，這樣更快，只需要一個半小時。國安：好，我下次一定要坐高鐵。你呢？這次旅行怎麼樣？"),
    ("comic_page4", VOICE_MALE, "中明：我玩得很開心，可是旅館的房間有點兒問題，浴室沒有水。國安：沒有水！那你怎麼洗澡？中明：後來我換了房間，旅館老闆說付一半的錢就好了。"),
    ("comic_page5", VOICE_MALE, "國安：合歡山下雪了嗎？冷不冷？中明：下雪了，很冷，風也很大，可是很好玩。你看，這是我照的相片。國安：你笑得好開心，風景真漂亮！"),

    # --- 聽力測驗 5 題（題目 + 20 個選項，無文字純音檔） ---
    ("q1_prompt", VOICE_FEMALE, "第一題，這次學校放幾天假？"),
    ("q1_optA", VOICE_MALE, "兩天"),
    ("q1_optB", VOICE_MALE, "三天"),
    ("q1_optC", VOICE_MALE, "四天"),
    ("q1_optD", VOICE_MALE, "五天"),

    ("q2_prompt", VOICE_FEMALE, "第二題，中明什麼時候去過太魯閣？"),
    ("q2_optA", VOICE_MALE, "小學四年級的時候"),
    ("q2_optB", VOICE_MALE, "小學五年級的時候"),
    ("q2_optC", VOICE_MALE, "小學六年級的時候"),
    ("q2_optD", VOICE_MALE, "中學一年級的時候"),

    ("q3_prompt", VOICE_FEMALE, "第三題，放假的時候，國安後來去哪裡玩了？"),
    ("q3_optA", VOICE_MALE, "高雄西子灣"),
    ("q3_optB", VOICE_MALE, "花蓮太魯閣"),
    ("q3_optC", VOICE_MALE, "台中合歡山"),
    ("q3_optD", VOICE_MALE, "南投日月潭"),

    ("q4_prompt", VOICE_FEMALE, "第四題，從台北搭高鐵去高雄，需要多少時間？"),
    ("q4_optA", VOICE_MALE, "一個小時"),
    ("q4_optB", VOICE_MALE, "一個半小時"),
    ("q4_optC", VOICE_MALE, "三個半小時"),
    ("q4_optD", VOICE_MALE, "四個小時"),

    ("q5_prompt", VOICE_FEMALE, "第五題，中明住的旅館有什麼問題？"),
    ("q5_optA", VOICE_MALE, "房間太小了"),
    ("q5_optB", VOICE_MALE, "離車站太遠了"),
    ("q5_optC", VOICE_MALE, "沒有車票了"),
    ("q5_optD", VOICE_MALE, "浴室沒有水"),

    # --- 全部 49 個生詞 ---
    ("v01", VOICE_FEMALE, "旅行"), ("v02", VOICE_FEMALE, "放假"), ("v03", VOICE_FEMALE, "計畫"),
    ("v04", VOICE_FEMALE, "這次"), ("v05", VOICE_FEMALE, "上次"), ("v06", VOICE_FEMALE, "下次"),
    ("v07", VOICE_FEMALE, "離"),   ("v08", VOICE_FEMALE, "東"),   ("v09", VOICE_FEMALE, "西"),
    ("v10", VOICE_FEMALE, "南"),   ("v11", VOICE_FEMALE, "北"),   ("v12", VOICE_FEMALE, "部"),
    ("v13", VOICE_FEMALE, "中部"), ("v14", VOICE_FEMALE, "小學"), ("v15", VOICE_FEMALE, "中學"),
    ("v16", VOICE_FEMALE, "大學"), ("v17", VOICE_FEMALE, "年級"), ("v18", VOICE_FEMALE, "報紙"),
    ("v19", VOICE_FEMALE, "份"),   ("v20", VOICE_FEMALE, "下雪"), ("v21", VOICE_FEMALE, "雪"),
    ("v22", VOICE_FEMALE, "下雨"), ("v23", VOICE_FEMALE, "雨"),   ("v24", VOICE_FEMALE, "夜"),
    ("v25", VOICE_FEMALE, "本來"), ("v26", VOICE_FEMALE, "原來"), ("v27", VOICE_FEMALE, "後來"),
    ("v28", VOICE_FEMALE, "搭"),   ("v29", VOICE_FEMALE, "更"),   ("v30", VOICE_FEMALE, "浴室"),
    ("v31", VOICE_FEMALE, "廁所"), ("v32", VOICE_FEMALE, "洗澡"), ("v33", VOICE_FEMALE, "換"),
    ("v34", VOICE_FEMALE, "付"),   ("v35", VOICE_FEMALE, "一半"), ("v36", VOICE_FEMALE, "風"),
    ("v37", VOICE_FEMALE, "笑"),   ("v38", VOICE_FEMALE, "邊"),   ("v39", VOICE_FEMALE, "中國大陸"),
    ("v40", VOICE_FEMALE, "菲律賓"), ("v41", VOICE_FEMALE, "荷蘭"), ("v42", VOICE_FEMALE, "公里"),
    ("v43", VOICE_FEMALE, "公尺"), ("v44", VOICE_FEMALE, "公分"), ("v45", VOICE_FEMALE, "外國"),
    ("v46", VOICE_FEMALE, "上學"), ("v47", VOICE_FEMALE, "夜市"), ("v48", VOICE_FEMALE, "食物"),
    ("v49", VOICE_FEMALE, "遊戲"),
]

# ==============================================================================
# 3. 呼叫 Foundry TTS API 並儲存 MP3
# ==============================================================================
# 3. Azure Speech SDK 連線測試與批次合成 MP3
# ==============================================================================
def create_speech_config(voice: str) -> speechsdk.SpeechConfig:
    """建立 Azure SpeechConfig，並指定輸出格式為 MP3。"""
    speech_config = speechsdk.SpeechConfig(subscription=API_KEY, endpoint=BASE_ENDPOINT)
    speech_config.speech_synthesis_voice_name = voice
    speech_config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Audio16Khz32KBitRateMonoMp3
    )
    return speech_config


def test_connection() -> bool:
    """先檢查 Foundry TTS 連線與 API Key 是否正常，通過後才開始批次轉換。"""
    print(f"🔍 正在測試連線至：{BASE_ENDPOINT} ...")
    speech_config = create_speech_config(VOICE_FEMALE)
    # audio_config=None 代表不從喇叭播出來，只將音訊留在記憶體驗證
    synthesizer = speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=None)
    result = synthesizer.speak_text_async("測試").get()

    if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
        if result.audio_data and len(result.audio_data) > 0:
            print(f"✅ 連線測試通過！（取得測試音訊 {len(result.audio_data)} bytes）\n")
            return True
        else:
            print("❌ 連線成功，但回傳的音訊資料是空的，請檢查端點與區域設定。")
            return False
    elif result.reason == speechsdk.ResultReason.Canceled:
        details = result.cancellation_details
        print(f"❌ 連線測試失敗：{details.reason}")
        if details.reason == speechsdk.CancellationReason.Error:
            print(f"   錯誤詳情：{details.error_details}")
        return False
    return False


def synthesize_to_mp3(text: str, voice: str, out_path: str) -> int:
    """使用 Azure Speech SDK 合成語音並直接寫入 MP3 檔案，回傳檔案大小 (bytes)。"""
    speech_config = create_speech_config(voice)
    audio_config = speechsdk.audio.AudioOutputConfig(filename=out_path)
    synthesizer = speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=audio_config)

    result = synthesizer.speak_text_async(text).get()

    if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
        size = os.path.getsize(out_path) if os.path.exists(out_path) else 0
        if size == 0:
            raise RuntimeError("合成完成，但產生的 MP3 檔案大小為 0 bytes")
        return size
    elif result.reason == speechsdk.ResultReason.Canceled:
        details = result.cancellation_details
        err_msg = f"Canceled: {details.reason}"
        if details.reason == speechsdk.CancellationReason.Error:
            err_msg += f" | {details.error_details}"
        # 若失敗且有建立出空檔案，移除它方便下次重試
        if os.path.exists(out_path) and os.path.getsize(out_path) == 0:
            os.remove(out_path)
        raise RuntimeError(err_msg)
    else:
        raise RuntimeError(f"未預期的結果：{result.reason}")


def main():
    # 基本防呆檢查
    if API_KEY == "YOUR-TEMP-API-KEY" or not API_KEY.strip():
        print("⚠️ 請先打開 generate_audio.py，填入正確的 API_KEY！")
        return

    # 步驟 1：先檢查連線，不通過就停止
    if not test_connection():
        print("⛔ 連線檢查未通過，已取消批次生成。")
        return

    # 步驟 2：建立資料夾並開始批次生成
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    total = len(AUDIO_ITEMS)
    created = 0
    skipped = 0
    failed = 0

    print(f"🚀 開始批次生成語音包，共 {total} 個檔案 -> ./{OUTPUT_DIR}/")
    for idx, (key, voice, text) in enumerate(AUDIO_ITEMS, start=1):
        out_path = os.path.join(OUTPUT_DIR, f"{key}.mp3")

        # 若檔案已存在且非空，自動跳過（節省 API 額度）
        if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
            skipped += 1
            print(f"[{idx}/{total}] ⏭️  已存在，跳過：{out_path}")
            continue

        try:
            size = synthesize_to_mp3(text, voice, out_path)
            created += 1
            print(f"[{idx}/{total}] ✅ 完成：{out_path} ({size} bytes, {voice})")
            time.sleep(REQUEST_DELAY_SEC)
        except Exception as e:
            failed += 1
            print(f"[{idx}/{total}] ❌ 失敗：{out_path} -> {e}")

    print("\n================ 執行結果 ================")
    print(f"新生成：{created} 個 | 已跳過：{skipped} 個 | 失敗：{failed} 個")
    print(f"所有 MP3 檔案皆已儲存在：{os.path.abspath(OUTPUT_DIR)}")


if __name__ == "__main__":
    main()