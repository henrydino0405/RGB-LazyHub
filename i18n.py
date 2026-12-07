"""Interface text in Traditional Chinese and English.

Every entry is key -> (zh, en). Use t("key", name=value) to look one up.
"""
import ctypes

LANGUAGES = {"zh": "繁體中文", "en": "English"}
FONTS = {"zh": "Microsoft JhengHei UI", "en": "Segoe UI"}

STRINGS = {
    # Header
    "subtitle": ("全機燈效控制 · v{version}", "Whole-PC lighting · v{version}"),
    "rescan": ("⟳  重新掃描", "⟳  Rescan"),
    "scanning": ("掃描中…", "Scanning…"),
    "power_on": ("💡  燈光：開", "💡  Lights: On"),
    "power_off": ("💡  燈光：關", "💡  Lights: Off"),

    # Status
    "st.starting": ("啟動中…", "Starting…"),
    "st.launching": ("啟動 OpenRGB 伺服器…", "Starting the OpenRGB server…"),
    "st.connecting": ("連線到 OpenRGB…", "Connecting to OpenRGB…"),
    "st.detecting": ("偵測裝置中…", "Detecting devices…"),
    "st.rescanning": ("重新掃描裝置中…", "Rescanning devices…"),
    "st.connected": ("已連線 · {count} 個裝置", "Connected · {count} devices"),
    "st.connected_no_admin": ("已連線 · {count} 個裝置（無管理員權限，記憶體可能無法控制）",
                              "Connected · {count} devices (no admin rights, RAM may be missing)"),
    "st.connect_failed": ("連線失敗：{error}（5 秒後重試）", "Connection failed: {error} (retrying in 5 s)"),
    "st.lost": ("連線中斷，重新連線中…", "Connection lost, reconnecting…"),
    "st.scan_failed": ("掃描失敗：{error}", "Scan failed: {error}"),
    "st.save_failed": ("無法儲存設定：{error}", "Could not save settings: {error}"),
    "st.scene": ("已套用情境：{name}", "Scene applied: {name}"),
    "st.random": ("隨機：{name}", "Random: {name}"),
    "st.shuffled": ("隨機輪播：{name}", "Shuffle: {name}"),
    "st.profile_saved": ("已儲存設定檔：{name}", "Profile saved: {name}"),
    "st.profile_loaded": ("已載入設定檔：{name}", "Profile loaded: {name}"),
    "st.autostart_busy": ("正在更新開機啟動設定…", "Updating the startup setting…"),
    "st.autostart_on": ("已設定開機自動啟動", "RGB Hub will start with Windows"),
    "st.autostart_off": ("已取消開機自動啟動", "RGB Hub will not start with Windows"),
    "st.nzxt": ("已更新 NZXT 設定，重新掃描中…", "NZXT setting updated, rescanning…"),
    "err.no_openrgb": ("找不到 OpenRGB.exe", "OpenRGB.exe was not found"),
    "err.no_reply": ("OpenRGB 伺服器沒有回應", "The OpenRGB server did not respond"),
    "err.not_connected": ("尚未連線到 OpenRGB", "Not connected to OpenRGB yet"),

    # Scenes and shuffle
    "scenes": ("快速情境", "Quick scenes"),
    "scene.game": ("遊戲", "Gaming"),
    "scene.work": ("工作", "Work"),
    "scene.relax": ("放鬆", "Relax"),
    "scene.night": ("夜間", "Night"),
    "scene.party": ("派對", "Party"),
    "shuffle": ("🎲  自動隨機輪播", "🎲  Auto shuffle"),
    "shuffle.off": ("關閉", "Off"),
    "shuffle.paused": ("燈光關閉中，已暫停", "Paused, lights are off"),
    "shuffle.next": ("{time} 後換下一個", "Next in {time}"),
    "interval.30": ("30 秒", "30 sec"),
    "interval.60": ("1 分鐘", "1 min"),
    "interval.300": ("5 分鐘", "5 min"),
    "interval.600": ("10 分鐘", "10 min"),

    # Devices
    "devices": ("裝置", "Devices"),
    "devices.hint": ("點一下裝置可以單獨設定它的燈效", "Click a device to give it its own effect"),
    "devices.waiting": ("等待 OpenRGB…", "Waiting for OpenRGB…"),
    "devices.count": ("{count} 個裝置 · {leds} 顆 LED", "{count} devices · {leds} LEDs"),
    "devices.all": ("全部裝置", "All devices"),
    "devices.all_badge": ("全部", "All"),
    "device.leds": ("{leds} 顆 LED · {mode}", "{leds} LEDs · {mode}"),
    "device.own": ("專屬：{name}", "Own: {name}"),
    "device.follow": ("跟隨全部", "Follows all"),
    "device.ignored": ("不控制", "Not controlled"),
    "device.led_button": ("燈數", "LEDs"),
    "type.GPU": ("顯示卡", "GPU"),
    "type.MOTHERBOARD": ("主機板", "Board"),
    "type.DRAM": ("記憶體", "RAM"),
    "type.LEDSTRIP": ("控制器", "Strip"),
    "type.COOLER": ("散熱", "Cooler"),
    "type.KEYBOARD": ("鍵盤", "Keys"),
    "type.MOUSE": ("滑鼠", "Mouse"),
    "type.MOUSEMAT": ("滑鼠墊", "Mat"),
    "type.HEADSET": ("耳機", "Headset"),
    "type.LIGHT": ("燈光", "Light"),
    "type.other": ("裝置", "Device"),
    "zones.title": ("燈數設定", "LED counts"),
    "zones.hint": ("填入每個接頭上實際的燈珠數量", "Enter how many LEDs are connected to each header"),
    "zones.max": ("上限 {max}", "max {max}"),

    # Effects card
    "fx.title": ("燈效 · {target}", "Effect · {target}"),
    "fx.hint_all": ("套用到所有「跟隨全部」的裝置", "Applies to every device that follows all"),
    "fx.hint_own": ("這個裝置使用專屬燈效，不受「全部裝置」影響", "This device has its own effect and ignores “All devices”"),
    "fx.hint_follow": ("目前跟隨全部裝置；在這裡調整後會變成這個裝置的專屬燈效",
                       "Follows all devices. Any change here gives it its own effect"),
    "fx.random_once": ("🎲  隨機一次", "🎲  Randomize"),
    "fx.follow_all": ("改回跟隨全部", "Follow all again"),
    "fx.desc": ("{name}：{desc}", "{name}: {desc}"),
    "cat.basic": ("基本", "Basic"),
    "cat.color": ("色彩", "Color"),
    "cat.motion": ("動態", "Motion"),
    "cat.special": ("特效", "Special"),
    "color1": ("主色", "Main"),
    "color2": ("副色", "Second"),
    "mode.fixed": ("固定", "Fixed"),
    "mode.cycle": ("輪替", "Cycle"),
    "mode.random": ("隨機", "Random"),
    "color.cycling": ("輪替中", "Cycling"),
    "color.random": ("隨機中", "Random"),
    "color.unused": ("不使用", "Not used"),
    "color.pick": ("選擇顏色", "Choose a color"),
    "brightness": ("亮度", "Brightness"),
    "speed": ("速度", "Speed"),
    "color_speed": ("換色速度", "Color speed"),
    "reverse": ("反向流動", "Reverse direction"),
    "preview": ("即時預覽", "Live preview"),

    # Profiles
    "profiles": ("設定檔", "Profiles"),
    "profiles.none": ("（尚無設定檔）", "(no profiles yet)"),
    "profiles.load": ("載入", "Load"),
    "profiles.save": ("另存", "Save as"),
    "profiles.delete": ("刪除", "Delete"),
    "profiles.name": ("設定檔名稱：", "Profile name:"),
    "profiles.save_title": ("另存設定檔", "Save profile"),
    "profiles.delete_title": ("刪除設定檔", "Delete profile"),
    "profiles.delete_ask": ("確定刪除「{name}」？", "Delete “{name}”?"),
    "autostart": ("開機時自動啟動並套用目前燈效", "Start with Windows and apply the current effect"),
    "autostart.stale": ("⚠ 開機啟動指向另一個版本，請把開關關掉再打開一次來更新",
                        "⚠ Startup points to another copy. Turn this off and on again to update it"),
    "autostart.need_admin": ("需要管理員權限才能設定開機啟動。", "Administrator approval is needed to change this setting."),

    # Settings window
    "settings": ("設定", "Settings"),
    "settings.language": ("語言", "Language"),
    "settings.theme": ("外觀", "Appearance"),
    "theme.system": ("跟隨系統", "System"),
    "theme.light": ("明亮", "Light"),
    "theme.dark": ("暗色", "Dark"),
    "settings.tray": ("關閉視窗後繼續在系統匣執行", "Keep running in the tray when the window is closed"),
    "settings.tray_hint": ("關掉這個選項後，按 ✕ 會直接結束 RGB Hub", "When this is off, ✕ quits RGB Hub"),
    "settings.nzxt": ("NZXT 裝置交給 NZXT CAM 控制", "Leave NZXT devices to NZXT CAM"),
    "settings.nzxt_hint": ("如果 NZXT 風扇不亮，請保持開啟。更改後請重新開機", "Keep this on if your NZXT fans go dark. Restart Windows after a change"),
    "settings.about": ("RGB Hub v{version} · 使用 OpenRGB 控制硬體", "RGB Hub v{version} · Hardware control by OpenRGB"),

    # Buttons and tray menu
    "apply": ("套用", "Apply"),
    "cancel": ("取消", "Cancel"),
    "close": ("關閉", "Close"),
    "tray.show": ("開啟 RGB Hub", "Open RGB Hub"),
    "tray.power": ("開燈／關燈", "Lights on/off"),
    "tray.random": ("隨機燈效", "Random effect"),
    "tray.quit": ("結束", "Quit"),
}

