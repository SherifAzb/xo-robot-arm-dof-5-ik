# =====================================================================
# ملف: xo_gui.py  (الواجهة الرسومية للعبة XO مع الذراع)
# ده الملف اللي بيفتح "نافذة" فيها صورة الكاميرا + لوحة XO + أزرار (ابدأ، إيقاف، إعادة...) بدل ما نلعب من الـ terminal.
# الفكرة الكبيرة: الملف ده ما بيعيدش كتابة اللعبة. هو بيستورد xo_vision.py (اللي فيه العقل: الكاميرا + الذراع + الذكاء الاصطناعي)
# وبيشغّل اللعبة في thread (خيط تنفيذ) لوحده، وبيعدّل (patch) شوية دوال في xo_vision عشان
# تعرض الصورة والرسائل في النافذة بدل نافذة OpenCV.
#
# التشغيل:
#    python xo_gui.py          ← التسميات بالعربي
#    python xo_gui.py en       ← التسميات بالإنجليزي
# لازم يكون في نفس فولدر: xo_vision.py و arm_ik.py و ik_config.json
# وكل خيارات xo_vision.py لسه شغالة هنا (noik, noverify, grip=415...).
# =====================================================================
"""XO with the arm, in a window.

    python xo_gui.py          Arabic labels
    python xo_gui.py en       English labels

Keep this file in the same folder as xo_vision.py, arm_ik.py and ik_config.json.
The options of xo_vision.py still work here (noik, noverify, grip=415, ...).
"""
# المكتبات:
# sys = arguments الـ terminal | re = التعبيرات النمطية (regex) للبحث في النصوص | time = الوقت والانتظار
# queue = طوابير آمنة للتواصل بين الـ threads | base64 = ترميز الصورة عشان tkinter يعرضها
# random = عشوائي (مين يبدأ) | threading = تشغيل أكتر من خيط في نفس الوقت
import sys, re, time, queue, base64, random, threading

# اللغة: لو كلمة en موجودة في الأوامر تبقى إنجليزي ('en')، وإلا عربي ('ar')
LANG = "en" if "en" in sys.argv[1:] else "ar"
# نشيل كلمة en من ليستة الأوامر، لأن xo_vision.py بيقرا sys.argv برضه وبيدوّر على خيارات
# (level=, grip=, noik...) وكلمة غريبة زي en مش عايزينها تلخبطه
sys.argv = [a for a in sys.argv if a != "en"]       # xo_vision reads sys.argv too

# tkinter = مكتبة النوافذ الجاهزة في بايثون (الأزرار والـ labels والـ canvas)
import tkinter as tk
# ttk = نسخة بشكل أحدث للعناصر، messagebox = نوافذ التنبيه الصغيرة (تحذير، سؤال، خطأ)
from tkinter import ttk, messagebox
# OpenCV: هنستخدمه هنا لرسم المربعات على الصورة وتحويلها لـ PNG
import cv2
# بنستورد xo_vision.py باسم مختصر xo. مهم: بمجرد الاستيراد الكود اللي في أول xo_vision بيتنفذ:
# بيفتح الكاميرا، بيقرا xo_points.json، بيحمّل ik_config.json... (مش بس تعريف دوال)
import xo_vision as xo

