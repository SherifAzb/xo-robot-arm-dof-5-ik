# =====================================================================
# ملف: xo_vision.py  (العقل الرئيسي: الكاميرا + اللعبة + تحريك الذراع)
# ده أهم ملف في المشروع. فيه كل حاجة:
#   1) الاتصال بالأردوينو وتحريك الذراع (go, slow, grip, pick, put)
#   2) الرؤية بالكاميرا: بنعرف مكعباتك الحمرا ومكعب الذراع الأخضر من لونهم (masks, box)
#   3) ذكاء اللعبة: خوارزمية minimax اللي بتلعب XO بشكل مثالي (وبنحط غلطات عشان الصعوبة)
#   4) اللوب الرئيسي للعبة (play_game, arm_turn)
#   5) أوضاع "التعليم" (teachpick, teachcells) لو مش بنستخدم الـ IK
#
# فكرة اللعبة: إنت بتلعب بالمكعبات الحمرا (X). الذراع بيلعب بمكعب أخضر (O).
# بتحط مكعبك الأحمر في خانة، الكاميرا تشوفه، الذراع يحسب أحسن رد، تحط المكعب الأخضر على
# مكان خاص (خانة رقم 10 = الـ pick)، الذراع يمسكه ويحطه في الخانة اللي اختارها.
#
# طرق التشغيل:
#   python xo_vision.py                  ← لعب عادي
#   python xo_vision.py teachpick        ← تعليم وضع المسك (خانة 10) يدوياً
#   python xo_vision.py teachcells       ← تعليم أوضاع النزول للخانات التسعة
#   python xo_vision.py teachcells cell=5  ← إعادة تعليم الخانة 5 بس
#   python ik_setup.py                   ← إعداد الـ IK مرة واحدة (بعدها الملف ده بيستخدمه)
#   python xo_vision.py noverify         ← بلاش نتأكد بالكاميرا إن المكعب وصل الخانة
#   python xo_vision.py noik             ← تجاهل الـ IK واستخدم الأوضاع اللي اتعلّمت
#   python xo_vision.py level=easy|medium|hard   ← صعوبة الذراع (نسبة غلطاته)
#   python xo_vision.py mistake=30       ← نسبة غلط بالظبط (30%)
# =====================================================================
# بروتوكول الاتصال بالأردوينو (مهم تفهمه في المناقشة):
#   الكمبيوتر بيبعت نص:  "M v1 v2 v3 v4 v5 v6\n"  (M = move، و6 قيم للسيرفوهات الست)
#   الأردوينو بيحرك السيرفوهات وبعدين بيرد بكلمة "done"
#   لما الأردوينو يشتغل أو يعمل restart بيبعت كلمة "ready"
#   السيرفوهات: 0 قاعدة | 1 كتف | 2 كوع | 3 لف الجريبر | 4 رسغ | 5 فكّين الجريبر
# =====================================================================
# time (انتظار) | sys (arguments وخروج) | json (قراءة الملفات) | random (عشوائي) | os (فحص وجود ملف)
import time, sys, json, random, os
# numpy: مكتبة الحسابات على المصفوفات (سريعة جداً) وبنسميها np. هنستخدمها في معالجة الصورة وفي الحسابات الرياضية
import numpy as np
# OpenCV: مكتبة الكاميرا ومعالجة الصور
import cv2
# pyserial: للتواصل مع الأردوينو عن طريق USB (serial = تسلسلي)
import serial
# جزء من pyserial بيجيب قايمة البورتات المتاحة
import serial.tools.list_ports

# Usage:
#   python xo_vision.py                  play
#   python xo_vision.py teachpick        teach the fixed pick pose (spot 10)
#   python xo_vision.py teachcells       teach the 9 drop poses one by one
#   python xo_vision.py teachcells cell=5   re-teach only cell 5
#   python ik_setup.py                   one-time inverse-kinematics setup (then this file uses it)
#   python xo_vision.py noverify         do not check by camera that the cube really arrived in its cell
#   python xo_vision.py noik             ignore the IK setup and use the taught poses
#   python xo_vision.py level=easy|medium|hard   how often the arm makes mistakes
#   python xo_vision.py mistake=30       exact mistake chance in percent

# نحاول نستورد msvcrt (مكتبة Windows)...
try:
    # ...مكتبة قراءة الكيبورد على Windows
    import msvcrt
    # ...لو نجح الاستيراد نعرّف get_key تقرا حرف واحد فوراً من غير Enter
    def get_key():
        # getwch = قراءة حرف (wide char)
        return msvcrt.getwch()
# لو فشل (يعني مش Windows)...
except ImportError:
    # ...نعرّف بديل...
    def get_key():
        # ...يطلب منك تكتب حرف وتدوس Enter...
        s = input("key + Enter: ")
        # ...ونرجّع أول حرف (أو Enter \r لو ما كتبتش حاجة)
        return s[:1] if s else "\r"

# قيم الجريبر: مفتوح = 470 (الفكّين مفتوحين)، مقفول = 420 (مقفول من غير مكعب)
OPEN, CLOSED = 470, 420
# GRIP = قيمة الجريبر وهو ماسك المكعب. ضبطناها بـ grip_test.py. قيمة أقل = ضغط أقوى
GRIP = 420      # grip value on the cube (tuned with grip mode)
# نلف على الكلام اللي اتكتب في الـ terminal بعد اسم الملف...
for _a in sys.argv[1:]:
    # ...لو لقينا كلمة بتبدأ بـ grip= (مثلاً grip=415)...
    if _a.startswith("grip="):
        # ...ناخد الرقم اللي بعد علامة = (من الحرف رقم 5) ونخليه قيمة GRIP الجديدة
        GRIP = int(_a[5:])
# SETTLE = كام ثانية نستنى بعد ما نقفل الجريبر قبل ما نرفع (عشان المسك يثبت)
SETTLE = 0.8    # seconds to wait after gripping before lifting
# هل نتأكد بالكاميرا إن المكعب اتشال فعلاً من الخانة 10؟
CHECK_PICK = True   # use the camera to check the cube was really lifted
# أقصى عدد محاولات لمسك المكعب لو المسك فشل
PICK_TRIES = 3      # how many times to retry a failed pick
# HOME = وضع البيت (6 قيم: قاعدة، كتف، كوع، لف، رسغ، جريبر مقفول). نقطة أمان نرجعلها دايماً
HOME = [325, 285, 425, 400, 210, CLOSED]
# نفس البيت والجريبر مفتوح (أول 5 قيم + OPEN)
HOME_OPEN = HOME[:5] + [OPEN]
# نفس البيت والجريبر على قيمة GRIP (يعني ماسك المكعب وهو راجع للبيت)
HOME_CARRY = HOME[:5] + [GRIP]   # home while holding the cube
# HOVER_FRAC = 0.6: لما الذراع يقرّب من مكان أو يبعد، بنقطع 60% من المسافة ناحية البيت عشان نعمل 'مسار طيران' آمن فوق اللوحة
HOVER_FRAC = 0.6
# أقل وأعلى قيمة مسموحة لأي سيرفو (حماية)
LOW, HIGH = 60, 620

# CELLS = إحداثيات مراكز الخانات التسعة في الصورة (بيكسل x,y). دي القيم القديمة الافتراضية
CELLS = [[165,105],[250,105],[335,105],[165,190],[250,190],[335,190],[165,275],[250,275],[335,275]]
# PICK = مكان خانة 10 (مكان المكعب الأخضر) في الصورة، افتراضي
PICK = [240, 350]
# نحاول نقرا النقط المحفوظة من grid_points.py...
try:
    # ...نفتح الملف xo_points.json ونحوله لقاموس...
    _d = json.load(open("xo_points.json"))
    # ...ونبدّل الخانات الافتراضية باللي في الملف...
    CELLS = _d["CELLS"]
    # ...وكمان مكان الـ pick
    PICK = _d["PICK"]
    # ...ونطبع إننا بنستخدم النقط المحفوظة
    print("Using points from xo_points.json")
# لو الملف مش موجود أو بايظ...
except Exception:
    # ...نطبع تحذير ونكمل بالنقط القديمة
    print("xo_points.json not found, using the old points")
# LEVELS = نسبة احتمال إن الذراع يلعب حركة عشوائية سيئة: سهل 45% | متوسط 20% | صعب 0% (دايماً أحسن حركة)
LEVELS = {"easy": 45, "medium": 20, "hard": 0}   # % chance of a random (bad) move
# نسبة الغلط الافتراضية = متوسط (20%)
MISTAKE = LEVELS["medium"]
# نلف على الأوامر مرة تانية...
for _a in sys.argv[1:]:
    # ...لو لقينا level=easy/medium/hard (وصحيحة)...
    if _a.startswith("level=") and _a[6:] in LEVELS:
        # ...ناخد النسبة المقابلة (_a[6:] = الكلمة بعد level=)
        MISTAKE = LEVELS[_a[6:]]
    # ...أو لو لقينا mistake=رقم...
    if _a.startswith("mistake="):
        # ...ناخد الرقم ونحصره بين 0 و100
        MISTAKE = max(0, min(100, int(_a[8:])))
