#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《時代華語》第一冊第16課〈在台灣旅行〉— 本機一次性批次生成 MP3 語音包腳本（TTS 預設設定版）
============================================================================================
功能特色：
1. 對話一（14句）與對話二（12句）皆「逐句獨立合成」，嚴格移除發言人名字（例如「中明：」「國安：」）。
   - 中明：zh-CN-Yunfan:DragonHDLatestNeural
   - 國安：zh-CN-Yunxiao:DragonHDFlashLatestNeural
2. 全程採用 Azure Speech SDK 預設純文字模式（speak_text_async），不加入任何 SSML、語速或額外停頓標籤。
3. 自動將單句 MP3 本地直接無損拼接（不額外塞入自訂靜音間隔、不需安裝 ffmpeg）為：
   - audio/dialogue1.mp3（d1_01 ~ d1_14）
   - audio/dialogue2.mp3（d2_01 ~ d2_12）
   - audio/comic_page1.mp3 ~ audio/comic_page5.mp3（對應各自漫畫頁數的對話句子）
   - audio/reading.mp3（reading_s1 ~ reading_s6）
   → 零額外 API 費用，且網頁內隱藏對話的每一句也都能直接播放對應的本地 MP3！
4. 補齊網頁內所有其餘語音路徑（生詞 49 個 + 生詞例句 49 句 + 語法例句 12 句 + 閱讀 6 句 +
   友美互動 5 句 + 套圈圈獨立詞 10 個 + 句子重組 15 句 + 聽力測驗 25 題／選項），完全無遺漏。
5. 啟動前先分別測試三組聲線連線（女聲、雲帆、雲霄），全部通過後才開始批次轉換。
6. 自動跳過已存在且非空的檔案，但預設「每次都重新拼接」dialogue1/2、comic_page1~5 與 reading，
   確保舊版單一聲線檔案一定會被新的雙男聲版本覆蓋。