# TEXT = قاموس كبير فيه كل النصوص اللي بتظهر في النافذة، بلغتين (ar و en) بنفس المفاتيح.
# الفكرة: الكود يطلب النص بالمفتاح tr("start") والنص بيطلع بحسب اللغة، فمش محتاجين نغيّر الكود لو غيرنا اللغة
TEXT = {
    # النصوص العربية (بالمصري)
    "ar": {
        # عنوان النافذة: لعبة XO مع الذراع
        "title": "لعبة XO مع الذراع",
        # حالات الاتصال: مش متوصل / متوصل (والبورت بيتحط مكان %s) / بوصّل...
        "conn_no": "الذراع مش متوصل", "conn_ok": "الذراع متوصل (%s)", "conn_wait": "بوصّل...",
        # زرار 'وصّل' وكلمة 'البورت:'
        "connect": "وصّل", "port": "البورت:",
        # سؤال 'مين يبدأ؟' وخياراته: أنا / الذراع / عشوائي
        "who": "مين يبدأ؟", "me": "أنا", "arm": "الذراع", "rnd": "عشوائي",
        # الصعوبة: سهل / متوسط / صعب
        "level": "الصعوبة", "easy": "سهل", "medium": "متوسط", "hard": "صعب",
        # أزرار: ابدأ لعبة / إيقاف / الذراع يعيد آخر حركة
        "start": "ابدأ لعبة", "stop": "إيقاف", "redo": "الذراع يعيد آخر حركة",
        # زرار 'تمام، كمّل' وزرار 'إلغاء الإعادة'
        "fine": "تمام، كمّل", "cancel": "إلغاء الإعادة",
        # نص النتيجة: أنت %d | الذراع %d | تعادل %d (الـ %d بتتبدل بالأرقام)
        "score": "أنت %d   |   الذراع %d   |   تعادل %d",
        # تنبيه السلامة: ابعد إيدك عن الذراع قبل ما نبدأ
        "hands_title": "تنبيه", "hands": "ابعد إيدك عن الذراع قبل ما نبدأ. جاهز؟",
        # رسالة: وصّل الذراع الأول
        "need_conn": "وصّل الذراع الأول.",
        # رسالة الانتظار قبل ما نبدأ
        "idle": "اختار مين يبدأ والصعوبة، وبعدين دوس «ابدأ لعبة».",
        # رسالة دورك: حط مكعب أحمر في أي خانة
        "s_your": "دورك: حط مكعب أحمر في أي خانة",
        # رسالة: بقرا حركتك... (بيستنى 5 ثواني عشان يتأكد إنك ثبّتّ المكعب)
        "s_wait": "بقرا حركتك...",
        # رسالة: حط المكعب الأخضر على الخانة 10 (مكان الـ pick عشان الذراع يمسكه)
        "s_put10": "حط المكعب الأخضر على الخانة 10",
        # رسالة وضع الإعادة
        "s_redo": "إعادة: حط المكعب الأخضر على الخانة 10 (أو دوس إلغاء الإعادة)",
        # رسالة: المسك فشل، رجّع المكعب على 10
        "s_gripfail": "المسك فشل: رجّع المكعب على الخانة 10",
        # رسالة: المكعب مش في الخانة المطلوبة، حطه على 10 وهحاول تاني
        "s_nocube": "المكعب مش في الخانة %s. حطه على الخانة 10 وهحاول تاني (أو دوس تمام)",
        # نتايج اللعبة: كسبت / الذراع كسب / تعادل
        "r_you": "كسبت!", "r_arm": "الذراع كسب", "r_draw": "تعادل",
        # رسالة: شيل كل المكعبات من اللوحة وابدأ جديدة
        "clear": "شيل كل المكعبات من اللوحة وابدأ لعبة جديدة.",
        # رسالة: اللعبة وقفت، لو الذراع واقف في الهوا اقطع الكهربا
        "stopped": "اللعبة وقفت. لو الذراع واقف في الهوا اقطع الكهربا أو ابدأ لعبة جديدة.",
        # رسايل السجل (log): إنت لعبت في الخانة كذا / الذراع بيلعب في الخانة كذا
        "l_you": "انت لعبت في الخانة %s", "l_arm": "الذراع بيلعب في الخانة %s",
        # الذراع بيبدأ / الذراع بيعيد حركته
        "l_armstart": "الذراع بيبدأ في الخانة %s", "l_redo": "الذراع بيعيد حركته في الخانة %s",
        # مش شايف المكعب / محاولة المسك رقم كذا فشلت
        "l_nocube": "مش شايف المكعب في الخانة %s", "l_tryfail": "محاولة المسك رقم %s فشلت",
    },
    # نفس المفاتيح بالضبط بس بالإنجليزي (عشان أي مفتاح في العربي يكون له مقابل هنا)
    "en": {
        "title": "XO with the arm",
        "conn_no": "Arm not connected", "conn_ok": "Arm connected (%s)", "conn_wait": "Connecting...",
        "connect": "Connect", "port": "Port:",
        "who": "Who starts?", "me": "Me", "arm": "The arm", "rnd": "Random",
        "level": "Difficulty", "easy": "Easy", "medium": "Medium", "hard": "Hard",
        "start": "Start a game", "stop": "Stop", "redo": "Arm repeats its last move",
        "fine": "It is fine, continue", "cancel": "Cancel the redo",
        "score": "You %d   |   Arm %d   |   Draws %d",
        "hands_title": "Careful", "hands": "Keep your hands away from the arm. Ready?",
        "need_conn": "Connect the arm first.",
        "idle": "Choose who starts and the difficulty, then press Start.",
        "s_your": "Your move: put a red cube on any square",
        "s_wait": "Reading your move...",
        "s_put10": "Put the green cube on square 10",
        "s_redo": "Redo: put the green cube on square 10 (or press Cancel the redo)",
        "s_gripfail": "Grip failed: put the cube back on square 10",
        "s_nocube": "The cube is not in square %s. Put it on square 10 and I will retry (or press It is fine)",
        "r_you": "You win!", "r_arm": "The arm wins", "r_draw": "Draw",
        "clear": "Take all the cubes off the board and start a new game.",
        "stopped": "The game stopped. If the arm is stuck in the air, cut the power or start a new game.",
        "l_you": "You played square %s", "l_arm": "The arm plays square %s",
        "l_armstart": "The arm starts in square %s", "l_redo": "The arm repeats its move in square %s",
        "l_nocube": "I do not see the cube in square %s", "l_tryfail": "Grip attempt %s failed",
    },
# ونختار بس قاموس اللغة المطلوبة ([LANG] = 'ar' أو 'en') ونسميه TEXT
}[LANG]


# tr = اختصار لكلمة translate: بتجيب النص بالمفتاح بتاعه من TEXT
def tr(key):
    # ترجّع النص المناسب
    return TEXT[key]


# LOGMAP = ليستة أنماط (regex) عشان نترجم رسايل اللوج اللي xo_vision بتطبعها بالإنجليزي،
# لرسايل عربي بتظهر في صندوق السجل. كل عنصر = (النمط بالإنجليزي، مفتاح الترجمة في TEXT)
LOGMAP = [
    # نمط: رسالة تبدأ بـ "You played" وبعدها رقم الخانة (\d+ = رقم) → l_you.  وعلى نفس المنوال Arm plays → l_arm.
    # علامة ^ = بداية السطر، والأقواس () بتلقط الرقم عشان نحطه في الترجمة
    (r"^You played (\d+)", "l_you"), (r"^Arm plays (\d+)", "l_arm"),
    # الذراع بيبدأ → l_armstart، و Redo → l_redo (.* معناها أي كلام في النص)
    (r"^The arm starts, in cell (\d+)", "l_armstart"), (r"^Redo: .* cell (\d+)", "l_redo"),
    # مش شايف المكعب → l_nocube، ومحاولة المسك فشلت (Try N failed) → l_tryfail
    (r"^I do not see the green cube in cell (\d+)", "l_nocube"), (r"^Try (\d+) failed", "l_tryfail"),
]


# translate_log: بتاخد سطر لوج بالإنجليزي وترجعه بالعربي لو لقت نمط مطابق
def translate_log(line):
    # نلف على كل الأنماط
    for pat, key in LOGMAP:
        # نجرب نطابق النمط على بداية السطر
        m = re.match(pat, line)
        # لو مطابق...
        if m:
            # ...نجيب النص المترجم ونحط مكان %s الرقم اللي اتلقط (group(1))
            return tr(key) % m.group(1)
    # لو ولا نمط اتطابق نرجّع السطر زي ما هو
    return line