# نطبع نسبة الغلط الحالية
print("Arm mistake chance: %d%%" % MISTAKE)
# R = نص حجم المربع اللي بنراقبه جوه كل خانة (28 بيكسل يعني مربع 56×56)
R = 28          # half size of the box checked inside each cell
# PICK_R = نص حجم المربع حوالين مكان الـ pick (أكبر: 40)
PICK_R = 40     # half size of the box where the green cube waits
# RED_MIN = أقل عدد بكسلات حمرا في الخانة عشان نعتبر إن فيها مكعبك (300 بكسل). غير كده ممكن يبقى ضوضاء
RED_MIN = 300   # red pixels needed to say a cell has your cube
# GREEN_MIN = أقل عدد بكسلات خضرا عشان نقول المكعب الأخضر موجود في مكانه (400 بكسل)
GREEN_MIN = 400 # green pixels needed to say the arm's cube is on spot 10
# WAIT_MOVE = لازم نستنى 5 ثواني من غير تغيير بعد ما تحط مكعبك عشان الذراع يبدأ يرد (عشان إيدك تبعد وما يقراش حركة غلط)
WAIT_MOVE = 5   # seconds to wait after your move before the arm answers

# PTS = نقط المعايرة القديمة (calibration) من calib.txt. بتستخدم بس لو الـ IK مش شغال
PTS = []
# لو الملف موجود...
if os.path.exists("calib.txt"):
    # ...نقرا سطر سطر...
    for line in open("calib.txt"):
        # ...ونشيل المسافات الزيادة...
        line = line.strip()
        # ...لو السطر مش فاضي...
        if line:
            # ...نحوله من نص JSON لليستة [x, y, [6 قيم سيرفو]] ونخزنه كـ tuple
            PTS.append(tuple(json.loads(line)))

# ملف الأوضاع اللي اتعلّمت يدوياً بأوضاع teachpick/teachcells
POSES_FILE = "xo_poses.json"
# نحاول نقراه...
try:
    # ...ونحوله لقاموس...
    _p = json.load(open(POSES_FILE))
# لو مش موجود أو بايظ...
except Exception:
    # ...نعتبره قاموس فاضي
    _p = {}
# وضع المسك المتعلّم (سيرفوهات واقف على المكعب في خانة 10)
PICK_POSE = _p.get("pick")          # fixed pick pose, taught directly
# نفس المكان لكن مرفوع لفوق بشكل مستقيم
PICK_UP = _p.get("pick_up")         # same spot, lifted straight up
# أوضاع النزول المتعلّمة لكل خانة (مفاتيح "0" لـ "8")
CELL_POSES = _p.get("cells", {})    # drop poses taught directly, keys "0".."8"
# الأوضاع المرفوعة فوق كل خانة
CELL_UP = _p.get("cells_up", {})    # the lifted pose above each cell
# لو وضع المسك المتعلّم موجود...
if PICK_POSE:
    # ...نطبع إننا هنستخدمه
    print("Using the taught pick pose:", PICK_POSE)
# نطبع أرقام الخانات اللي اتعلّمت (+1 عشان العرض من 1)
print("Taught drop cells:", sorted(int(k) + 1 for k in CELL_POSES))

# USE_IK = هل بنستخدم الـ Inverse Kinematics؟ افتراضياً لأ
USE_IK = False
# لو المستخدم ما كتبش noik...
if "noik" not in sys.argv[1:]:
    # ...نجرب...
    try:
        # ...نستورد arm_ik.py...
        import arm_ik
        # ...ونحمّل إعدادات الـ IK من ik_config.json...
        IKCFG = arm_ik.load_cfg()
        # ...الـ IK يشتغل بس لو جدول التحويل (servo) موجود ومكان اللوحة معروف
        USE_IK = bool(IKCFG.get("servo") and arm_ik.has_layout(IKCFG))
    # لو ملف arm_ik.py مش موجود...
    except ImportError:
        # ...نكمل من غير IK
        pass
# نطبع إن الـ IK شغال (ON) أو لأ
print("Inverse kinematics:", "ON" if USE_IK else "off (run ik_setup.py to turn it on)")

# fit: دالة التقريب (الطريقة القديمة قبل الـ IK): بتاخد نقطة (x,y) من الصورة وتحسب لها قيم السيرفوهات بالاستنتاج من نقط المعايرة المحفوظة (PTS).
# الطريقة اسمها Weighted Linear Regression (انحدار خطي موزون): نعمل معادلة خطية قيم_السيرفو = a·x + b·y + c
# لكن النقط القريبة من النقطة المطلوبة وزنها أكبر (sigma = 90 بيكسل = مدى التأثير)
def fit(pts, x, y, sigma=90):
    # A = مصفوفة المدخلات: كل صف [x, y, 1] لنقطة معايرة (الـ 1 عشان الثابت c)
    A = np.array([[p[0], p[1], 1] for p in pts], float)
    # V = مصفوفة القيم المطلوبة: كل صف = 6 قيم سيرفو لنقطة المعايرة (p[2])
    V = np.array([p[2] for p in pts], float)
    # d2 = مربع المسافة بين كل نقطة معايرة والنقطة المطلوبة (فيثاغورث من غير جذر)
    d2 = np.array([(p[0] - x) ** 2 + (p[1] - y) ** 2 for p in pts], float)
    # w = الأوزان: دالة جاوسية exp(−d²/2σ²) → كل ما النقطة أبعد الوزن يقل. +0.001 عشان ما يبقاش صفر خالص
    w = np.exp(-d2 / (2 * sigma ** 2)) + 1e-3
    # جذر الأوزان، وبنحوله لعمود ([:, None]) عشان نضربه في المصفوفات
    sw = np.sqrt(w)[:, None]
    # نحل المعادلة بطريقة المربعات الصغرى (least squares): الوزن بيتضرب في الطرفين. [0] = نجيب معاملات الحل بس
    coef = np.linalg.lstsq(A * sw, V * sw, rcond=None)[0]
    # نطبّق المعاملات على النقطة المطلوبة [x,y,1] (@ = ضرب مصفوفات) ونرجّع القيم الست المتوقعة
    return np.array([x, y, 1]) @ coef

# pose_for: بتاخد نقطة (بيكسل) وترجّع 5 قيم سيرفو للوصول ليها (بنستبعد الجريبر)
def pose_for(p):
    # نقرّب كل قيمة لرقم صحيح ونحتفظ بأول 5 بس ([:5])
    return [int(round(v)) for v in fit(PTS, p[0], p[1])][:5]

# toward_home: بتاخد وضع (pose) وبتحرّكه نسبة frac من الطريق ناحية البيت (للمفاصل 1,2,3: كتف، كوع، لف).
# بنستخدمها عشان نعمل 'مسار طيران' أعلى من اللوحة قبل النزول للخانة
def toward_home(pose, frac=None):
    # لو ما اتحددتش النسبة...
    if frac is None:
        # ...نستخدم 0.6 الافتراضية
        frac = HOVER_FRAC
    # ننسخ الوضع (عشان ما نعدّلش الأصلي)
    h = list(pose)
    # نلف على الكتف (1) والكوع (2) ولف الجريبر (3)...
    for j in (1, 2, 3):
        # ...القيمة الجديدة = القيمة + نسبة × (قيمة البيت − القيمة)
        h[j] = int(round(pose[j] + frac * (HOME[j] - pose[j])))
    # نرجّع الوضع الجديد
    return h

# POSES = قاموس أوضاع النزول لكل خانة (فاضي)
POSES = {}
# لو الـ IK مش شغال، نلف على الخانات التسعة (لو شغال نلف على ليستة فاضية)...
for i, c in (enumerate(CELLS) if not USE_IK else []):
    # ...نجيب الوضع المتعلّم للخانة دي...
    pose = CELL_POSES.get(str(i))
    # ...لو مش متعلّم...
    if pose is None:
        # ...نخمّنه من نقط المعايرة (أقل دقة)
        pose = pose_for(c)          # fallback guess, much less accurate
    # نتأكد إن كل قيمة في الحدود الآمنة...
    if any(v < LOW or v > HIGH for v in pose):
        # ...لو مش آمنة نطبع...
        print("Pose outside safe limits for cell", i + 1, pose)
        # ...ونوقف البرنامج
        sys.exit(1)
    # نخزّن الوضع للخانة
    POSES[i] = list(pose)
# UPS = أوضاع الرفع فوق كل خانة. المفاتيح بتتحول من نص لرقم صحيح
UPS = {int(k): v for k, v in CELL_UP.items()}

# find_port: تدوّر على بورت الأردوينو (زي اللي في arm_ik.py)
def find_port():
    # نجيب قايمة البورتات
    ports = list(serial.tools.list_ports.comports())
    # نلف عليهم...
    for p in ports:
        # ...ونجمع الوصف واسم المصنّع...
        d = (p.description or "") + (p.manufacturer or "")
        # ...لو فيها كلمة Arduino أو CH340...
        if "Arduino" in d or "CH340" in d:
            # ...نرجّع البورت ده
            return p.device
    # لو فيه بورت واحد بس...
    if len(ports) == 1:
        # ...ناخده
        return ports[0].device
    # غير كده نطلب من المستخدم يكتب اسم البورت
    return input("Type the port name (for example COM3): ").strip()