"""

import os
import time
from urllib.parse import urlparse

# 僅在需要連線生成新音檔時才必須安裝 Azure Speech SDK（MERGE_ONLY 模式下無須依賴）
try:
    import azure.cognitiveservices.speech as speechsdk
except ImportError:
    speechsdk = None

# ==============================================================================
# 1. 設定區（已套用您的 Foundry 端點，請填入真實的 API Key）
# ==============================================================================
FOUNDRY_TTS_ENDPOINT = "https://foundrydemoeddie.cognitiveservices.azure.com/"
API_KEY = "<your_api_key_here>"  # 請填入您在 Azure Portal 取得的 TTS API Key

parsed = urlparse(FOUNDRY_TTS_ENDPOINT)
BASE_ENDPOINT = f"{parsed.scheme}://{parsed.netloc}"

# --- 角色與旁白聲線設定 ---
VOICE_ZHONGMING = "zh-CN-Yunfan:DragonHDLatestNeural"       # 中明（男聲 1 - DragonHD）
VOICE_GUOAN     = "zh-CN-Yunxiao:DragonHDFlashLatestNeural" # 國安（男聲 2 - DragonHD Flash）
VOICE_FEMALE    = "zh-TW-HsiaoChenNeural"                   # 旁白、短文、生詞、例句、友美（女聲）
VOICE_QUIZ_MALE = "zh-TW-YunJheNeural"                      # 聽力選擇題選項（男聲）

# --- 本地拼接「話與話之間」的靜音間隔設定（單位：毫秒 ms，不呼叫 TTS API）---
TURN_PAUSE_MS = 700                # 對話／漫畫話與話之間的間隔（500=較緊、700=適中、1000=較寬、0=無間隔）
READING_PAUSE_MS = 500             # 閱讀短文句與句之間的間隔（若不想更動閱讀間隔可維持或設為 0）

# --- 執行行為開關 ---
MERGE_ONLY = True                  # True = 不連線 API、不重錄單句，僅依上方間隔重新拼接並覆蓋現有 MP3
OVERWRITE_EXISTING = False         # 一般非對話檔案已存在時是否重抓（False 可省額度）
OVERWRITE_DIALOGUE_LINES = False   # 單句 d1_01~d2_12 若已存在是否重抓（想重錄對話時改 True）
ALWAYS_REBUILD_MERGED = True       # 每次都從單句重新拼接 dialogue1/2、comic_page1~5、reading
GENERATE_EXTRA_SENTENCES = True    # 補齊例句、語法、閱讀分句、友美、套圈圈、句子重組（確保網頁 100% 零缺漏）

OUTPUT_DIR = "audio"
REQUEST_DELAY_SEC = 0.45           # 僅為 API 呼叫節流間隔，不影響語音停頓或語速

# ==============================================================================
# 2. 完整語音資料清單（與 lesson16_review.html 的 AUDIO_CONFIG 完全對應）
# ==============================================================================
# 對話一、對話二單句（不含發言人名稱，雙男聲輪流）
DIALOGUE_LINES = [
    ("d1_01", VOICE_ZHONGMING, "國安，這次學校放假你有什麼計畫？"),
    ("d1_02", VOICE_GUOAN,     "我還沒打算要做什麼，這次放假沒有上次放得那麼久，只放三天假，我不知道去哪裡比較好。"),
    ("d1_03", VOICE_ZHONGMING, "我覺得太魯閣不錯，有山又有河。"),
    ("d1_04", VOICE_GUOAN,     "在哪裡？離台北遠不遠？"),
    ("d1_05", VOICE_ZHONGMING, "在花蓮，花蓮在台灣東部，離台北有點兒遠。你可以坐火車去，也可以開車去，差不多四個小時。"),
    ("d1_06", VOICE_GUOAN,     "你去過嗎？"),
    ("d1_07", VOICE_ZHONGMING, "我小學六年級的時候去過，我很喜歡那裡。"),
    ("d1_08", VOICE_GUOAN,     "那你打算去哪裡玩？"),
    ("d1_09", VOICE_ZHONGMING, "我想去合歡山，報紙上寫這幾天可能會下雪。"),
    ("d1_10", VOICE_GUOAN,     "下雪！我還沒看過雪。合歡山在哪裡？"),
    ("d1_11", VOICE_ZHONGMING, "在臺灣的中部，日月潭也在附近。"),
    ("d1_12", VOICE_GUOAN,     "日月潭很有名，我在書上看過，離合歡山近嗎？"),
    ("d1_13", VOICE_ZHONGMING, "不遠，我想去玩三天兩夜，先去日月潭，再去合歡山。"),
    ("d1_14", VOICE_GUOAN,     "你記得多照一些相片給我看。"),
    ("d2_01", VOICE_ZHONGMING, "放假的時候，你去太魯閣了嗎？"),
    ("d2_02", VOICE_GUOAN,     "我本來要去那裡，可是因為沒有車票了，所以後來決定去高雄玩。"),
    ("d2_03", VOICE_ZHONGMING, "高雄好玩嗎？"),
    ("d2_04", VOICE_GUOAN,     "很好玩。我坐了三個半小時的火車，下了火車就坐捷運去西子灣了，那裡風景很漂亮。"),
    ("d2_05", VOICE_ZHONGMING, "你應該搭高鐵去，這樣更快，只需要一個半小時。"),
    ("d2_06", VOICE_GUOAN,     "好，我下次一定要坐高鐵。你呢？這次旅行怎麼樣？"),
    ("d2_07", VOICE_ZHONGMING, "我玩得很開心，可是旅館的房間有點兒問題，浴室沒有水。"),
    ("d2_08", VOICE_GUOAN,     "沒有水！那你怎麼洗澡？"),
    ("d2_09", VOICE_ZHONGMING, "後來我換了房間，旅館老闆說付一半的錢就好了。"),
    ("d2_10", VOICE_GUOAN,     "合歡山下雪了嗎？冷不冷？"),
    ("d2_11", VOICE_ZHONGMING, "下雪了，很冷，風也很大，可是很好玩。你看，這是我照的相片。"),
    ("d2_12", VOICE_GUOAN,     "你笑得好開心，風景真漂亮！"),
]

# 聽力測驗 5 題與 20 個選項（題目女聲、選項男聲）
LISTENING_ITEMS = [
    ("q1_prompt", VOICE_FEMALE,    "第一題，這次學校放幾天假？"),
    ("q1_optA",   VOICE_QUIZ_MALE, "兩天"),
    ("q1_optB",   VOICE_QUIZ_MALE, "三天"),
    ("q1_optC",   VOICE_QUIZ_MALE, "四天"),
    ("q1_optD",   VOICE_QUIZ_MALE, "五天"),
    ("q2_prompt", VOICE_FEMALE,    "第二題，中明什麼時候去過太魯閣？"),
    ("q2_optA",   VOICE_QUIZ_MALE, "小學四年級的時候"),
    ("q2_optB",   VOICE_QUIZ_MALE, "小學五年級的時候"),
    ("q2_optC",   VOICE_QUIZ_MALE, "小學六年級的時候"),
    ("q2_optD",   VOICE_QUIZ_MALE, "中學一年級的時候"),
    ("q3_prompt", VOICE_FEMALE,    "第三題，放假的時候，國安後來去哪裡玩了？"),
    ("q3_optA",   VOICE_QUIZ_MALE, "高雄西子灣"),
    ("q3_optB",   VOICE_QUIZ_MALE, "花蓮太魯閣"),
    ("q3_optC",   VOICE_QUIZ_MALE, "台中合歡山"),
    ("q3_optD",   VOICE_QUIZ_MALE, "南投日月潭"),
    ("q4_prompt", VOICE_FEMALE,    "第四題，從台北搭高鐵去高雄，需要多少時間？"),
    ("q4_optA",   VOICE_QUIZ_MALE, "一個小時"),
    ("q4_optB",   VOICE_QUIZ_MALE, "一個半小時"),
    ("q4_optC",   VOICE_QUIZ_MALE, "三個半小時"),
    ("q4_optD",   VOICE_QUIZ_MALE, "四個小時"),
    ("q5_prompt", VOICE_FEMALE,    "第五題，中明住的旅館有什麼問題？"),
    ("q5_optA",   VOICE_QUIZ_MALE, "房間太小了"),
    ("q5_optB",   VOICE_QUIZ_MALE, "離車站太遠了"),
    ("q5_optC",   VOICE_QUIZ_MALE, "沒有車票了"),
    ("q5_optD",   VOICE_QUIZ_MALE, "浴室沒有水"),
]

# 49 個核心生詞
VOCAB_ITEMS = [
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

# 閱讀短文 6 句
READING_SENTENCES = [
    ("reading_s1", VOICE_FEMALE, "台灣四邊都是海，西邊有中國大陸、南邊有菲律賓；夏天沒有菲律賓那麼熱，冬天沒有中國北部那麼冷。"),
    ("reading_s2", VOICE_FEMALE, "台灣不大，比荷蘭小一點兒，從北到南只有三百八十五公里，但是有山、有海，風景漂亮的地方很多，而且交通很方便。"),
    ("reading_s3", VOICE_FEMALE, "從山上到海邊不需要太多時間，有的外國人覺得這樣很有意思。"),
    ("reading_s4", VOICE_FEMALE, "台灣最有名的城市是台北，台北的捷運又方便又乾淨，搭捷運上班、上學的人很多，來旅行的人也很喜歡搭台北的捷運。"),
    ("reading_s5", VOICE_FEMALE, "每年有很多外國人到台灣來旅行，他們喜歡去夜市，因為那裡的食物跟飲料非常多，也很熱鬧，還可以玩很多好玩的遊戲。"),
    ("reading_s6", VOICE_FEMALE, "最有名的食物是小籠包、牛肉麵跟珍珠奶茶，台灣人喜歡，很多外國人也很喜歡。"),
]

# 其餘網頁例句與互動語音（生詞例句 + 語法例句 + 友美 + 套圈圈 + 句子重組）
EXTRA_ITEMS = [
    # 生詞例句 v01_ex ~ v49_ex
    ("v01_ex", VOICE_FEMALE, "我喜歡去旅行，因為可以認識很多有趣的人。"),
    ("v02_ex", VOICE_FEMALE, "下個月放四天假，我打算帶家人去日本玩。"),
    ("v03_ex", VOICE_FEMALE, "他的計畫是畢業以後到美國去工作。"),
    ("v04_ex", VOICE_FEMALE, "這次放假只放三天假。"),
    ("v05_ex", VOICE_FEMALE, "上次我們吃牛肉麵，這次吃別的吧。"),
    ("v06_ex", VOICE_FEMALE, "我下次一定要坐高鐵去高雄。"),
    ("v07_ex", VOICE_FEMALE, "那家新的百貨公司離這裡遠嗎？"),
    ("v08_ex", VOICE_FEMALE, "花蓮在台灣東部，有山又有河。"),
    ("v09_ex", VOICE_FEMALE, "台灣西邊有中國大陸。"),
    ("v10_ex", VOICE_FEMALE, "我看過地圖，應該往南走。"),
    ("v11_ex", VOICE_FEMALE, "台灣從北到南有三百八十五公里。"),
    ("v12_ex", VOICE_FEMALE, "放假的時候，很多人喜歡到東部去玩。"),
    ("v13_ex", VOICE_FEMALE, "從中部坐車到南部去，差不多要兩個小時。"),
    ("v14_ex", VOICE_FEMALE, "我小學六年級的時候去過太魯閣。"),
    ("v15_ex", VOICE_FEMALE, "他在中學的時候很喜歡打籃球。"),
    ("v16_ex", VOICE_FEMALE, "我們從小學到大學都是同學。"),
    ("v17_ex", VOICE_FEMALE, "我弟弟是小學四年級的學生。"),
    ("v18_ex", VOICE_FEMALE, "爸爸每天早上一起床就看報紙。"),
    ("v19_ex", VOICE_FEMALE, "他每天早上買一份報紙。"),
    ("v20_ex", VOICE_FEMALE, "因為最近常常下雪，所以交通很不方便。"),
    ("v21_ex", VOICE_FEMALE, "我還沒看過雪，很想去合歡山。"),
    ("v22_ex", VOICE_FEMALE, "我本來想去看電影，後來下雨了。"),
    ("v23_ex", VOICE_FEMALE, "從昨天晚上到現在，已經下了十個小時的雨了。"),
    ("v24_ex", VOICE_FEMALE, "我跟朋友去玩三天兩夜。"),
    ("v25_ex", VOICE_FEMALE, "我本來要去太魯閣，可是沒有車票了。"),
    ("v26_ex", VOICE_FEMALE, "我家原來有三隻狗，後來送朋友一隻。"),
    ("v27_ex", VOICE_FEMALE, "後來我換了房間，老闆說付一半的錢就好。"),
    ("v28_ex", VOICE_FEMALE, "聽說高鐵很快，你搭過沒有？"),
    ("v29_ex", VOICE_FEMALE, "今年的表演比去年的更有意思。"),
    ("v30_ex", VOICE_FEMALE, "旅館的房間有點兒問題，浴室沒有水。"),
    ("v31_ex", VOICE_FEMALE, "捷運站的廁所很乾淨。"),
    ("v32_ex", VOICE_FEMALE, "我每天洗了澡就睡覺。"),
    ("v33_ex", VOICE_FEMALE, "我想先換衣服再去運動。"),
    ("v34_ex", VOICE_FEMALE, "你先幫我付，我明天再給你錢。"),
    ("v35_ex", VOICE_FEMALE, "為什麼她咖啡喝了一半就不喝了？"),
    ("v36_ex", VOICE_FEMALE, "晚上的風很舒服，我們一起出去走走吧。"),
    ("v37_ex", VOICE_FEMALE, "這張照片裡的人都笑得很開心。"),
    ("v38_ex", VOICE_FEMALE, "左邊的照片比右邊的好看。"),
    ("v39_ex", VOICE_FEMALE, "台灣西邊有中國大陸。"),
    ("v40_ex", VOICE_FEMALE, "台灣南邊有菲律賓。"),
    ("v41_ex", VOICE_FEMALE, "台灣不大，比荷蘭小一點兒。"),
    ("v42_ex", VOICE_FEMALE, "台灣從北到南有三百八十五公里。"),
    ("v43_ex", VOICE_FEMALE, "前面一百公尺有一個捷運站。"),
    ("v44_ex", VOICE_FEMALE, "這本書有二十公分長。"),
    ("v45_ex", VOICE_FEMALE, "每年有很多外國人到台灣來旅行。"),
    ("v46_ex", VOICE_FEMALE, "我每天上學以前，一定先在家吃早飯。"),
    ("v47_ex", VOICE_FEMALE, "夜市裡有很多有名的食物，又便宜又好吃。"),
    ("v48_ex", VOICE_FEMALE, "夏天的時候，食物不能在外面放太久。"),
    ("v49_ex", VOICE_FEMALE, "他喜歡玩手機遊戲，差不多每天玩兩個小時。"),
    # 語法例句 g1_ex1 ~ g6_ex2
    ("g1_ex1", VOICE_FEMALE, "我沒有她那麼瘦。"),
    ("g1_ex2", VOICE_FEMALE, "這次放假沒有上次放得那麼久。"),
    ("g2_ex1", VOICE_FEMALE, "我打網球打得沒有哥哥那麼好。"),
    ("g2_ex2", VOICE_FEMALE, "妹妹買衣服買得沒有姊姊那麼多。"),
    ("g3_ex1", VOICE_FEMALE, "花蓮離台北有點兒遠。"),
    ("g3_ex2", VOICE_FEMALE, "日本離臺灣真的很近。"),
    ("g4_ex1", VOICE_FEMALE, "我本來要去太魯閣，可是沒有車票，後來決定去高雄。"),
    ("g4_ex2", VOICE_FEMALE, "昨天本來天氣很好，後來下雨了。"),
    ("g5_ex1", VOICE_FEMALE, "你應該搭高鐵去，這樣比火車更快。"),
    ("g5_ex2", VOICE_FEMALE, "我覺得今天比昨天更冷。"),
    ("g6_ex1", VOICE_FEMALE, "我下了火車就坐捷運去西子灣了。"),
    ("g6_ex2", VOICE_FEMALE, "每天晚上我洗了澡，就睡覺。"),
    # 友美互動提示 yumi_01 ~ yumi_05
    ("yumi_01", VOICE_FEMALE, "友美說：「我這次學校只放三天假，我們應該去幾天？」"),
    ("yumi_02", VOICE_FEMALE, "友美說：「我怕冷，想去沒有合歡山那麼冷、離台北比較近的地方。」"),
    ("yumi_03", VOICE_FEMALE, "友美說：「坐火車要三個半小時，有沒有更快的方法？」"),
    ("yumi_04", VOICE_FEMALE, "糟糕！房間的浴室突然沒有水，你怎麼辦？"),
    ("yumi_05", VOICE_FEMALE, "友美說：「我想吃台灣最有名的食物和飲料！」"),
    # 套圈圈獨立詞 ring_01 ~ ring_10
    ("ring_01", VOICE_FEMALE, "小籠包"),
    ("ring_02", VOICE_FEMALE, "牛肉麵"),
    ("ring_03", VOICE_FEMALE, "珍珠奶茶"),
    ("ring_04", VOICE_FEMALE, "高鐵"),
    ("ring_05", VOICE_FEMALE, "火車"),
    ("ring_06", VOICE_FEMALE, "捷運"),
    ("ring_07", VOICE_FEMALE, "換房間"),
    ("ring_08", VOICE_FEMALE, "照相"),
    ("ring_09", VOICE_FEMALE, "風景"),
    ("ring_10", VOICE_FEMALE, "外國人"),
    # 句子重組 scr_01 ~ scr_15
    ("scr_01", VOICE_FEMALE, "這次學校放假你有什麼計畫？"),
    ("scr_02", VOICE_FEMALE, "這次放假沒有上次放得那麼久。"),
    ("scr_03", VOICE_FEMALE, "我覺得太魯閣不錯，有山又有河。"),
    ("scr_04", VOICE_FEMALE, "花蓮離台北有點兒遠。"),
    ("scr_05", VOICE_FEMALE, "我小學六年級的時候去過那裡。"),
    ("scr_06", VOICE_FEMALE, "報紙上寫這幾天可能會下雪。"),
    ("scr_07", VOICE_FEMALE, "我本來要去那裡，可是沒有車票了。"),
    ("scr_08", VOICE_FEMALE, "下了火車就坐捷運去西子灣了。"),
    ("scr_09", VOICE_FEMALE, "你應該搭高鐵去，這樣更快。"),
    ("scr_10", VOICE_FEMALE, "後來我換了房間，付一半的錢就好。"),
    ("scr_11", VOICE_FEMALE, "你笑得好開心，風景真漂亮！"),
    ("scr_12", VOICE_FEMALE, "我寫書法寫得沒有老師那麼好。"),
    ("scr_13", VOICE_FEMALE, "台灣夏天沒有菲律賓那麼熱。"),
    ("scr_14", VOICE_FEMALE, "我洗了澡就睡覺了。"),
    ("scr_15", VOICE_FEMALE, "搭捷運上班、上學的人很多。"),
]

# 本地拼接配方（直接依序串接，不額外插入自訂靜音毫秒數）
MERGED_AUDIO_RECIPES = [
    ("dialogue1",   [f"d1_{i:02d}" for i in range(1, 15)]),
    ("dialogue2",   [f"d2_{i:02d}" for i in range(1, 13)]),
    ("comic_page1", [f"d1_{i:02d}" for i in range(1, 8)]),
    ("comic_page2", [f"d1_{i:02d}" for i in range(8, 15)]),
    ("comic_page3", [f"d2_{i:02d}" for i in range(1, 7)]),
    ("comic_page4", [f"d2_{i:02d}" for i in range(7, 10)]),
    ("comic_page5", [f"d2_{i:02d}" for i in range(10, 13)]),
    ("reading",     [f"reading_s{i}" for i in range(1, 7)]),
]

# ==============================================================================
# 3. Azure Speech SDK 連線檢查、預設純文字合成與純 Python MP3 無損拼接
# ==============================================================================
def create_speech_config(voice: str) -> "speechsdk.SpeechConfig":
    """建立 Azure SpeechConfig，輸出統一格式為 MPEG-2 Layer III (16kHz, 32kbps, Mono MP3)。"""
    speech_config = speechsdk.SpeechConfig(subscription=API_KEY, endpoint=BASE_ENDPOINT)
    speech_config.speech_synthesis_voice_name = voice
    speech_config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Audio16Khz32KBitRateMonoMp3
    )
    return speech_config


def test_single_voice(label: str, voice: str) -> bool:
    """驗證單一聲線是否可正常呼叫並產生有效音訊。"""
    print(f"🔍 測試聲線 [{label}] ({voice}) ...")
    speech_config = create_speech_config(voice)
    synthesizer = speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=None)
    result = synthesizer.speak_text_async("你好").get()

    if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
        if result.audio_data and len(result.audio_data) > 0:
            print(f"   ✅ 通過（{len(result.audio_data)} bytes）")
            return True
        print("   ❌ 回傳音訊為空，請檢查端點與區域。")
        return False
    elif result.reason == speechsdk.ResultReason.Canceled:
        details = result.cancellation_details
        print(f"   ❌ 失敗：{details.reason}")
        if details.reason == speechsdk.CancellationReason.Error:
            print(f"      詳情：{details.error_details}")
        return False
    return False


def test_connection() -> bool:
    """依序驗證旁白女聲與兩位對話男聲，確保端點與 DragonHD 聲線皆可用。"""
    print(f"🌐 連線目標：{BASE_ENDPOINT}\n")
    ok_f = test_single_voice("旁白/女聲", VOICE_FEMALE)
    ok_m1 = test_single_voice("中明/男聲1", VOICE_ZHONGMING)
    ok_m2 = test_single_voice("國安/男聲2", VOICE_GUOAN)
    print()
    return ok_f and ok_m1 and ok_m2


def synthesize_to_mp3(text: str, voice: str, out_path: str) -> int:
    """
    使用 Azure Speech SDK 預設純文字模式 (speak_text_async) 合成 MP3，
    不額外加入 SSML 語速或標點停頓標籤，保留模型原本最自然的韻律與語氣。
    """
    # 建立模型與 MP3 檔案輸出設定
    speech_config = create_speech_config(voice)
    audio_config = speechsdk.audio.AudioOutputConfig(filename=out_path)
    synthesizer = speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=audio_config)

    # 直接以純文字呼叫預設語音合成
    result = synthesizer.speak_text_async(text).get()

    if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
        size = os.path.getsize(out_path) if os.path.exists(out_path) else 0
        if size == 0:
            if os.path.exists(out_path):
                os.remove(out_path)
            raise RuntimeError("合成完成，但產生的 MP3 檔案大小為 0 bytes")
        return size
    elif result.reason == speechsdk.ResultReason.Canceled:
        details = result.cancellation_details
        err_msg = f"Canceled: {details.reason}"
        if details.reason == speechsdk.CancellationReason.Error:
            err_msg += f" | {details.error_details}"
        if os.path.exists(out_path) and os.path.getsize(out_path) == 0:
            os.remove(out_path)
        raise RuntimeError(err_msg)

    raise RuntimeError(f"未預期的結果：{result.reason}")


def strip_mp3_tags(data: bytes) -> bytes:
    """移除 MP3 開頭 ID3v2 與結尾 ID3v1 標籤（以及少見的 Xing/Info 空影格），讓多段拼接完全無雜訊。"""
    # 1. 移除開頭 ID3v2 標籤
    while len(data) >= 10 and data[:3] == b"ID3":
        flags = data[5]
        size = (
            ((data[6] & 0x7F) << 21)
            | ((data[7] & 0x7F) << 14)
            | ((data[8] & 0x7F) << 7)
            | (data[9] & 0x7F)
        )
        total = 10 + size + (10 if (flags & 0x10) else 0)
        if total >= len(data):
            break
        data = data[total:]

    # 2. 移除結尾 ID3v1 標籤
    if len(data) >= 128 and data[-128:-125] == b"TAG":
        data = data[:-128]

    # 3. 若首個 MPEG-2 Layer III CBR 影格是 Xing/Info 標頭影格則略過
    if len(data) > 144 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
        if (b"Xing" in data[10:42]) or (b"Info" in data[10:42]):
            data = data[144:]

    return data


def make_mp3_silence(duration_ms: int) -> bytes:
    """
    產生指定長度的 MPEG-2 Layer III (16kHz, 32kbps, Mono) 純靜音 MP3 影格。
    此格式每個 CBR 影格固定為 144 bytes，長度為 36 ms（576 samples / 16000 Hz）。
    """
    if duration_ms <= 0:
        return b""
    frame_count = max(1, round(duration_ms / 36))
    # 0xFF 0xF3 0x48 0xC0 = MPEG-2, Layer III, 無 CRC, 32kbps, 16kHz, padding=0, Mono
    silent_frame = b"\xFF\xF3\x48\xC0" + (b"\x00" * 140)
    return silent_frame * frame_count


def assemble_merged_mp3(part_keys: list, out_path: str, pause_ms: int = 0) -> int:
    """將多個同規格 MP3 單句依序無損拼接，並於句與句之間插入指定毫秒數的純靜音。"""
    chunks = []
    for key in part_keys:
        p = os.path.join(OUTPUT_DIR, f"{key}.mp3")
        if not os.path.exists(p) or os.path.getsize(p) == 0:
            raise FileNotFoundError(f"缺少分句檔案：{p}")
        with open(p, "rb") as f:
            cleaned = strip_mp3_tags(f.read())
        if cleaned:
            chunks.append(cleaned)

    if not chunks:
        raise RuntimeError(f"沒有可拼接的有效音訊資料：{out_path}")

    silence = make_mp3_silence(pause_ms)
    merged = silence.join(chunks) if silence else b"".join(chunks)
    with open(out_path, "wb") as f:
        f.write(merged)
    return len(merged)


def run_batch(label: str, items: list, force_overwrite: bool):
    """批次合成指定的清單項目，回傳 (新生成, 跳過, 失敗)。"""
    total = len(items)
    created = skipped = failed = 0
    print(f"🚀 [{label}] 共 {total} 個檔案...")
    for idx, (key, voice, text) in enumerate(items, start=1):
        out_path = os.path.join(OUTPUT_DIR, f"{key}.mp3")
        if not force_overwrite and os.path.exists(out_path) and os.path.getsize(out_path) > 0:
            skipped += 1
            print(f"  [{idx}/{total}] ⏭️  已存在，跳過：{out_path}")
            continue

        try:
            size = synthesize_to_mp3(text, voice, out_path)
            created += 1
            print(f"  [{idx}/{total}] ✅ 完成：{out_path} ({size} bytes | {voice})")
            time.sleep(REQUEST_DELAY_SEC)
        except Exception as e:
            failed += 1
            print(f"  [{idx}/{total}] ❌ 失敗：{out_path} -> {e}")
    print()
    return created, skipped, failed


def main():
    total_created = total_skipped = total_failed = 0

    if MERGE_ONLY:
        print("ℹ️ 目前為 MERGE_ONLY = True 模式：跳過 API 連線與單句重新生成，僅使用現有分句重新拼接並覆蓋。")
        print(f"   對話／漫畫間隔：TURN_PAUSE_MS = {TURN_PAUSE_MS} ms | 閱讀短文間隔：READING_PAUSE_MS = {READING_PAUSE_MS} ms\n")
        if not os.path.isdir(OUTPUT_DIR):
            print(f"❌ 找不到語音資料夾：{os.path.abspath(OUTPUT_DIR)}")
            return
    else:
        if API_KEY == "YOUR-TEMP-API-KEY" or not API_KEY.strip():
            print("⚠️ 請先打開 generate_audio.py，填入正確的 API_KEY！")
            return
        if speechsdk is None:
            print("❌ 找不到 azure-cognitiveservices-speech 套件！")
            print("請先在終端機執行安裝指令：pip install azure-cognitiveservices-speech")
            return

        # 步驟 1：測試三組聲線是否皆可正常使用
        if not test_connection():
            print("⛔ 聲線連線檢查未全部通過，已取消批次生成。請確認該區域是否支援兩組 DragonHD 男聲。")
            return

        os.makedirs(OUTPUT_DIR, exist_ok=True)

        # 步驟 2：逐句生成對話一、對話二（雙男聲輪流，無發言人名稱）
        c, s, f = run_batch("雙男聲對話單句 (d1_01~d1_14, d2_01~d2_12)", DIALOGUE_LINES, OVERWRITE_DIALOGUE_LINES)
        total_created += c; total_skipped += s; total_failed += f

        # 步驟 3：生成聽力測驗、49 個生詞
        c, s, f = run_batch("聽力選擇題與選項", LISTENING_ITEMS, OVERWRITE_EXISTING)
        total_created += c; total_skipped += s; total_failed += f

        c, s, f = run_batch("49 個核心生詞", VOCAB_ITEMS, OVERWRITE_EXISTING)
        total_created += c; total_skipped += s; total_failed += f

        # 步驟 4：生成閱讀分句（供單句點擊朗讀，並用於拼接完整 reading.mp3）
        c, s, f = run_batch("閱讀短文分句", READING_SENTENCES, OVERWRITE_EXISTING)
        total_created += c; total_skipped += s; total_failed += f

        # 步驟 5：生成其餘網頁例句與互動語音
        if GENERATE_EXTRA_SENTENCES:
            c, s, f = run_batch("生詞例句／語法例句／友美／套圈圈／句子重組", EXTRA_ITEMS, OVERWRITE_EXISTING)
            total_created += c; total_skipped += s; total_failed += f

    # 步驟 6：本地無損拼接完整會話、漫畫頁與閱讀短文（依設定插入純靜音間隔，不消耗 API 額度）
    print("🎧 開始本地拼接多角色會話與短文 MP3 ...")
    merged_ok = merged_fail = 0
    for target_key, part_keys in MERGED_AUDIO_RECIPES:
        out_path = os.path.join(OUTPUT_DIR, f"{target_key}.mp3")
        if not (MERGE_ONLY or ALWAYS_REBUILD_MERGED) and os.path.exists(out_path) and os.path.getsize(out_path) > 0:
            print(f"  ⏭️  已存在，跳過拼接：{out_path}")
            continue
        pause_ms = READING_PAUSE_MS if target_key == "reading" else TURN_PAUSE_MS
        actual_pause_ms = (max(1, round(pause_ms / 36)) * 36) if pause_ms > 0 else 0
        try:
            size = assemble_merged_mp3(part_keys, out_path, pause_ms=pause_ms)
            merged_ok += 1
            print(f"  ✅ 覆蓋完成：{out_path} ({size} bytes | {len(part_keys)} 句 | 間隔約 {actual_pause_ms} ms)")
        except Exception as e:
            merged_fail += 1
            print(f"  ❌ 拼接失敗：{out_path} -> {e}")

    print("\n================ 執行結果 ================")
    if not MERGE_ONLY:
        print(f"單句／詞彙新生成：{total_created} 個 | 已跳過：{total_skipped} 個 | 失敗：{total_failed} 個")
    print(f"本地拼接覆蓋：{merged_ok} 個 | 失敗：{merged_fail} 個")
    print(f"所有 MP3 檔案皆已儲存在：{os.path.abspath(OUTPUT_DIR)}")


if __name__ == "__main__":
    main()