# status_text: بتترجم رسالة الحالة اللي xo_vision بتبعتها (الإنجليزي) لنص الواجهة
def status_text(msg):
    # لو الرسالة بتبدأ بـ your move → دورك
    if msg.startswith("your move"):
        # نرجّع نص دورك
        return tr("s_your")
    # لو بتبدأ بـ waiting → بقرا حركتك
    if msg.startswith("waiting"):
        # نص الانتظار
        return tr("s_wait")
    # لو بتبدأ بـ put the green cube → حط المكعب الأخضر
    if msg.startswith("put the green cube"):
        # نص حط المكعب
        return tr("s_put10")
    # لو REDO → وضع الإعادة
    if msg.startswith("REDO"):
        # نص الإعادة
        return tr("s_redo")
    # لو grip failed → المسك فشل
    if msg.startswith("grip failed"):
        # نص فشل المسك
        return tr("s_gripfail")
    # رسالة 'no cube in cell N' بتحتاج نلقط الرقم N
    m = re.match(r"no cube in cell (\d+)", msg)
    # لو لقينا الرقم...
    if m:
        # ...نرجّع النص ونحط الرقم مكان %s
        return tr("s_nocube") % m.group(1)
    # لو مفيش تطابق نرجّع الرسالة زي ما هي
    return msg


# Aborted: خطأ بنرميه بإيدينا لما المستخدم يدوس إيقاف عشان نقطع اللعبة في وسط حركة الذراع
class Aborted(Exception):
    # مفيش جسم
    pass


# LogWriter: كلاس بيستبدل sys.stdout (المكان اللي print بتكتب فيه). كل ما xo_vision تعمل print
# الكلام بيمر هنا، فنرسله لنافذة السجل ونطبعه كمان على الـ console عادي
class LogWriter:
    """Sends everything the game prints to the window (and still to the console)."""
    # q = الطابور اللي نبعت عليه الرسايل للنافذة، orig = الـ stdout الأصلي
    def __init__(self, q, orig):
        # نخزّن الاتنين، وbuf = مخزن مؤقت للنص لحد ما ييجي سطر كامل
        self.q, self.orig, self.buf = q, orig, ""

    # print بتنادي على write لما تكتب نص. s = النص
    def write(self, s):
        # نحاول نكتبه في الـ console الأصلي كمان...
        try:
            # ...(كتابة عادية)
            self.orig.write(s)
        # لو فشلت (مثلاً مفيش console)...
        except Exception:
            # ...نتجاهل الخطأ
            pass
        # نضيف النص للمخزن
        self.buf += s
        # طول ما في المخزن سطر كامل (فيه \n)...
        while "\n" in self.buf:
            # ...نقطع أول سطر (line) والباقي يفضل في المخزن
            line, self.buf = self.buf.split("\n", 1)
            # لو السطر مش فاضي...
            if line.strip():
                # ...نحطه في الطابور بعلامة 'log' والنافذة هتقراه وتعرضه
                self.q.put(("log", line.strip()))

    # flush: بايثون بتناديها أحياناً عشان تفرّغ المخزن. بنمررها للـ stdout الأصلي
    def flush(self):
        # نجرب...
        try:
            # ...نفرّغ الأصلي
            self.orig.flush()
        # لو فشل...
        except Exception:
            # ...نتجاهل
            pass