# wait_done: بتستنى رد "done" من الأردوينو (أقصى 30 ثانية)
def wait_done(ser, secs=30):
    # وقت البداية
    t = time.time()
    # نستنى لحد المهلة...
    while time.time() - t < secs:
        # ...نجرب نقرا سطر من الأردوينو...
        try:
            # ...ونحوله لنص ونشيل المسافات
            line = ser.readline().decode(errors="ignore").strip()
        # لو الاتصال اتقطع...
        except Exception as e:
            # ...نطبع إن USB اتفصل...
            print("The USB connection to the Arduino was lost:", e)
            # ...ونقترح نفحص الكابل وكهربا السيرفوهات...
            print("-> check the USB cable and the servo power supply, then start again.")
            # ...ونوقف
            sys.exit(1)
        # لو السطر done...
        if line == "done":
            # ...الحركة خلصت، نخرج
            return
        # لو ready في نص الحركة...
        if line == "ready":
            # ...يبقى الأردوينو عمل restart (يعني الكهربا ضعفت وقت الحركة)...
            print("The Arduino RESTARTED in the middle of a move.")
            # ...غالباً مشكلة في مصدر كهربا السيرفوهات...
            print("-> almost always a power problem (servo supply too weak, voltage dips). Cut the power.")
            # ...نوقف للأمان
            sys.exit(1)
    # لو المهلة خلصت من غير رد...
    print("Arm did not answer. Cut the power.")
    # ...نوقف ونقول اقطع الكهربا
    sys.exit(1)

# go: بتبعت أمر حركة للأردوينو (6 قيم) وبتستنى ما يخلص. دي الدالة اللي كل الحركات بتعدّي عليها
def go(ser, p):
    # نحصر كل قيمة بين LOW و HIGH ونحولها لأعداد صحيحة (حماية)
    p = [min(HIGH, max(LOW, int(v))) for v in p]
    # نجرب نبعت...
    try:
        # ...الأمر على شكل نص 'M 325 285 425 400 210 470' + سطر جديد، encode بتحوله بايتات
        ser.write(("M " + " ".join(str(v) for v in p) + "\n").encode())
    # لو الاتصال فشل...
    except Exception as e:
        # ...نطبع...
        print("The USB connection to the Arduino was lost:", e)
        # ...ونوقف
        sys.exit(1)
    # نستنى 'done'
    wait_done(ser)

# slow: حركة تدريجية من وضع a لوضع b في عدد خطوات (steps). بتخلّي الحركة ناعمة ومستقيمة بدل قفزة واحدة
def slow(ser, a, b, steps=6):
    # لكل خطوة i من 1 لحد steps...
    for i in range(1, steps + 1):
        # ...نحسب كل مفصل: a + (b − a) × (i/steps) (interpolation خطي) ونروحله. j بتلف على الست مفاصل
        go(ser, [a[j] + (b[j] - a[j]) * i / steps for j in range(6)])

# grip: بتقفل الجريبر على المكعب على مهل (docstring: بنقفل بخطوات صغيرة عشان الفكّين تتمركز حوالين المكعب)
def grip(ser, pose):
    """Close gently in small steps so the jaws center the cube, then settle."""
    # نبدأ من الفتح الكامل
    g = OPEN
    # طول ما ناقص 15 لسه أكبر من قيمة المسك...
    while g - 15 > GRIP:
        # ...نقفل 15 وحدة...
        g -= 15
        # ...نبعت الوضع (أول 5 قيم) + قيمة الجريبر الجديدة...
        go(ser, pose[:5] + [g])
        # ...ونستنى شوية
        time.sleep(0.15)
    # آخر خطوة: نروح لقيمة GRIP بالظبط
    go(ser, pose[:5] + [GRIP])
    # نستنى SETTLE ثانية عشان المسك يستقر
    time.sleep(SETTLE)

# pick_cube: (الطريقة القديمة من غير IK) بتمسك المكعب: تنزل مستقيم وتمسك وترفع. pk = وضع المسك، up = الوضع المرفوع
def pick_cube(ser, pk, up=None):
    """Pick the cube. Comes down and goes back up along the taught 'up' pose."""
    # لو ما فيش وضع مرفوع متعلّم...
    if up is None:
        # ...نخمّنه بتحريك وضع المسك 20% ناحية البيت
        up = toward_home(pk + [OPEN], 0.2)[:5]
    # الذراع للبيت والجريبر مفتوح
    go(ser, HOME_OPEN)
    # نلف القاعدة لاتجاه المكعب (pk[0]) وباقي المفاصل في وضع البيت
    go(ser, [pk[0]] + HOME_OPEN[1:])
    # نقرّب (60%) من وضع الرفع (مسار طيران)
    go(ser, toward_home(up + [OPEN]))
    # نروح لوضع الرفع فوق المكعب
    go(ser, up + [OPEN])
    # ننزل مستقيم لوضع المسك في 5 خطوات
    slow(ser, up + [OPEN], pk + [OPEN], 5)       # straight down
    # نستنى نص ثانية عشان الذراع يهدى
    time.sleep(0.5)
    # نقفل الجريبر على المكعب
    grip(ser, pk)
    # نطلع مستقيم لفوق ماسكين المكعب
    slow(ser, pk + [GRIP], up + [GRIP], 5)       # straight up
    # نقرّب ناحية البيت
    go(ser, toward_home(up + [GRIP]))
    # نرجّع المفاصل (كتف..رسغ) للبيت والقاعدة على اتجاه المكعب والجريبر ماسك
    go(ser, [pk[0]] + HOME[1:5] + [GRIP])
    # ونروح للبيت كله وإحنا ماسكين المكعب
    go(ser, HOME_CARRY)
    # لو الفحص مفعّل...
    if CHECK_PICK:
        # ...نستنى 0.7 ثانية عشان الصورة تثبت...
        time.sleep(0.7)
        # ...نصوّر ونطلّع ماسكات اللون الأخضر والأحمر...
        g, r = masks(grab())
        # ...لو لسه فيه بكسلات خضرا كتير في مكان الـ pick...
        if cv2.countNonZero(box(g, PICK, PICK_R)) > GREEN_MIN:
            # ...يبقى المكعب لسه في مكانه والمسك فشل...
            print("Grip failed: the cube is still on spot 10")
            # ...نفتح الجريبر...
            go(ser, HOME_OPEN)
            # ...ونرجع البيت...
            go(ser, HOME)
            # ...ونرجّع False (فشل)
            return False
    # لو نجح نرجّع True
    return True

# put_cube: (الطريقة القديمة) بتحط المكعب اللي ماسكينه في خانة. dp = وضع النزول، up = الوضع المرفوع
def put_cube(ser, dp, up=None):
    # لو مفيش وضع مرفوع...
    if up is None:
        # ...نخمّنه
        up = toward_home(dp + [GRIP], 0.2)[:5]
    # نلف القاعدة ناحية الخانة وإحنا ماسكين المكعب
    go(ser, [dp[0]] + HOME[1:5] + [GRIP])
    # نقرّب لوضع الرفع (مسار طيران)
    go(ser, toward_home(up + [GRIP]))
    # نروح فوق الخانة
    go(ser, up + [GRIP])
    # ننزل مستقيم ماسكين المكعب
    slow(ser, up + [GRIP], dp + [GRIP], 5)       # straight down
    # نستنى شوية
    time.sleep(0.5)
    # نفتح الجريبر فيتسيب المكعب في الخانة
    go(ser, dp + [OPEN])
    # نستنى
    time.sleep(0.5)
    # نطلع مستقيم لفوق (والجريبر مفتوح)
    slow(ser, dp + [OPEN], up + [OPEN], 5)       # straight up
    # نبعد ناحية البيت
    go(ser, toward_home(up + [OPEN]))
    # نرجّع المفاصل للبيت
    go(ser, [dp[0]] + HOME_OPEN[1:])
    # البيت والجريبر مفتوح
    go(ser, HOME_OPEN)
    # البيت والجريبر مقفول
    go(ser, HOME)

# ik_check_all: (docstring: قبل ما الذراع يتحرك نهائياً نفحص إن كل الأماكن ممكن توصلها وفي الحدود الآمنة)
def ik_check_all():
    """Before the arm moves at all: every spot must be reachable, above the table and inside the safe servo ranges."""
    # ليستة المشاكل
    problems = []
    # نلف على pick والخانات التسعة...
    for key in ["pick"] + list(range(9)):
        # ...اسم المكان للعرض...
        name = "pick spot (10)" if key == "pick" else "cell %d" % (key + 1)
        # ...الإحداثيات زي ما هي مخزّنة...
        raw = arm_ik.spot_raw(IKCFG, key)
        # ...والإحداثيات بعد ضمان إن z مش تحت الترابيزة
        x, y, z = arm_ik.spot(IKCFG, key)
        # لو z اترفعت عن اللي في الملف...
        if z > raw[2] + 1e-6:
            # ...نطبع تنبيه إن الارتفاع اترفع عشان الأصابع ما تخبطش في الترابيزة
            print("Note: %s height raised from %.2f to %.2f cm (lower would press the fingers into the table)."
                  % (name, raw[2], z))
        # نجرب نحسب الحركة الرأسية للمكان ده...
        try:
            # ...أقصى رفع آمن...
            lift = arm_ik.safe_lift(IKCFG, x, y, z)
            # ...ومسار النزول في 6 خطوات (لو مش ممكن هيرمي IKError)
            arm_ik.vertical(IKCFG, x, y, z + lift, z, 6, include_start=True)
        # لو مش ممكن...
        except arm_ik.IKError as e:
            # ...نضيف المشكلة لليستة
            problems.append("  %s: %s" % (name, e))
    # لو فيه أي مشكلة...
    if problems:
        # ...نرمي خطأ فيه كل المشاكل واقتراح الحل (tune أو تغيير LIMITS)
        raise arm_ik.IKError("these spots cannot be reached safely:\n" + "\n".join(problems) +
                             "\nFix: python ik_setup.py tune <cell number>, or change LIMITS in ik_config.json.")