# Effect key -> ((zh name, zh description), (en name, en description))
EFFECT_TEXT = {
    "static": (("靜態單色", "所有燈維持同一個顏色"), ("Static", "every LED keeps the same color")),
    "gradient": (("雙色漸層", "主色平順漸變到副色"), ("Gradient", "blends from the main to the second color")),
    "breathing": (("呼吸", "主色緩慢亮起、再慢慢暗下"), ("Breathing", "the main color slowly fades in and out")),
    "breathing2": (("雙色呼吸", "主色與副色輪流呼吸"), ("Dual Breath", "both colors take turns breathing")),
    "heartbeat": (("心跳", "像心跳一樣，連續兩下脈動"), ("Heartbeat", "a double pulse, like a heartbeat")),
    "strobe": (("閃爍", "主色快速閃動"), ("Strobe", "the main color flashes quickly")),
    "cycle": (("色彩循環", "所有燈一起依序變換顏色"), ("Color Cycle", "all LEDs move through the colors together")),
    "rainbow": (("彩虹波浪", "彩虹沿著燈條流動"), ("Rainbow", "a rainbow flows along the strip")),
    "wave": (("雙色波浪", "主色與副色交替流動"), ("Dual Wave", "waves of both colors flow along the strip")),
    "comet": (("流星", "一道主色光拖著尾巴劃過副色底"), ("Comet", "a light with a tail crosses the second color")),
    "chase": (("跑馬燈", "主色光點在副色底上移動"), ("Chase", "dots of the main color run over the second color")),
    "sparkle": (("星光", "主色星點在副色底上隨機閃爍"), ("Sparkle", "random sparks over the second color")),
    "fire": (("火焰", "紅橙色火焰不規則跳動"), ("Fire", "flickering red and orange flames")),
    "aurora": (("極光", "綠、青、紫色像極光般緩慢飄動"), ("Aurora", "green, cyan and purple drift like northern lights")),
    "police": (("警示燈", "左紅右藍交替閃爍"), ("Police", "red on the left and blue on the right, alternating")),
    "off": (("關燈", "關掉這個目標的燈"), ("Off", "turns off the LEDs of this target")),
    "candle": (("燭光", "主色像燭火一樣微微搖曳"), ("Candle", "the main color flickers gently like a candle")),
    "rainbow_breath": (("彩虹呼吸", "每呼吸一次就換一個顏色"), ("Hue Breath", "a new color with every breath")),
    "color_steps": (("色塊跳變", "整排燈在六種顏色之間跳換"), ("Color Steps", "all LEDs jump between six colors")),
    "gradient_flow": (("漸層流動", "主色到副色的漸層持續流動"), ("Flow", "a two-color gradient that keeps moving")),
    "sunset": (("夕陽", "橘、粉、紫的晚霞色緩慢流動"), ("Sunset", "slow orange, pink and purple evening colors")),
    "scanner": (("來回掃描", "一道主色光在燈條上來回移動"), ("Scanner", "one light sweeps back and forth")),
    "fill": (("填滿", "主色從一端填滿燈條再退回"), ("Fill", "the main color fills the strip, then retreats")),
    "pulse_wave": (("脈衝擴散", "主色光圈從中間往兩端擴散"), ("Pulse", "rings spread from the middle to both ends")),
    "collide": (("雙色對撞", "主色與副色從兩端衝向中間"), ("Collide", "both colors rush from the ends and meet")),
    "meteor_shower": (("流星雨", "好幾道主色流星接連劃過"), ("Meteors", "several comets cross one after another")),
    "rain": (("雨滴", "短短的主色雨滴不斷落下"), ("Rain", "short drops of the main color keep falling")),
    "twinkle_rainbow": (("彩色星光", "隨機閃爍各種顏色的星點"), ("Twinkle", "random sparks in many colors")),
    "lava": (("熔岩", "暗紅與橘色的熔岩緩慢翻湧"), ("Lava", "slowly churning dark red and orange")),
    "ocean": (("海洋", "藍綠色的海浪起伏流動"), ("Ocean", "rolling blue and teal waves")),
    "forest": (("森林", "深淺綠色像樹葉光影般飄動"), ("Forest", "shades of green, like light through leaves")),
    "lightning": (("閃電", "暗夜中不時劈下白色閃電"), ("Lightning", "white strikes in a dark night sky")),
}

_index = 1


def system_language():
    """zh when Windows itself is shown in Chinese, otherwise en."""
    try:
        return "zh" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x04 else "en"
    except (AttributeError, OSError):
        return "en"


def set_language(lang):
    global _index
    _index = 0 if lang == "zh" else 1


def ui_font():
    return FONTS["zh" if _index == 0 else "en"]


def t(key, **values):
    text = STRINGS[key][_index]
    return text.format(**values) if values else text


def effect_name(key):
    return EFFECT_TEXT[key][_index][0]


def effect_desc(key):
    return EFFECT_TEXT[key][_index][1]