# Game: الكلاس اللي بيدير اللعبة في خلفية البرنامج (thread منفصل)،
# عشان النافذة ما تتجمدش وإنت الذراع بيتحرك (حركات الذراع بتاخد وقت وفيها انتظار)
class Game:
    """Runs the game (xo_vision.play_game) in a background thread."""

    # الدالة دي بتتنفذ أول ما نعمل Game() ونجهز كل المتغيرات
    def __init__(self):
        # board = لوحة اللعب: 9 خانات كلها مسافة (فاضية). X = مكعبك الأحمر، O = مكعب الذراع الأخضر
        self.board = [" "] * 9
        # آخر رسالة حالة جاية من xo_vision
        self.msg = ""
        # طابور الأزرار: النافذة بتحط فيه (r, s, c) واللعبة بتقراه
        self.keys = queue.Queue()
        # Event = علم (flag) يتشال ويتحط: لو اتحط معناه 'وقّف اللعبة'، وكل الـ threads بتشوفه
        self.stop = threading.Event()
        # طابور الأحداث: اللعبة بتبعت فيه (log, connected, error, done) والنافذة بتقراه كل 70 مللي ثانية
        self.events = queue.Queue()
        # هل اللعبة شغالة دلوقتي؟
        self.running = False
        # هل الذراع متوصل؟
        self.connected = False
        # هل الذراع راح لوضع البيت قبل اللعبة؟ (عشان يبدأ من وضع معروف)
        self.homed = False
        # هل النافذة بتتقفل؟ (عشان نوقف thread الكاميرا)
        self.closing = False
        # آخر صورة من الكاميرا
        self.frame = None
        # Lock = قفل: عشان thread الكاميرا والنافذة ما يلمسوش الصورة في نفس اللحظة
        self.lock = threading.Lock()

    # ----- camera: one thread keeps the newest picture ready -----
    # بيشغّل thread الكاميرا
    def start_camera(self):
        # daemon=True معناها لو البرنامج اتقفل الخيط ده يتقفل معاه تلقائي
        threading.Thread(target=self._cam_loop, daemon=True).start()

    # الخيط ده شغله الوحيد: يقرا صور من الكاميرا باستمرار ويحتفظ بآخر واحدة جاهزة
    def _cam_loop(self):
        # طول ما النافذة مش بتتقفل...
        while not self.closing:
            # نقرا صورة من الكاميرا اللي فتحتها xo_vision (xo.cap)
            ok, f = xo.cap.read()
            # لو القراءة نجحت...
            if ok:
                # ...نقفل القفل (with بتفتحه وتقفله لوحدها)...
                with self.lock:
                    # ...ونخزّن الصورة الجديدة
                    self.frame = f
            # استنى 5 مللي ثانية عشان ما ناكلش المعالج
            time.sleep(0.005)

    # peek: بترجّع نسخة من آخر صورة من غير ما نعطّل الكاميرا
    def peek(self):
        # نقفل القفل أثناء القراءة
        with self.lock:
            # لو مفيش صورة لسه نرجّع None، وإلا نرجّع نسخة (copy) عشان اللي بيستخدمها ما يعدّلش الأصل
            return None if self.frame is None else self.frame.copy()

    # latest: بتستنى لحد ما تلاقي صورة وترجّعها. دي اللي بتحل محل xo.grab الأصلية
    def latest(self):                               # used by the game instead of xo.grab()
        # نكرر لحد ما نلاقي
        while True:
            # نجيب آخر صورة
            f = self.peek()
            # لو فيه صورة...
            if f is not None:
                # ...نرجّعها
                return f
            # غير كده نستنى 20 مللي ثانية ونجرب تاني
            time.sleep(0.02)

    # ----- plug this window into the game code -----
    # install: أهم دالة في الملف. بتعمل "monkey patching": بتبدّل دوال جوه xo_vision بدوالنا،
    # فلما xo_vision تنادي على go أو grab أو draw تنفذ نسختنا اللي بتشتغل مع النافذة
    def install(self):
        # بنحتفظ بالدالة الأصلية go (تحريك الذراع)
        real_go = xo.go

        # safe_go = go بس بتتشيّك الأول على علم الإيقاف
        def safe_go(s, p):
            # لو المستخدم داس إيقاف...
            if self.stop.is_set():
                # ...نقطع كل حاجة بخطأ Aborted
                raise Aborted()
            # غير كده نحرك الذراع عادي بالدالة الأصلية
            real_go(s, p)

        # نبدّل go بنسختنا الآمنة (كده الإيقاف بيشتغل فوراً قبل أي حركة)
        xo.go = safe_go
        # نبدّل grab (التقاط صورة) بـ latest، فاللعبة تاخد الصور من thread الكاميرا بدل ما تقراها بنفسها
        xo.grab = self.latest
        # نبدّل draw (رسم النافذة) بـ _draw بتاعتنا
        xo.draw = self._draw
        # show_message (رسالة النتيجة على الصورة) نخليها دالة فاضية لأن النافذة بتعرض النتيجة
        xo.show_message = lambda *a, **k: None
        # نبدّل stdout بـ LogWriter عشان كل print تطلع في صندوق السجل
        sys.stdout = LogWriter(self.events, sys.stdout)

    # دي بتاخد مكان xo.draw: بدل ما ترسم نافذة، بتسجل اللوحة والرسالة وبتقرا الأزرار
    def _draw(self, frame, board, msg):
        # نخزّن حالة اللوحة الحالية عشان النافذة تعرضها
        self.board = list(board)
        # ونخزّن رسالة الحالة
        self.msg = msg
        # نجرب نقرا زرار من الطابور من غير ما نستنى...
        try:
            # ...(get_nowait = ما تستناش لو فاضي)
            k = self.keys.get_nowait()
        # لو الطابور فاضي...
        except queue.Empty:
            # ...مفيش زرار
            k = None
        # نكتب كود الزرار (ord) في xo.KEY، والرقم 255 معناه ولا زرار. xo_vision بتشوفه بدالة pressed
        xo.KEY = ord(k) if k else 255
        # نستنى 50 مللي ثانية عشان ما نضغطش على المعالج
        time.sleep(0.05)
        # نرجّع True لو المستخدم داس إيقاف (xo_vision بتفهمها 'اخرج')
        return self.stop.is_set()

    # بتتنادى لما المستخدم يدوس زرار في النافذة
    def press(self, k):
        # لو اللعبة شغالة...
        if self.running:
            # ...نحط الزرار في الطابور
            self.keys.put(k)

    # ----- connection to the Arduino -----
    # connect: وصل الأردوينو في thread منفصل (عشان انتظار 'ready' ما يجمّدش النافذة)
    def connect(self, port):
        # work = الشغل الفعلي اللي هيتنفذ في الخيط
        def work():
            # نجرب نتوصل
            try:
                # نفتح البورت بسرعة 9600 (لازم تكون نفس سرعة كود الأردوينو)
                s = xo.serial.Serial(port, 9600, timeout=1)
                # الأردوينو بيعمل restart أول ما الاتصال يتفتح، فنستنى
                time.sleep(2.5)
                # t0 = وقت البداية، ready = هل الأردوينو قال جاهز؟
                t0, ready = time.time(), False
                # نستنى لحد 8 ثواني...
                while time.time() - t0 < 8:
                    # ...لو الأردوينو بعت كلمة ready...
                    if s.readline().decode(errors="ignore").strip() == "ready":
                        # ...نسجل إنه جاهز...
                        ready = True
                        # ...ونخرج من اللوب
                        break
                # لو خلصت المهلة من غير ready...
                if not ready:
                    # ...نرمي خطأ
                    raise RuntimeError("the arm did not say 'ready'")
                # نخلّي xo_vision تستخدم الاتصال ده (xo.ser)
                xo.ser = s
                # نسجل إننا متوصلين
                self.connected = True
                # الذراع لسه ما راحش للبيت بعد التوصيل
                self.homed = False
                # نبلّغ النافذة بالنجاح (مع اسم البورت)
                self.events.put(("connected", port))
            # لو أي خطأ...
            except Exception as e:
                # ...نبعت رسالة الخطأ للسجل...
                self.events.put(("error", "connect: %s" % e))
                # ...ونبلّغ إن التوصيل فشل
                self.events.put(("conn_failed", None))
        # نشغّل الخيط
        threading.Thread(target=work, daemon=True).start()

    # ----- the game -----
    # start: بتبدأ لعبة جديدة. arm_first = هل الذراع يبدأ؟ mistake = نسبة غلط الذراع (الصعوبة)
    def start(self, arm_first, mistake):
        # نحدد نسبة الغلط في xo_vision
        xo.MISTAKE = mistake
        # نشيل علم الإيقاف (ممكن يكون متحط من لعبة قبل كده)
        self.stop.clear()
        # نفضّي الطابور من أي أزرار قديمة...
        while not self.keys.empty():
            # ...(نشيل واحد واحد)
            self.keys.get_nowait()
        # نفضّي اللوحة
        self.board = [" "] * 9
        # نفضّي الرسالة
        self.msg = ""
        # نسجل إن اللعبة شغالة
        self.running = True
        # نشغل اللعبة في خيط لوحدها
        threading.Thread(target=self._run, args=(arm_first,), daemon=True).start()

    # _run: الشغل الفعلي للعبة جوه الخيط
    def _run(self, arm_first):
        # النتيجة الافتراضية: اتوقفت
        result = "stopped"
        # نبدأ
        try:
            # لو الذراع لسه ما راحش للبيت...
            if not self.homed:
                # ...نروحه لوضع البيت...
                xo.go(xo.ser, xo.HOME)
                # ...ونسجل إنه في البيت
                self.homed = True
            # نلعب لعبة كاملة، وبترجّع النتيجة: you أو arm أو draw أو stopped
            result = xo.play_game(arm_first)
        # لو المستخدم أوقف (Aborted) أو حصل خروج...
        except (Aborted, SystemExit):
            # ...مش عارفين الذراع فين دلوقتي فنخليه يروح للبيت الأول في اللعبة الجاية
            self.homed = False                      # the arm may be anywhere: go home first next time
        # أي خطأ تاني...
        except Exception as e:
            # ...برضه نعتبر الذراع في مكان مجهول
            self.homed = False
            # ...ونبعت الخطأ للسجل
            self.events.put(("error", "%s: %s" % (type(e).__name__, e)))
        # اللعبة خلصت
        self.running = False
        # نبلّغ النافذة بالنتيجة
        self.events.put(("done", result))