# ik_pick: بتمسك المكعب من خانة 10 باستخدام الـ IK (docstring: نزول مستقيم، مسك، رفع مستقيم)
def ik_pick(ser):
    """Pick the cube from the pick spot: straight down, grip, straight up."""
    # إحداثيات مكان الـ pick في الفراغ
    x, y, z = arm_ik.spot(IKCFG, "pick")
    # أقصى رفع آمن
    lift = arm_ik.safe_lift(IKCFG, x, y, z)
    # ليستة أوضاع النزول من فوق المكان لتحت (6 خطوات)، ومعاها نقطة البداية
    down = arm_ik.vertical(IKCFG, x, y, z + lift, z, 6, include_start=True)
    # above = الوضع اللي فوق المكان (أول نقطة)
    above = down[0]
    # down = باقي النقط (بدون أول نقطة)
    down = down[1:]
    # up = أوضاع الرفع من تحت لفوق
    up = arm_ik.vertical(IKCFG, x, y, z, z + lift, 6)
    # نبدأ من البيت (جريبر مفتوح)
    go(ser, HOME_OPEN)
    # نلف القاعدة لزاوية المكان (باقي المفاصل في البيت)
    go(ser, [above[0]] + HOME_OPEN[1:])
    # نروح فوق المكان
    go(ser, above + [OPEN])
    # ننزل نقطة نقطة...
    for p in down:
        # ...والجريبر مفتوح
        go(ser, p + [OPEN])
    # نستنى
    time.sleep(0.5)
    # نقفل الجريبر عند آخر نقطة (الأوطى)
    grip(ser, down[-1])
    # نطلع نقطة نقطة...
    for p in up:
        # ...وإحنا ماسكين المكعب
        go(ser, p + [GRIP])
    # نرجع بالتدريج من فوق المكان لوضع (القاعدة على اتجاه المكان، والباقي بيت) في 8 خطوات
    slow(ser, up[-1] + [GRIP], [above[0]] + HOME[1:5] + [GRIP], 8)
    # وبعدها للبيت وإحنا ماسكين (HOME_CARRY) في 8 خطوات
    slow(ser, [above[0]] + HOME[1:5] + [GRIP], HOME_CARRY, 8)
    # نفحص إن المسك نجح...
    if CHECK_PICK:
        # ...نستنى...
        time.sleep(0.7)
        # ...نصوّر ونطلّع الماسكات...
        g, r = masks(grab())
        # ...لو لسه فيه أخضر كتير في مكان الـ pick...
        if cv2.countNonZero(box(g, PICK, PICK_R)) > GREEN_MIN:
            # ...نطبع إن المسك فشل...
            print("Grip failed: the cube is still on spot 10")
            # ...نفتح الجريبر...
            go(ser, HOME_OPEN)
            # ...ونرجع البيت...
            go(ser, HOME)
            # ...ونرجع False
            return False
    # نجح → True
    return True

# ik_put: بتحط المكعب اللي ماسكينه في خانة key (0..8) باستخدام IK (docstring: نزول مستقيم، سيب المكعب، رفع مستقيم)
def ik_put(ser, key):
    """Put the held cube in a cell: straight down, release, straight up."""
    # إحداثيات الخانة
    x, y, z = arm_ik.spot(IKCFG, key)
    # أقصى رفع آمن
    lift = arm_ik.safe_lift(IKCFG, x, y, z)
    # أوضاع النزول (بما فيها نقطة فوق الخانة)
    down = arm_ik.vertical(IKCFG, x, y, z + lift, z, 6, include_start=True)
    # الوضع فوق الخانة
    above = down[0]
    # باقي نقط النزول
    down = down[1:]
    # أوضاع الرفع
    up = arm_ik.vertical(IKCFG, x, y, z, z + lift, 6)
    # من البيت (ماسك المكعب) نلف القاعدة لاتجاه الخانة بالتدريج (8 خطوات)
    slow(ser, HOME_CARRY, [above[0]] + HOME[1:5] + [GRIP], 8)
    # وبعدها نروح لفوق الخانة بالتدريج
    slow(ser, [above[0]] + HOME[1:5] + [GRIP], above + [GRIP], 8)
    # ننزل نقطة نقطة...
    for p in down:
        # ...وإحنا ماسكين المكعب
        go(ser, p + [GRIP])
    # نستنى
    time.sleep(0.5)
    # نفتح الجريبر فيسيب المكعب
    go(ser, down[-1] + [OPEN])
    # نستنى
    time.sleep(0.5)
    # نطلع نقطة نقطة...
    for p in up:
        # ...والجريبر مفتوح
        go(ser, p + [OPEN])
    # نرجّع للبيت بالتدريج (أول خطوة: ناحية البيت بالقاعدة على اتجاه الخانة)
    slow(ser, up[-1] + [OPEN], [above[0]] + HOME_OPEN[1:], 8)
    # وبعدين البيت المفتوح
    slow(ser, [above[0]] + HOME_OPEN[1:], HOME_OPEN, 8)
    # وآخر خطوة: نقفل الجريبر في البيت
    slow(ser, HOME_OPEN, HOME, 8)

# أزرار وضع التعليم: نفس فكرة ARM_KEYS في ik_setup.py. كل حرف → (رقم المفصل، اتجاه)
TEACH_KEYS = {"q": (0, 1), "a": (0, -1), "w": (1, 1), "s": (1, -1), "e": (2, 1),
              "d": (2, -1), "r": (3, 1), "f": (3, -1), "t": (4, 1), "g": (4, -1)}

# adjust: بتخلّيك تحرك الذراع بالأزرار لحد Enter (docstring: بترجّع الوضع (6 قيم) أو None لو اتخطّى)
def adjust(ser, cur, lift_test=False, allow_skip=False):
    """Move with keys until Enter. Returns the pose (6 values) or None if skipped."""
    # حجم الخطوة الأول 10 وحدات
    step = 10
    # لوب الأزرار
    while True:
        # اقرا زرار
        k = get_key()
        # لو Enter...
        if k in ("\r", "\n"):
            # ...خلصنا، نرجّع الوضع
            return cur
        # لو Ctrl+C...
        if k == "\x03":
            # ...نوقف
            raise KeyboardInterrupt
        # لو n والتخطي مسموح...
        if k == "n" and allow_skip:
            # ...نرجّع None (تخطي)
            return None
        # + بيكبّر الخطوة (لحد 50)
        if k == "+":
            # نزوّد 5 ونطبع ونكمل (continue = ارجع لأول اللوب)
            step = min(50, step + 5); print("step", step); continue
        # - بيصغّر الخطوة (لحد 1)
        if k == "-":
            # ننقّص 5 ونطبع ونكمل
            step = max(1, step - 5); print("step", step); continue
        # z = قفل الجريبر...
        if k == "z":
            # ...نقفل بالتدريج ونسجل قيمة الجريبر في الوضع
            grip(ser, cur); cur[5] = GRIP
            # نطبع ونكمل
            print("closed"); continue
        # x = فتح الجريبر...
        if k == "x":
            # ...نسجل القيمة ونبعت
            cur[5] = OPEN; go(ser, cur)
            # نطبع ونكمل
            print("open"); continue
        # l = اختبار رفع: بس لو في وضع الاختبار والجريبر مقفول على المكعب...
        if k == "l" and lift_test and cur[5] == GRIP:
            # ...نحسب وضع قريب (20% ناحية البيت)...
            near = toward_home(cur, 0.2)
            # ...نرفع المكعب شوية بالتدريج...
            slow(ser, cur, near, 4)
            # ...نستنى ثانية ونص عشان نشوف هل بيفضل ماسك...
            time.sleep(1.5)
            # ...وننزله مكانه تاني
            slow(ser, near, cur, 4)
            # نسأل: المكعب فضل ماسك؟ ونكمل
            print("did the cube stay in the gripper?"); continue
        # لو الزرار من أزرار التحريك...
        if k in TEACH_KEYS:
            # ...نجيب رقم المفصل واتجاهه...
            j, d = TEACH_KEYS[k]
            # ...نعدّل قيمته بخطوة...
            cur[j] += d * step
            # ...ونحصر كل القيم بين LOW و HIGH...
            cur = [min(HIGH, max(LOW, v)) for v in cur]
            # ...ونبعت الوضع الجديد...
            go(ser, cur)
            # ...ونطبعه
            print("pose", cur[:5])

# teach_pose: (docstring) تعلّم وضع النزول وبعدين وضع الرفع. بترجّع (down, up) أو None
def teach_pose(ser, start, label, lift_test=False, start_up=None):
    """Teach the DOWN pose, then the UP pose. Returns (down, up) or None."""
    # الوضع الابتدائي = أول 5 قيم من start + جريبر مفتوح
    cur = [int(v) for v in start[:5]] + [OPEN]
    # نقرّب الأول ناحية البيت (مسار آمن)
    go(ser, toward_home(cur))
    # وبعدين نروح للوضع الابتدائي
    go(ser, cur)
    # سطر فاضي
    print()
    # عنوان الخطوة 1 من 2: وضع النزول
    print("== " + label + " : step 1 of 2, DOWN pose ==")
    # شرح الأزرار: q/a قاعدة | w/s كتف | e/d كوع | r/f رسغ | t/g لف الرسغ
    print("q/a base | w/s shoulder | e/d elbow | r/f wrist | t/g wrist-rotate")
    # +/- خطوة | z قفل | x فتح | Enter حفظ | n تخطي
    print("+ / - = step size   z = close   x = open   Enter = save   n = skip")
    # لو في وضع اختبار الرفع...
    if lift_test:
        # ...نشرح زرار l
        print("l = lift test (lifts the closed cube a bit, waits, puts it back)")
    # نبدأ تعديل الوضع بالأزرار، والتخطي مسموح (True)
    down = adjust(ser, cur, lift_test, True)
    # لو اتخطّى...
    if down is None:
        # ...نرجّع None
        return None
    # نخلّي الجريبر مفتوح في وضع النزول المحفوظ
    down[5] = OPEN
    # نروح للوضع ده
    go(ser, down)
    # نجهّز وضع الرفع المبدئي: من start_up لو موجود، أو 20% ناحية البيت من وضع النزول
    up = ([int(v) for v in start_up[:5]] if start_up else toward_home(down, 0.2)[:5]) + [OPEN]
    # سطر فاضي
    print()
    # عنوان الخطوة 2 من 2: وضع الرفع
    print("== " + label + " : step 2 of 2, UP pose ==")
    # ارفع الجريبر لفوق بشكل مستقيم حوالين 4 سم من غير ما تلمس القاعدة (q/a)
    print("Lift the gripper STRAIGHT UP about 4 cm. Do not touch base (q/a).")
    # غالباً بتحرك w/s و e/d مع بعض
    print("Usually w/s and e/d together. Enter = save")
    # نروح لوضع الرفع المبدئي
    go(ser, up)
    # نعدّله بالأزرار (من غير تخطي)
    up = adjust(ser, up)
    # جريبر مفتوح
    up[5] = OPEN
    # نروح للوضع النهائي
    go(ser, up)
    # ونبعد ناحية البيت
    go(ser, toward_home(up))
    # نرجّع الوضعين (أول 5 قيم لكل واحد)
    return down[:5], up[:5]

# save_poses: بتحفظ الأوضاع المتعلّمة في xo_poses.json
def save_poses(data):
    # نكتب القاموس في الملف
    json.dump(data, open(POSES_FILE, "w"))

# LINES = الـ 8 خطوط الفوز في XO (3 صفوف + 3 أعمدة + قطرين). أرقام الخانات من 0 لـ 8
LINES = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]

# winner: بتشوف مين كسب في اللوحة b
def winner(b):
    # نلف على كل خط (ثلاث خانات a, c, d)...
    for a, c, d in LINES:
        # ...لو الخانة الأولى مش فاضية والتلاتة متساويين...
        if b[a] != " " and b[a] == b[c] == b[d]:
            # ...الكاسب هو X أو O
            return b[a]
    # لو مفيش خط كامل → مفيش كاسب لسه
    return None

# minimax: الخوارزمية بتاعة الذكاء الاصطناعي. بتجرّب كل الحركات الممكنة (حتى نهاية اللعبة) وتختار أحسنها بافتراض إن
# الخصم بيلعب أحسن لعب برضه. O (الذراع) عايز يكبّر النتيجة، X (إنت) عايز يصغّرها. depth = عمق الحركة
# (بنستخدمه عشان الذراع يفضّل الفوز الأسرع والهزيمة الأبطأ)
def minimax(b, turn, depth=0):
    # نشوف هل فيه كاسب دلوقتي
    w = winner(b)
    # لو الذراع كسب: النتيجة 10 − عمق (كل ما أسرع كل ما النتيجة أعلى)
    if w == "O": return 10 - depth      # faster win = better
    # لو إنت كسبت: النتيجة عمق − 10 (سالبة، وكل ما الهزيمة أبطأ كل ما أحسن للذراع)
    if w == "X": return depth - 10      # slower loss = better
    # لو مفيش خانة فاضية ومفيش كاسب: تعادل = 0
    if " " not in b: return 0
    # ليستة نتايج كل الحركات الممكنة
    scores = []
    # نلف على الخانات...
    for i in range(9):
        # ...لو فاضية...
        if b[i] == " ":
            # ...نجرّب نلعب فيها (turn = اللي دوره)...
            b[i] = turn
            # ...ونحسب النتيجة بشكل تكراري (recursion) بالدور التاني وعمق +1...
            scores.append(minimax(b, "X" if turn == "O" else "O", depth + 1))
            # ...ونرجّع الخانة فاضية (undo)
            b[i] = " "
    # لو دور O نرجّع أكبر نتيجة، ولو X نرجّع أصغر نتيجة
    return max(scores) if turn == "O" else min(scores)

# best_move: بتختار حركة الذراع (O)
def best_move(b):
    # الخانات الفاضية
    free = [i for i in range(9) if b[i] == " "]
    # ليستة (نتيجة، خانة)
    scored = []
    # لكل خانة فاضية...
    for i in free:
        # ...نلعب فيها كـ O...
        b[i] = "O"
        # ...ونحسب نتيجتها بـ minimax (الدور بعدها لـ X وعمق 1)...
        scored.append((minimax(b, "X", 1), i))
        # ...ونرجّعها فاضية
        b[i] = " "
    # أحسن نتيجة
    top = max(sc for sc, _ in scored)
    # كل الحركات اللي ليها أحسن نتيجة (ممكن أكتر من واحدة)
    best = [i for sc, i in scored if sc == top]
    # لو فيه أكتر من خانة فاضية ورقم عشوائي من 0..100 أقل من نسبة الغلط...
    if len(free) > 1 and random.random() * 100 < MISTAKE:
        # ...نجيب الحركات الأسوأ من الأحسن...
        worse = [i for sc, i in scored if sc < top]
        # ...لو فيه حركات أسوأ...
        if worse:
            # ...نختار واحدة منهم عشوائياً (غلطة 'بشرية')
            return random.choice(worse)   # a human-like mistake
    # غير كده نختار عشوائي من الحركات المثالية (عشان اللعب ما يبقاش دايماً بنفس الشكل)
    return random.choice(best)            # perfect move (random among equals)

# cap = فتح الكاميرا رقم 0. (ملاحظة: ده بيحصل أول ما الملف يتستورد، ومن غير ما تكون مشغّل اللعبة)
cap = cv2.VideoCapture(0)

# grab: بتلتقط صورة حديثة من الكاميرا
def grab():
    # نقرا 4 صور ونرميها (الكاميرا بتحتفظ بصور قديمة في بافر، فعاوزين أحدث واحدة)
    for _ in range(4):
        # قراءة صورة (من غير تخزين)
        cap.read()
    # نقرا الصورة الحقيقية
    ok, f = cap.read()
    # لو فشلت...
    if not ok:
        # ...نطبع...
        print("Camera is not working")
        # ...ونوقف
        sys.exit(1)
    # نرجّع الصورة
    return f

# masks: بتطلّع ماسك (صورة أبيض وأسود) للون الأخضر والأحمر. الأبيض = البكسلات اللي لونها كذا.
# بنقارن القنوات (RGB) ببعض بدل نطاق HSV ثابت، فالإضاءة العالية أو الظل ما يبوّظوش الاكتشاف
def masks(frame):
    # Colour test by channel difference instead of fixed HSV ranges, so a bright
    # light or a shadow does not push the cube out of range.
    # نفصل الصورة لـ 3 قنوات: أزرق (b) أخضر (g) أحمر (r). OpenCV ترتيبها BGR. astype(int16) عشان الطرح ما يطلعش أرقام سالبة غلط
    b, g, r = cv2.split(frame.astype(np.int16))
    # البكسل أحمر لو (الأحمر − أكبر من الأخضر والأزرق) أكبر من 45 والأحمر نفسه أكبر من 80 (مش غامق جداً)
    red = ((r - np.maximum(g, b)) > 45) & (r > 80)
    # البكسل أخضر لو (الأخضر − أكبر من الأحمر والأزرق) أكبر من 35 والأخضر أكبر من 60
    green = ((g - np.maximum(r, b)) > 35) & (g > 60)
    # k = مصفوفة 3×3 كلها 1 (النواة اللي هنستخدمها في الـ erode)
    k = np.ones((3, 3), np.uint8)
    # نحوّل الماسك الأحمر من True/False لـ 0/255 (أسود/أبيض)
    red = (red.astype(np.uint8)) * 255
    # نفس الحاجة للأخضر
    green = (green.astype(np.uint8)) * 255
    # نعمل erode (تآكل) للماسكين: بيشيل البكسلات المعزولة الصغيرة (ضوضاء). بنرجّع (green, red)
    return cv2.erode(green, k), cv2.erode(red, k)