# overlay: بترسم المربعات والأرقام فوق صورة الكاميرا عشان تشوف الخانات اللي بيراقبها الكود
def overlay(frame, board):
    # R = نص حجم المربع المراقَب في كل خانة (28 بيكسل)
    R = xo.R
    # لكل خانة (i = رقمها من 0، c = مركزها بالبيكسل)...
    for i, c in enumerate(xo.CELLS):
        # اللون (BGR): أحمر لو X، أخضر لو O، رمادي لو فاضية
        col = (0, 0, 255) if board[i] == "X" else (0, 255, 0) if board[i] == "O" else (200, 200, 200)
        # نرسم مربع حوالين مركز الخانة
        cv2.rectangle(frame, (c[0] - R, c[1] - R), (c[0] + R, c[1] + R), col, 2)
        # ونكتب رقم الخانة (i+1) فوق المربع
        cv2.putText(frame, str(i + 1), (c[0] - R, c[1] - R - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.55, col, 2)
    # مكان الـ pick (خانة 10) ونصف حجم صندوقه
    p, r = xo.PICK, xo.PICK_R
    # نرسم مربع أخضر حوالين الـ pick
    cv2.rectangle(frame, (p[0] - r, p[1] - r), (p[0] + r, p[1] + r), (0, 255, 0), 2)
    # ونكتب 10 فوقه
    cv2.putText(frame, "10", (p[0] - r, p[1] - r - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)


# App: النافذة نفسها (كل العناصر الرسومية)
class App:
    # الخط: Tahoma (بيدعم العربي كويس على Windows)
    FONT = "Tahoma"

    # بتبني النافذة. root = النافذة الرئيسية، game = كائن Game
    def __init__(self, root, game):
        # نحفظ الاتنين
        self.root, self.g = root, game
        # النتيجة: كام مرة كسبت/الذراع كسب/تعادل
        self.score = {"you": 0, "arm": 0, "draw": 0}
        # هل ظهر تحذير 'ابعد إيدك' قبل كده؟ (بنظهره مرة واحدة بس)
        self.warned = False
        # نحتفظ بمرجع للصورة الحالية (لو اتمسح هتختفي من الـ canvas — مشكلة معروفة في tkinter)
        self.img = None
        # رسالة الحالة وقت الانتظار
        self.idle_text = tr("idle")
        # عنوان النافذة
        root.title(tr("title"))
        # لما المستخدم يدوس X لقفل النافذة، نادي دالة close بتاعتنا (عشان نوقف الذراع بأمان)
        root.protocol("WM_DELETE_WINDOW", self.close)
        # خط عادي حجم 11
        fn = (self.FONT, 11)
        # خط كبير غامق حجم 14
        big = (self.FONT, 14, "bold")

        # left = إطار (حاوية) الجزء الشمال: الصورة وشريط التوصيل
        left = ttk.Frame(root)
        # نحطه في الصف 0 العمود 0، بهوامش 8 بيكسل، ملزوق من فوق (n = north)
        left.grid(row=0, column=0, padx=8, pady=8, sticky="n")
        # right = إطار الجزء اليمين: الحالة، اللوحة، الأزرار، السجل
        right = ttk.Frame(root)
        # في العمود 1 جنب الشمال
        right.grid(row=0, column=1, padx=8, pady=8, sticky="n")

        # Canvas = مساحة رسم بحجم 640×480 خلفيتها سودا. هنعرض عليها صورة الكاميرا
        self.canvas = tk.Canvas(left, width=640, height=480, bg="black", highlightthickness=0)
        # pack = ضعه في الإطار
        self.canvas.pack()
        # شريط تحت الصورة فيه حالة التوصيل والبورت وزرار وصّل
        bar = ttk.Frame(left)
        # نحطه بعرض كامل، بمسافة 6 من فوق
        bar.pack(fill="x", pady=(6, 0))
        # Label يعرض حالة التوصيل (مش متوصل في الأول)
        self.conn = ttk.Label(bar, text=tr("conn_no"), font=fn)
        # على الشمال
        self.conn.pack(side="left")
        # زرار 'وصّل': لما يتداس ينفذ on_connect. ويتحط على اليمين
        ttk.Button(bar, text=tr("connect"), command=self.on_connect).pack(side="right")
        # Combobox = قايمة منسدلة فيها أسماء البورتات المتاحة (يختار أو يكتب)
        self.port = ttk.Combobox(bar, width=14, values=self.port_names())
        # على اليمين
        self.port.pack(side="right", padx=4)
        # كلمة 'البورت:' جنب القايمة
        ttk.Label(bar, text=tr("port"), font=fn).pack(side="right")

        # Label كبير لعرض رسالة الحالة (دورك، حط المكعب...). wraplength=330 يعني يقطع السطر لو عدّى 330 بيكسل،
        # justify="right" و anchor="e" عشان النص العربي يتحاذي يمين، ولونه أزرق غامق
        self.status = tk.Label(right, text=self.idle_text, font=big, wraplength=330, justify="right",
                               width=30, height=4, anchor="e", fg="#0b5394")
        # نحطه بعرض كامل
        self.status.pack(fill="x")

        # إطار لشبكة الـ 9 خانات (3×3)
        grid = ttk.Frame(right)
        # نحطه
        grid.pack(pady=6)
        # ليستة الـ Labels التسعة
        self.cells = []
        # نعمل 9 خانات...
        for i in range(9):
            # كل خانة Label بتعرض رقمها بخط كبير (رمادي) وإطار بارز
            lab = tk.Label(grid, text=str(i + 1), width=3, font=(self.FONT, 24, "bold"), relief="ridge", bd=2, fg="#999999")
            # نرتبها في شبكة: صف = i÷3 (القسمة الصحيحة) وعمود = باقي القسمة على 3
            lab.grid(row=i // 3, column=i % 3, padx=2, pady=2)
            # نضيفها لليستة عشان نعدّلها بعدين (X أو O)
            self.cells.append(lab)

        # Label بيعرض النتيجة
        self.score_lbl = ttk.Label(right, text=tr("score") % (0, 0, 0), font=big)
        # نحطه
        self.score_lbl.pack(pady=4)

        # إطار الاختيارات (مين يبدأ + الصعوبة)
        opts = ttk.Frame(right)
        # نحطه
        opts.pack(fill="x", pady=4)
        # متغير tkinter بيخزن اختيار 'مين يبدأ' (me افتراضي). Radiobutton بيغيّره
        self.who = tk.StringVar(value="me")
        # متغير الصعوبة. القيمة الأولية من xo.MISTAKE: 45 → easy، 0 → hard، أي حاجة تانية → medium
        self.level = tk.StringVar(value={45: "easy", 0: "hard"}.get(xo.MISTAKE, "medium"))
        # ليستة أزرار الاختيار (عشان نعطّلها لما اللعبة تشتغل)
        self.radios = []
        # نبني صفين: صف 'مين يبدأ؟' وصف 'الصعوبة'. كل صف = (عنوان، المتغير، الاختيارات)
        for row, (label, var, items) in enumerate([
                # صف مين يبدأ: أنا / الذراع / عشوائي
                (tr("who"), self.who, [("me", "me"), ("arm", "arm"), ("rnd", "random")]),
                # صف الصعوبة: سهل / متوسط / صعب
                (tr("level"), self.level, [("easy", "easy"), ("medium", "medium"), ("hard", "hard")])]):
            # العنوان في العمود 3 (أقصى اليمين عشان العربي)
            ttk.Label(opts, text=label, font=fn).grid(row=row, column=3, padx=6, pady=2, sticky="e")
            # لكل اختيار في الصف...
            for col, (tkey, val) in enumerate(items):
                # ...نعمل زرار اختيار نصه من الترجمة وقيمته val وبيربط بالمتغير var
                rb = ttk.Radiobutton(opts, text=tr(tkey), variable=var, value=val)
                # نحطه في العمود 2 ناقص col (يعني ترتيب معكوس لليمين)
                rb.grid(row=row, column=2 - col, padx=4)
                # نضيفه للليستة
                self.radios.append(rb)

        # كائن لتنسيق ttk
        style = ttk.Style()
        # نعمل ستايل اسمه Big.TButton بخط غامق 12 وحشو 6 للأزرار الكبيرة
        style.configure("Big.TButton", font=(self.FONT, 12, "bold"), padding=6)
        # زرار 'ابدأ لعبة' → on_start
        self.b_start = ttk.Button(right, text=tr("start"), style="Big.TButton", command=self.on_start)
        # زرار 'إيقاف' → on_stop
        self.b_stop = ttk.Button(right, text=tr("stop"), style="Big.TButton", command=self.on_stop)
        # زرار 'الذراع يعيد آخر حركة' → بيبعت الحرف r للعبة (lambda علشان نمرر الحرف)
        self.b_redo = ttk.Button(right, text=tr("redo"), style="Big.TButton", command=lambda: self.press("r"))
        # زرار 'تمام، كمّل' → الحرف s
        self.b_fine = ttk.Button(right, text=tr("fine"), style="Big.TButton", command=lambda: self.press("s"))
        # زرار 'إلغاء الإعادة' → الحرف c
        self.b_cancel = ttk.Button(right, text=tr("cancel"), style="Big.TButton", command=lambda: self.press("c"))
        # نحط الخمس أزرار...
        for b in (self.b_start, self.b_stop, self.b_redo, self.b_fine, self.b_cancel):
            # ...واحد تحت التاني بعرض كامل
            b.pack(fill="x", pady=2)

        # صندوق نصوص للسجل، للقراءة بس (disabled) عشان المستخدم ما يكتبش فيه
        self.logbox = tk.Text(right, height=7, width=44, state="disabled", font=(self.FONT, 9))
        # نحطه
        self.logbox.pack(pady=(6, 0))

        # نربط أزرار الكيبورد r و s و c
        for k in ("r", "s", "c"):
            # كل مرة يتدوس حرف ننفّذ press(k). (k=k جوه lambda عشان كل حرف ياخد قيمته مش آخر قيمة)
            root.bind("<Key-%s>" % k, lambda e, k=k: self.press(k))
        # نبدأ والأزرار في حالة 'مش شغال' (ابدأ مفعّل والباقي معطّل)
        self.set_running(False)
        # بعد 300 مللي ثانية نحاول نوصّل الأردوينو تلقائياً
        root.after(300, self.auto_connect)
        # نبدأ لوب التحديث الدوري
        self.tick()

    # ----- helpers -----
    # port_names: بترجّع قايمة أسماء البورتات
    def port_names(self):
        # نجرب...
        try:
            # ...نجيب كل البورتات ونرجّع أسماءها
            return [p.device for p in xo.serial.tools.list_ports.comports()]
        # لو فشل...
        except Exception:
            # ...قايمة فاضية
            return []

    # log: بتضيف سطر في صندوق السجل
    def log(self, text):
        # نفتح الصندوق للكتابة مؤقتاً
        self.logbox.config(state="normal")
        # نكتب السطر في الآخر
        self.logbox.insert("end", text + "\n")
        # نعمل scroll لآخر سطر
        self.logbox.see("end")
        # نقفله تاني
        self.logbox.config(state="disabled")

    # set_running: بتفعّل أو بتعطّل الأزرار حسب إن كانت اللعبة شغالة
    def set_running(self, running):
        # زرار ابدأ: معطّل لو شغالة، مفعّل لو لأ
        self.b_start.config(state="disabled" if running else "normal")
        # الأزرار التانية (إيقاف، إعادة...)...
        for b in (self.b_stop, self.b_redo, self.b_fine, self.b_cancel):
            # ...العكس: مفعّلة لو شغالة بس
            b.config(state="normal" if running else "disabled")
        # أزرار الاختيار (مين يبدأ والصعوبة)...
        for rb in self.radios:
            # ...معطّلة وقت اللعب
            rb.config(state="disabled" if running else "normal")

    # ----- connection -----
    # auto_connect: بتدور على الأردوينو وتوصّل لوحدها بعد ما النافذة تفتح
    def auto_connect(self):
        # ليستة البورتات
        ports = []
        # نجرب نجيبها...
        try:
            # ...كل البورتات المتاحة
            ports = list(xo.serial.tools.list_ports.comports())
        # لو فشل...
        except Exception:
            # ...نكمل من غير
            pass
        # نحدّث قايمة البورتات في الـ Combobox
        self.port.config(values=[p.device for p in ports])
        # نلف على البورتات...
        for p in ports:
            # نجمع وصف البورت واسم المصنّع
            d = (p.description or "") + (p.manufacturer or "")
            # لو فيه كلمة Arduino أو CH340 أو USB-SERIAL (شرائح USB الشائعة للأردوينو)...
            if "Arduino" in d or "CH340" in d or "USB-SERIAL" in d.upper():
                # ...نختار البورت ده في القايمة...
                self.port.set(p.device)
                # ...ونوصّل
                self.on_connect()
                # ...وننهي
                return
        # لو مفيش تعرّف واضح بس فيه بورت واحد بس...
        if len(ports) == 1:
            # ...نفترض إنه هو...
            self.port.set(ports[0].device)
            # ...ونوصّل
            self.on_connect()

    # on_connect: بتتنادى لما تدوس 'وصّل'
    def on_connect(self):
        # اسم البورت المكتوب/المختار
        name = self.port.get().strip()
        # لو فاضي...
        if not name:
            # ...نحدّث القايمة...
            self.port.config(values=self.port_names())
            # ...ونخرج
            return
        # نكتب 'بوصّل...' في حالة التوصيل
        self.conn.config(text=tr("conn_wait"))
        # نبدأ التوصيل في الخلفية
        self.g.connect(name)

    # ----- buttons -----
    # on_start: بتتنادى لما تدوس 'ابدأ لعبة'
    def on_start(self):
        # لو الذراع مش متوصل...
        if not self.g.connected:
            # ...نظهر تحذير 'وصّل الذراع الأول'...
            messagebox.showwarning(tr("hands_title"), tr("need_conn"))
            # ...ونخرج
            return
        # أول مرة بس...
        if not self.warned:
            # ...نسأل 'ابعد إيدك عن الذراع. جاهز؟' (موافق/إلغاء)، ولو داس إلغاء...
            if not messagebox.askokcancel(tr("hands_title"), tr("hands")):
                # ...نخرج
                return
            # نسجل إننا حذّرنا
            self.warned = True
        # نقرا اختيار مين يبدأ
        who = self.who.get()
        # لو اختار me أو arm: الذراع يبدأ لو arm. لو عشوائي: 50% احتمال (random.random() < 0.5)
        arm_first = (who == "arm") if who in ("me", "arm") else random.random() < 0.5
        # نحوّل اختيار الصعوبة (easy/medium/hard) لنسبة الغلط من xo.LEVELS (45 / 20 / 0)
        mistake = {"easy": xo.LEVELS["easy"], "medium": xo.LEVELS["medium"], "hard": xo.LEVELS["hard"]}[self.level.get()]
        # نبدأ اللعبة
        self.g.start(arm_first, mistake)
        # ونعطّل/نفعّل الأزرار المناسبة
        self.set_running(True)

    # on_stop: زرار الإيقاف
    def on_stop(self):
        # نرفع علم الإيقاف، فأول حركة (safe_go) أو أول رسم (_draw) هتقطع اللعبة
        self.g.stop.set()

    # press: تمرير الزرار للعبة
    def press(self, k):
        # نبعتها لكائن Game
        self.g.press(k)

    # close: لما تقفل النافذة
    def close(self):
        # نوقف اللعبة الأول
        self.g.stop.set()
        # ونقول لـ thread الكاميرا يقف
        self.g.closing = True
        # ونقفل النافذة
        self.root.destroy()

    # ----- refresh loop -----
    # tick: لوب التحديث. بينفذ كل 70 مللي ثانية (حوالي 14 مرة في الثانية):
    # يرسم الكاميرا، يقرا الأحداث، يحدّث الواجهة
    def tick(self):
        # نرسم صورة الكاميرا
        self.draw_camera()
        # نقرا أي أحداث من اللعبة (log, error, done...)
        self.drain()
        # نحدّث النصوص وألوان الخانات
        self.refresh()
        # نجدول نفس الدالة بعد 70 مللي ثانية (بتفضل شغالة لحد ما نقفل)
        self.root.after(70, self.tick)

    # draw_camera: بتحط آخر صورة من الكاميرا على الـ canvas
    def draw_camera(self):
        # نجيب نسخة من آخر صورة
        f = self.g.peek()
        # لو لسه مفيش صورة...
        if f is None:
            # ...نخرج
            return
        # نرسم عليها المربعات والأرقام
        overlay(f, self.g.board)
        # نجيب ارتفاع وعرض الصورة (shape بترجع الارتفاع، العرض، القنوات)
        h, w = f.shape[:2]
        # لو حجم الـ canvas مش بنفس حجم الصورة...
        if int(self.canvas["width"]) != w or int(self.canvas["height"]) != h:
            # ...نظبطه
            self.canvas.config(width=w, height=h)
        # نحوّل الصورة لصيغة PNG في الذاكرة (tkinter ما بيقرأش صورة OpenCV مباشرة)
        ok, png = cv2.imencode(".png", f)
        # لو التحويل نجح...
        if ok:
            # ...ننشئ صورة tkinter من بايتات الـ PNG بعد ترميزها base64
            self.img = tk.PhotoImage(data=base64.b64encode(png.tobytes()))
            # ...ونعرضها في الركن الشمال فوق (nw = north-west)
            self.canvas.create_image(0, 0, anchor="nw", image=self.img)

    # refresh: بتحدّث نص الحالة وخانات اللوحة
    def refresh(self):
        # لو اللعبة شغالة...
        if self.g.running:
            # ...نعرض رسالة الحالة مترجمة
            self.status.config(text=status_text(self.g.msg))
        # لكل خانة من التسعة...
        for i, lab in enumerate(self.cells):
            # نقرا قيمتها: X أو O أو مسافة
            v = self.g.board[i]
            # لو X (مكعبك الأحمر)...
            if v == "X":
                # ...نكتب X بالأحمر
                lab.config(text="X", fg="#cc0000")
            # لو O (مكعب الذراع الأخضر)...
            elif v == "O":
                # ...نكتب O بالأخضر
                lab.config(text="O", fg="#1a8f3c")
            # لو فاضية...
            else:
                # ...نكتب رقمها بلون رمادي فاتح
                lab.config(text=str(i + 1), fg="#aaaaaa")

    # drain: بتفضّي طابور الأحداث وتعالج كل حدث
    def drain(self):
        # نكرر...
        while True:
            # ...نجرب نجيب حدث من غير انتظار...
            try:
                # ...كل حدث = (نوعه، قيمته)
                kind, val = self.g.events.get_nowait()
            # لو الطابور فاضي...
            except queue.Empty:
                # ...خلصنا، نخرج
                return
            # حدث log → رسالة سجل...
            if kind == "log":
                # ...نترجمها ونعرضها في الصندوق
                self.log(translate_log(val))
            # حدث connected → اتوصلنا...
            elif kind == "connected":
                # ...نعرض 'الذراع متوصل (البورت)'
                self.conn.config(text=tr("conn_ok") % val)
            # حدث conn_failed → التوصيل فشل...
            elif kind == "conn_failed":
                # ...نعرض 'الذراع مش متوصل'
                self.conn.config(text=tr("conn_no"))
            # حدث error → خطأ...
            elif kind == "error":
                # ...نعرضه في السجل
                self.log(val)
            # حدث done → اللعبة خلصت...
            elif kind == "done":
                # ...نعالج النتيجة
                self.on_done(val)

    # on_done: بتتنادى لما اللعبة تخلص. result = you أو arm أو draw أو stopped
    def on_done(self, result):
        # نرجّع الأزرار لحالة 'مش شغال'
        self.set_running(False)
        # لو النتيجة واحدة من (you, arm, draw) يعني اللعبة خلصت بفوز أو تعادل...
        if result in self.score:
            # ...نزوّد العداد
            self.score[result] += 1
            # ...ونحدّث نص النتيجة
            self.score_lbl.config(text=tr("score") % (self.score["you"], self.score["arm"], self.score["draw"]))
            # مفاتيح رسايل النتيجة لكل حالة
            names = {"you": "r_you", "arm": "r_arm", "draw": "r_draw"}
            # نعرض 'كسبت!' أو 'الذراع كسب' أو 'تعادل' + سطر 'شيل كل المكعبات...'
            self.status.config(text=tr(names[result]) + "\n" + tr("clear"))
            # نبدّل مين يبدأ في اللعبة الجاية (me ↔ arm) عشان نلعب بالدور. (عشوائي يفضل عشوائي)
            self.who.set({"me": "arm", "arm": "me"}.get(self.who.get(), self.who.get()))   # take turns
        # وإلا (يعني stopped)...
        else:
            # ...نعرض رسالة 'اللعبة وقفت'
            self.status.config(text=tr("stopped"))


# main: نقطة بداية البرنامج
def main():
    # لو نظام الـ IK شغال...
    if xo.USE_IK:
        # ...نجرب...
        try:
            # ...نفحص إن كل الأماكن (pick والتسع خانات) ممكن الذراع يوصلها قبل ما نفتح أي حاجة
            xo.ik_check_all()
        # لو حصل IKError (استخدمنا getattr عشان لو arm_ik مش موجود ما يقعش الكود)...
        except getattr(getattr(xo, "arm_ik", None), "IKError", Exception) as e:
            # ...نطبع الخطأ...
            print("IK: a spot is not reachable:", e)
            # ...ننشئ نافذة مؤقتة...
            r = tk.Tk()
            # ...ونخفيها (عشان نظهر رسالة الخطأ بس من غير نافذة فاضية)
            r.withdraw()
            # ...ونظهر رسالة الخطأ
            messagebox.showerror("IK", str(e))
            # ...وننهي البرنامج
            return
    # ننشئ كائن اللعبة
    game = Game()
    # نطبّق الـ monkey patching على xo_vision
    game.install()
    # نشغّل thread الكاميرا
    game.start_camera()
    # ننشئ النافذة الرئيسية
    root = tk.Tk()
    # نبني الواجهة
    App(root, game)
    # نبدأ حلقة الأحداث (البرنامج بيفضل شغال هنا لحد ما نقفل النافذة)
    root.mainloop()


# نشغّل main بس لو الملف اتشغّل مباشرة
if __name__ == "__main__":
    # تشغيل البرنامج
    main()