# box: بتقص مستطيل من الماسك m حوالين النقطة c بنصف قطر r
def box(m, c, r):
    # نفك إحداثيات المركز
    x, y = c
    # نقص الجزء: من y−r لـ y+r (صفوف) ومن x−r لـ x+r (أعمدة). max(0, ...) عشان ما نخرجش برا الصورة بأرقام سالبة
    return m[max(0, y - r):y + r, max(0, x - r):x + r]

# KEY = كود آخر زرار اتدوس (255 = ولا زرار)
KEY = 255
# ser = اتصال الأردوينو (بيتملي بعدين تحت أو من xo_gui.py)
ser = None        # the serial connection (filled in below, or by xo_gui.py)

# pressed: بتقول هل الزرار الأخير هو واحد من الحروف المدخلة (صغير أو كبير)
def pressed(*chars):
    # ترجّع True لو KEY بيساوي كود أي حرف (بحالتيه lower و upper)
    return KEY in [ord(c) for ch in chars for c in (ch.lower(), ch.upper())]

# draw: بترسم الخانات والرسالة على الصورة وتعرضها في نافذة OpenCV وتقرا زرار
def draw(frame, board, msg):
    # هنعدّل المتغير العام KEY
    global KEY
    # لكل خانة...
    for i, c in enumerate(CELLS):
        # ...اللون: أحمر لو X، أخضر لو O، رمادي لو فاضية...
        col = (0, 0, 255) if board[i] == "X" else (0, 255, 0) if board[i] == "O" else (200, 200, 200)
        # ...نرسم مربع حواليها...
        cv2.rectangle(frame, (c[0] - R, c[1] - R), (c[0] + R, c[1] + R), col, 1)
        # ...ونكتب رقمها فوقه
        cv2.putText(frame, str(i + 1), (c[0] - R, c[1] - R - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1)
    # نرسم مربع أخضر حوالين مكان الـ pick
    cv2.rectangle(frame, (PICK[0] - PICK_R, PICK[1] - PICK_R), (PICK[0] + PICK_R, PICK[1] + PICK_R), (0, 255, 0), 1)
    # نكتب رسالة الحالة فوق الشمال بلون أصفر
    cv2.putText(frame, msg, (5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
    # نكتب تعليمات الأزرار تحت (q خروج | r إعادة آخر حركة)
    cv2.putText(frame, "q quit | r = arm repeats its last move", (5, frame.shape[0] - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    # نعرض الصورة في نافذة
    cv2.imshow("xo (q = quit)", frame)
    # نستنى 1 ملي ثانية لو اتدوس زرار ونخزّن كوده في KEY (& 0xFF بناخد آخر 8 بت)
    KEY = cv2.waitKey(1) & 0xFF
    # نرجّع True لو اتدوس q (خروج)
    return KEY == ord("q")

# wait_green_cube: بتستنى لحد ما مكعب أخضر يقف ثابت في مكان الـ pick وبترجّع مركزه (docstring)
def wait_green_cube(board, msg="put the green cube on spot 10", skip_key=None):
    """Wait until a green cube sits still on spot 10. Returns its center pixel."""
    # hist = تاريخ آخر مراكز المكعب (آخر 10 فريمات)
    hist = []
    # لوب بيشتغل لحد ما ييجي مكعب ثابت
    while True:
        # نصوّر
        f = grab()
        # نطلّع الماسكات
        g, r = masks(f)
        # نقص مربع الـ pick من ماسك الأخضر
        gb = box(g, PICK, PICK_R)
        # n = عدد البكسلات الخضرا في المربع
        n = cv2.countNonZero(gb)
        # pos = مركز المكعب (لسه مجهول)
        pos = None
        # لو فيه بكسلات خضرا كفاية (أكتر من 400)...
        if n > GREEN_MIN:
            # ...نحسب 'اللحظات' (moments) للشكل الأبيض...
            M = cv2.moments(gb)
            # ...(m00 = المساحة الكلية، لازم > 0 عشان نقسم عليها)...
            if M["m00"] > 0:
                # ...مركز الكتلة = m10/m00 (x) و m01/m00 (y) + إزاحة المربع (PICK − PICK_R) عشان نرجع لإحداثيات الصورة الكاملة
                pos = (int(M["m10"] / M["m00"]) + PICK[0] - PICK_R, int(M["m01"] / M["m00"]) + PICK[1] - PICK_R)
        # لو لقينا مركز...
        if pos:
            # ...نضيفه للتاريخ...
            hist.append(pos)
            # ...ونحتفظ بآخر 10 بس
            hist = hist[-10:]
        # لو مفيش مكعب...
        else:
            # ...نمسح التاريخ (لازم يبقى ثابت 10 فريمات متتالية)
            hist = []
        # نرسم النافذة، ولو اتدوس q...
        if draw(f, board, msg):
            # ...نخرج من البرنامج
            sys.exit(0)
        # لو فيه زرار تخطي (c أو s) واتدوس...
        if skip_key and pressed(skip_key):
            # ...نرجّع None (تخطي)
            return None
        # لو عندنا 10 قراءات متتالية...
        if len(hist) == 10:
            # ...نجمع إحداثيات x و y لكل قراءة...
            xs = [h[0] for h in hist]; ys = [h[1] for h in hist]
            # ...لو المكعب اتحرك أقل من 6 بيكسل في الاتجاهين (يعني ثابت)...
            if max(xs) - min(xs) < 6 and max(ys) - min(ys) < 6:
                # ...نرجّع متوسط المركز (المكعب جاهز للمسك)
                return (int(np.mean(xs)), int(np.mean(ys)))


# ---------------- the game ----------------
# SCORE = النتيجة التراكمية: إنت / الذراع / تعادل
SCORE = {"you": 0, "arm": 0, "draw": 0}
# هل نتأكد بالكاميرا إن المكعب وصل؟ (بيبقى False لو كتبت noverify)
VERIFY_DROP = "noverify" not in sys.argv[1:]
# أقصى عدد مرات إعادة تلقائية لو المكعب ما وصلش
MAX_REDO = 2        # how many times the arm retries by itself when the cube did not arrive

# cube_in_cell: بتتأكد إن المكعب الأخضر وصل فعلاً للخانة mv
def cube_in_cell(mv):
    # نستنى الصورة تثبت
    time.sleep(0.7)
    # نصوّر ونطلّع الماسكات
    g, r = masks(grab())
    # نرجّع True لو عدد البكسلات الخضرا في الخانة ≥ نص GREEN_MIN (200). // = قسمة صحيحة
    return cv2.countNonZero(box(g, CELLS[mv], R)) >= GREEN_MIN // 2

# arm_turn: دور الذراع: يمسك المكعب الأخضر من خانة 10 ويحطه في الخانة mv. بترجّع "ok" أو "skip" أو "fail"
def arm_turn(board, mv, redo=False):
    """Pick the green cube from spot 10 and put it in cell mv.
    Returns "ok", "skip" (the person said it is fine / cancelled) or "fail" (could not pick)."""
    # رسالة الحالة: لو redo: 'REDO...' وإلا 'حط المكعب الأخضر...'
    msg = "REDO: put the green cube on spot 10 (c = cancel)" if redo else "put the green cube on spot 10"
    # زرار التخطي: c لو redo (للإلغاء)، وإلا ولا واحد
    skip = "c" if redo else None
    # rounds = عدد مرات الإعادة التلقائية لحد دلوقتي
    rounds = 0
    # لوب كبير: يعيد كل حاجة لو المكعب ما وصلش
    while True:
        # picked = هل نجح المسك؟
        picked = False
        # نحاول لحد 3 مرات...
        for attempt in range(PICK_TRIES):
            # ...نستنى مكعب أخضر ثابت على الـ pick...
            pix = wait_green_cube(board, msg, skip)
            # ...لو المستخدم داس تخطي...
            if pix is None:
                # ...نرجّع skip
                return "skip"
            # pk = وضع المسك (للطريقة القديمة)
            pk = None
            # لو من غير IK...
            if not USE_IK:
                # ...نستخدم الوضع المتعلّم، أو نحسبه من الصورة بـ pose_for...
                pk = list(PICK_POSE) if PICK_POSE else pose_for(pix)
                # ...لو أي قيمة برا الحدود...
                if any(v < LOW or v > HIGH for v in pk):
                    # ...نطبع...
                    print("Pick pose outside safe limits", pk)
                    # ...ونرجّع fail
                    return "fail"
            # ننفذ المسك: بالـ IK لو شغال (ik_pick)، أو بالطريقة القديمة (pick_cube)، والنتيجة True/False...
            if ik_pick(ser) if USE_IK else pick_cube(ser, pk, PICK_UP if PICK_POSE else None):
                # ...لو نجح: نسجل...
                picked = True
                # ...ونخرج من لوب المحاولات
                break
            # لو فشل: نطبع رقم المحاولة ونقول رجّع المكعب على خانة 10
            print("Try %d failed. Put the cube back on spot 10." % (attempt + 1))
            # نغيّر رسالة الحالة
            msg = "grip failed: put the cube back on spot 10"
            # ونلغي زرار التخطي
            skip = None
        # لو ولا محاولة نجحت...
        if not picked:
            # ...نطبع...
            print("Could not pick the cube.")
            # ...ونرجّع fail
            return "fail"
        # بعد المسك: لو IK شغال...
        if USE_IK:
            # ...نحط المكعب في الخانة بالـ IK...
            ik_put(ser, mv)
        # ...وإلا...
        else:
            # ...بالطريقة القديمة (وضع النزول المتعلّم والرفع)
            put_cube(ser, POSES[mv], UPS.get(mv))
        # لو مش بنفحص النزول أو لقينا المكعب في الخانة...
        if not VERIFY_DROP or cube_in_cell(mv):
            # ...نرجّع ok
            return "ok"
        # غير كده: نزوّد عداد الإعادة
        rounds += 1
        # نطبع إننا مش شايفين المكعب في الخانة
        print("I do not see the green cube in cell", mv + 1)
        # لو عدّينا الحد الأقصى للإعادة...
        if rounds > MAX_REDO:
            # ...نطبع إننا استسلمنا (صلّحه بإيدك لو لزم)...
            print("I give up on this one. Fix the cube by hand if needed.")
            # ...ونكمل اللعبة
            return "ok"
        # نجهز رسالة: المكعب مش في الخانة، حطه على 10 تاني (s = تمام)
        msg = "no cube in cell %d: put it on spot 10 to retry (s = it is fine)" % (mv + 1)
        # ونفعّل زرار s للتخطي
        skip = "s"

# result_of: بترجّع نتيجة اللعبة لو خلصت
def result_of(board):
    # الكاسب
    w = winner(board)
    # لو X (إنت)...
    if w == "X":
        # ...نرجّع you
        return "you"
    # لو O (الذراع)...
    if w == "O":
        # ...نرجّع arm
        return "arm"
    # لو اللوحة اتملت من غير كاسب...
    if " " not in board:
        # ...تعادل
        return "draw"
    # لو اللعبة لسه شغالة نرجّع None
    return None

# opening_move: أول حركة للذراع لو بيبدأ
def opening_move():
    # 50% في النص (خانة 4 = المنتصف) وإلا ركن عشوائي (0، 2، 6، 8). دي افتتاحيات قوية في XO
    return 4 if random.random() < 0.5 else random.choice([0, 2, 6, 8])

# play_game: لعبة كاملة. بترجّع نتيجتها (you / arm / draw) أو stopped
def play_game(arm_first):
    # اللوحة فاضية: 9 مسافات
    board = [" "] * 9
    # آخر حركة للذراع (عشان زرار الإعادة)
    last_mv = None
    # لو الذراع يبدأ...
    if arm_first:
        # ...نختار أول حركة...
        mv = opening_move()
        # ...نطبع...
        print("The arm starts, in cell", mv + 1)
        # ...ننفذها، ولو فشل المسك...
        if arm_turn(board, mv) == "fail":
            # ...نوقف اللعبة
            return "stopped"
        # نسجل حركة الذراع في اللوحة
        board[mv] = "O"
        # ونحفظ آخر حركة
        last_mv = mv
    # last = مجموعة (set) الخانات الحمرا اللي شفناها في الفريم اللي قبل (فاضية في الأول)
    last = set()
    # changed = آخر مرة الخانات الحمرا اتغيرت (للانتظار 5 ثواني)
    changed = time.time()
    # اللوب الرئيسي: بيفضل يراقب لحد ما اللعبة تخلص
    while True:
        # نصوّر
        f = grab()
        # نطلّع الماسكات
        g, r = masks(f)
        # seen = الخانات اللي فيها مكعب أحمر الآن: خانة غير O وفيها بكسلات حمرا أكتر من RED_MIN (300)
        seen = set(i for i, c in enumerate(CELLS) if board[i] != "O" and cv2.countNonZero(box(r, c, R)) > RED_MIN)
        # لو مجموعة الحمرا اتغيرت عن الفريم اللي فات...
        if seen != last:
            # ...نحفظها...
            last = seen
            # ...ونصفّر عداد الانتظار
            changed = time.time()
        # known = الخانات اللي معروفة إنها X في اللوحة
        known = set(i for i in range(9) if board[i] == "X")
        # left = الوقت المتبقي (من 5 ثواني) لحد ما نقبل الحركة الجديدة
        left = WAIT_MOVE - (time.time() - changed)
        # رسالة الحالة: 'دورك' لو مفيش مكعب جديد، وإلا 'waiting Ns' (عداد تنازلي)
        msg = "your move (red cube)" if not (seen - known) else "waiting %.0fs" % max(0, left)
        # نرسم النافذة، ولو اتدوس q...
        if draw(f, board, msg):
            # ...نوقف
            return "stopped"
        # لو اتدوس r (إعادة آخر حركة) وفيه حركة سابقة للذراع...
        if pressed("r") and last_mv is not None:
            # ...نطبع...
            print("Redo: the arm repeats its move in cell", last_mv + 1)
            # ...نشيل حركة الذراع القديمة من اللوحة...
            board[last_mv] = " "
            # ...الذراع يعيد المسك والوضع في نفس الخانة، ولو فشل...
            if arm_turn(board, last_mv, redo=True) == "fail":
                # ...نوقف
                return "stopped"
            # نرجّع حركة الذراع على اللوحة
            board[last_mv] = "O"
            # لو اللعبة انتهت بالحركة دي...
            if result_of(board):
                # ...نرجّع النتيجة
                return result_of(board)
            # نصفّر الخانات المرئية...
            last = set()
            # ...وعداد الانتظار
            changed = time.time()
            # ونرجع لأول اللوب
            continue
        # new = المكعبات الجديدة = اللي شايفها ومش معروفة (فرق المجموعات)
        new = seen - known
        # لو فيه جديد وعدّى 5 ثواني من غير تغيير (يعني ثبّتّ إيدك)...
        if new and left <= 0:
            # ...لو مش بالظبط مكعب واحد جديد...
            if len(new) != 1:
                # ...نطبع إنك حطيت أكتر من مكعب، صلّح اللوحة...
                print("I see more than one new red cube, fix the board")
                # ...ونصفّر العداد...
                changed = time.time()
                # ...ونرجع لأول اللوب
                continue
            # نسجل حركتك: الخانة الوحيدة الجديدة = X
            board[list(new)[0]] = "X"
            # نطبع رقم الخانة (+1)
            print("You played", list(new)[0] + 1)
            # لو كسبت أو تعادلنا...
            if result_of(board):
                # ...نرجّع النتيجة
                return result_of(board)
            # الذراع يحسب أحسن رد (minimax)
            mv = best_move(board)
            # نطبع حركته
            print("Arm plays", mv + 1)
            # ننفذ الحركة (مسك ووضع)، ولو فشل المسك...
            if arm_turn(board, mv) == "fail":
                # ...نوقف
                return "stopped"
            # نسجل حركة الذراع
            board[mv] = "O"
            # ونحفظها (للإعادة)
            last_mv = mv
            # لو اللعبة انتهت...
            if result_of(board):
                # ...نرجّع النتيجة
                return result_of(board)
            # نصفّر الخانات المرئية (عشان الفريم اللي جاي يتحسب من جديد)...
            last = set()
            # ...وعداد الانتظار
            changed = time.time()

# ask_start: (وضع terminal) بتسأل مين يبدأ
def ask_start(default=None):
    # hint = تلميح 'Enter = ...' لو فيه افتراضي
    hint = "" if default is None else "   [Enter = %s]" % ("the arm" if default else "me")
    # نكرر لحد ما يجاوب صح
    while True:
        # السؤال: 1 أنا / 2 الذراع / 3 عشوائي
        s = input("Who starts?  1 = I start   2 = the arm starts   3 = random%s : " % hint).strip()
        # لو داس Enter وفيه افتراضي...
        if s == "" and default is not None:
            # ...نرجّعه
            return default
        # لو 1 أو 2...
        if s in ("1", "2"):
            # ...نرجّع True لو 2 (الذراع يبدأ)، False لو 1
            return s == "2"
        # لو 3...
        if s == "3":
            # ...عشوائي 50%
            return random.random() < 0.5
        # غير كده نطلب 1 أو 2 أو 3
        print("  type 1, 2 or 3")

# ask_level: بتسأل عن الصعوبة وبتغيّر MISTAKE
def ask_level():
    # هنعدّل المتغير العام MISTAKE
    global MISTAKE
    # السؤال: 1 سهل / 2 متوسط / 3 صعب / Enter = سيب الحالي
    s = input("Difficulty?  1 = easy   2 = medium   3 = hard   [Enter = keep %d%% mistakes] : " % MISTAKE).strip()
    # لو اختار...
    if s in ("1", "2", "3"):
        # ...نحوّل الرقم لاسم المستوى ونجيب نسبته
        MISTAKE = LEVELS[("easy", "medium", "hard")[int(s) - 1]]
    # نطبع النسبة النهائية
    print("Arm mistake chance: %d%%" % MISTAKE)

# show_message: بتعرض رسالة كبيرة على صورة الكاميرا لعدة ثواني (زي نتيجة اللعبة)
def show_message(text, secs=3):
    # وقت البداية
    t = time.time()
    # طول ما المدة لسه...
    while time.time() - t < secs:
        # ...نصوّر...
        f = grab()
        # ...نكتب الرسالة في نص الصورة بأصفر...
        cv2.putText(f, text, (20, f.shape[0] // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 3)
        # ...نعرضها...
        cv2.imshow("xo (q = quit)", f)
        # ...ونسمح للنافذة تتحدّث
        cv2.waitKey(1)

# Everything below only runs when you start this file directly.
# xo_gui.py imports this file and uses the functions above.
# الجزء ده بيشتغل بس لو شغّلنا الملف ده مباشرة (مش لو xo_gui.py استورده)
if __name__ == "__main__":
    # نلاقي بورت الأردوينو
    port = find_port()
    # نفتح الاتصال بسرعة 9600 (نفس سرعة كود الأردوينو)
    ser = serial.Serial(port, 9600, timeout=1)
    # نستنى الأردوينو يعمل restart ويجهز
    time.sleep(2.5)
    # وقت البداية
    t = time.time()
    # نستنى لحد 8 ثواني...
    while time.time() - t < 8:
        # ...لو الأردوينو بعت ready...
        if ser.readline().decode(errors="ignore").strip() == "ready":
            # ...نخرج من اللوب وكله تمام
            break
    # (else بتاعة while: بتتنفذ لو اللوب خلص من غير break يعني ready ما جاتش)
    else:
        # نطبع إن الأردوينو ما جاوبش...
        print("Never saw ready")
        # ...ونوقف
        sys.exit(1)

    # لو الـ IK شغال...
    if USE_IK:
        # ...نجرب...
        try:
            # ...نفحص كل الأماكن قبل أي حركة...
            ik_check_all()
        # ...لو فيه مكان مش ممكن...
        except arm_ik.IKError as e:
            # ...نطبع الخطأ...
            print("IK: a spot is not reachable:", e)
            # ...ونوقف
            sys.exit(1)

    # MODE = أول كلمة بعد اسم الملف (teachpick / teachcells / فاضية للعب)
    MODE = sys.argv[1] if len(sys.argv) > 1 else ""
    # لو الوضع تعليم...
    if MODE in ("teachpick", "teachcells"):
        # ONLY = رقم خانة واحدة نعيد تعليمها (None = كلهم)
        ONLY = None
        # نبص على باقي الكلمات...
        for a in sys.argv[2:]:
            # ...لو cell=رقم...
            if a.startswith("cell="):
                # ...نحوّل الرقم لفهرس (ننقّص 1 عشان الفهرس من 0)
                ONLY = int(a[5:]) - 1
        # نقول شيل إيدك من الذراع وادوس Enter للبدء
        print("Hands away from the arm. Press Enter to start, Ctrl+C to stop.")
        # نستنى Enter
        input()
        # كل حاجة جوه try عشان Ctrl+C
        try:
            # data = قاموس الأوضاع (الحالية) اللي هنعدّل عليها ونحفظها
            data = {"pick": PICK_POSE, "pick_up": PICK_UP,
                    "cells": dict(CELL_POSES), "cells_up": dict(CELL_UP)}
            # الذراع للبيت
            go(ser, HOME)
            # وافتح الجريبر
            go(ser, HOME_OPEN)
            # لو تعليم المسك...
            if MODE == "teachpick":
                # ...نقول حط المكعب الأخضر على خانة 10 بالظبط في مكانه الدايم...
                print("Put the green cube on spot 10 EXACTLY where it will always go.")
                # ...الجريبر مفتوح حوالين المكعب في نص الارتفاع...
                print("Open gripper around the cube, centered, at the cube's height.")
                # ...وبعدين z يقفل، l اختبار رفع، x يفتح، Enter حفظ
                print("Then press z. If it holds, press l to test the lift, x, Enter.")
                # نبدأ من الوضع المتعلّم لو موجود، أو من تخمين المعايرة، أو من البيت
                start = PICK_POSE or (pose_for(PICK) if PTS else HOME[:5])
                # نبدأ التعليم (النزول ثم الرفع)
                r = teach_pose(ser, start, "PICK (spot 10)", lift_test=True, start_up=PICK_UP)
                # لو التعليم خلص (ما اتخطاش)...
                if r:
                    # ...نخزّن وضعي المسك والرفع...
                    data["pick"], data["pick_up"] = r
                    # ...ونحفظهم في الملف...
                    save_poses(data)
                    # ...ونطبع
                    print("Saved pick pose:", r)
            # لو تعليم الخانات...
            else:
                # ...نشرح: افتح الجريبر في نص الخانة عند ارتفاع الترابيزة...
                print("For each cell: open gripper centered on the cell, at table height")
                # ...(المكان اللي المكعب هيتحط فيه)...
                print("(where the cube should sit when released).")
                # ...ومعلومة: خلّي الرسغ ولفّه ثابتين في كل الخانات
                print("TIP: keep wrist (r/f) and wrist-rotate (t/g) the same in all cells.")
                # ترتيب الخانات: واحدة بس لو cell= أو كل التسعة
                order = [ONLY] if ONLY is not None else range(9)
                # prev = آخر وضع (نبدأ منه الخانة اللي بعدها، عشان تبقى قريبة منه)
                prev = PICK_POSE
                # لكل خانة...
                for i in order:
                    # ...نبدأ من وضعها المتعلّم، أو prev، أو تخمين المعايرة، أو البيت...
                    start = data["cells"].get(str(i)) or prev or (pose_for(CELLS[i]) if PTS else HOME[:5])
                    # ...ونعلّمها (نزول ورفع)...
                    r = teach_pose(ser, start, "CELL %d" % (i + 1), start_up=data["cells_up"].get(str(i)))
                    # ...لو ما اتخطتش...
                    if r:
                        # ...نخزّن النزول والرفع...
                        data["cells"][str(i)], data["cells_up"][str(i)] = r
                        # ...ونحفظ...
                        save_poses(data)
                        # ...ونطبع...
                        print("Saved cell", i + 1, r)
                        # ...ونخلّي وضع النزول هو prev للخانة الجاية
                        prev = r[0]
            # بعد التعليم: البيت (مفتوح)...
            go(ser, HOME_OPEN)
            # ...وبعدين مقفول
            go(ser, HOME)
        # لو Ctrl+C...
        except KeyboardInterrupt:
            # ...نطبع ونقول اقطع الكهربا
            print("Stopped. Cut the power.")
        # نحرر الكاميرا
        cap.release()
        # ونخرج (التعليم خلص)
        sys.exit(0)

    # وضع اللعب: نفس التنبيه
    print("Hands away from the arm. Press Enter to start, Ctrl+C to stop.")
    # نستنى Enter
    input()
    # نبدأ الـ try عشان Ctrl+C
    try:
        # نسأل عن الصعوبة
        ask_level()
        # نسأل مين يبدأ
        arm_first = ask_start()
        # الذراع للبيت
        go(ser, HOME)
        # لوب الألعاب المتتالية
        while True:
            # نلعب لعبة كاملة
            result = play_game(arm_first)
            # لو اتوقفت (q أو فشل مسك)...
            if result == "stopped":
                # ...نخرج من لوب الألعاب
                break
            # نزوّد عداد النتيجة
            SCORE[result] += 1
            # نص النتيجة: YOU WIN / THE ARM WINS / DRAW
            text = {"you": "YOU WIN", "arm": "THE ARM WINS", "draw": "DRAW"}[result]
            # نطبع النتيجة والنقاط
            print("\n%s      score: you %d | arm %d | draws %d" % (text, SCORE["you"], SCORE["arm"], SCORE["draw"]))
            # نعرض النتيجة على الصورة 3 ثواني
            show_message(text)
            # نسأل: نلعب تاني؟ لو كتب n...
            if input("Play again? (y/n) [y]: ").strip().lower().startswith("n"):
                # ...نخرج
                break
            # نقول شيل كل المكعبات من اللوحة
            print("Take ALL the cubes off the board. I will ask for the green cube when I need it.")
            # نستنى Enter
            input("Press Enter when the board is empty...")
            # نسأل مين يبدأ، والافتراضي هو العكس (التبادل)
            arm_first = ask_start(default=not arm_first)
    # لو Ctrl+C...
    except KeyboardInterrupt:
        # ...نطبع ونقول اقطع الكهربا
        print("Stopped. Cut the power.")
    # نحرر الكاميرا
    cap.release()
    # ونقفل نوافذ OpenCV
    cv2.destroyAllWindows()
