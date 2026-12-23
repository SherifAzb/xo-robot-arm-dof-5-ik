# =====================================================================
# ملف: ik_setup.py  (الإعداد والمعايرة الدقيقة للـ IK)
# ده الملف اللي بنشغله مرة واحدة في الأول عشان نعلّم الكمبيوتر "الأرقام اللي بتتبعت للسيرفوهات بتساوي كام درجة حقيقية".
# من غير المعايرة دي الـ IK ما يعرفش يحوّل (x,y,z) لقيم سيرفو.
#
# بيتشغل بطرق:
#   python ik_setup.py            ← الإعداد الكامل (قياسات + 3-4 أوضاع مرجعية + مكان اللوحة)
#   python ik_setup.py tune       ← ضبط دقيق لكل مكان (pick بعدين الخانات 1..9)
#   python ik_setup.py tune 5     ← ضبط الخانة 5 بس
#   python ik_setup.py tune pick  ← ضبط مكان الـ pick بس
# =====================================================================
"""Setup and fine-tuning for inverse kinematics.

  python ik_setup.py            full setup (measurements + 3 reference poses + board positions)
  python ik_setup.py tune       fine-tune every spot (pick, then cells 1..9)
  python ik_setup.py tune 5     fine-tune only cell 5
  python ik_setup.py tune pick  fine-tune only the pick spot
"""
# المكتبات: sys (الـ arguments)، time (وقت)، json (حفظ/قراءة ملفات)، os (فحص وجود ملف)
import sys, time, json, os
# بنستورد كل حاجة (*) من ملف arm_ik.py (الدوال والثوابت: connect, go, HOME.. LOW, HIGH, IKError, load_cfg...)
# عشان نستخدمها هنا على طول من غير ما نكتب arm_ik. قدامها كل مرة
from arm_ik import *

# ملف مؤقت بنحفظ فيه الأوضاع المرجعية اللي خلصناها، عشان لو الإعداد وقف في النص نكمل من مكاننا
PROGRESS = "ik_progress.json"

# قيم الجريبر: مقفول = 410 (مقفول على فاضي/مكعب خفيف)، مفتوح = 470
CLOSED, OPEN = 410, 470
# HOME = وضع البيت: 5 قيم للمفاصل + قيمة الجريبر (مقفول). ده الوضع اللي الذراع بيرجعله ويبدأ منه
HOME = [325, 285, 425, 400, 210, CLOSED]
# نفس البيت بس والجريبر مفتوح (نفصل أول 5 قيم بـ [:5] ونضيف OPEN)
HOME_OPEN = HOME[:5] + [OPEN]
# خريطة الأزرار للمفاصل: كل حرف → (رقم المفصل، الاتجاه +1 أو -1)
# q/a = القاعدة (0) | w/s = الكتف (1) | e/d = الكوع (2) | r/f = لف الجريبر على جنب (3) | t/g = رسغ فوق/تحت (4)
ARM_KEYS = {"q": (0, 1), "a": (0, -1), "w": (1, 1), "s": (1, -1), "e": (2, 1),
            "d": (2, -1), "r": (3, 1), "f": (3, -1), "t": (4, 1), "g": (4, -1)}


# ask_float: بتسأل المستخدم عن رقم عشري وبترجّعه. لو داس Enter من غير ما يكتب حاجة بتاخد القيمة الافتراضية
def ask_float(label, default):
    # لوب لا نهائي: بيفضل يسأل لحد ما ييجي رقم صالح
    while True:
        # نطبع السؤال مع القيمة الافتراضية بين [ ] وناخد اللي كتبه المستخدم ونشيل المسافات الزيادة (strip)
        s = input("%s [%s]: " % (label, default)).strip()
        # لو ما كتبش حاجة (نص فاضي)...
        if not s:
            # ...نرجّع الافتراضي كرقم عشري
            return float(default)
        # غير كده نجرب نحوّل اللي كتبه لرقم...
        try:
            # ...لو نجح نرجّعه
            return float(s)
        # لو اللي كتبه مش رقم (مثلاً حروف) float بترمي ValueError...
        except ValueError:
            # ...نقوله يكتب رقم ونلف اللوب تاني
            print("  type a number")


# ask_xy: بتسأل عن إحداثيين x,y بالسم مفصولين بفاصلة (زي 20,-6)
def ask_xy(label, default=None):
    # لوب لحد ما ييجي إدخال صح
    while True:
        # السؤال: لو فيه قيمة افتراضية بنعرضها بين [ ]
        s = input("%s (x,y in cm)%s: " % (label, " [%s]" % default if default else "")).strip()
        # لو ما كتبش حاجة وفيه افتراضي...
        if not s and default:
            # ...نستخدم الافتراضي
            s = default
        # نجرب نفكّه...
        try:
            # نشيل المسافات، نقسم النص عند الفاصلة (split) فيطلع جزئين، ونحول كل واحد لرقم float
            x, y = [float(v) for v in s.replace(" ", "").split(",")]
            # نرجّعهم كليستة [x, y]
            return [x, y]
        # لو الصيغة غلط (مش رقمين)...
        except ValueError:
            # ...نطلب إدخال تاني بالصيغة الصح
            print("  type two numbers like 20,-6")


# ask_choice: بتسأل سؤال وإجابته لازم تكون واحدة من اختيارات محددة (مثلاً y/n)
def ask_choice(label, options):
    # لوب لحد ما يختار اختيار صح
    while True:
        # نعرض الاختيارات بينهم / ونحوّل اللي كتبه لحروف صغيرة (lower) عشان Y و y يبقوا نفس الحاجة
        v = input("%s (%s): " % (label, " / ".join(options))).strip().lower()
        # لو اختياره موجود بين الاختيارات المتاحة...
        if v in options:
            # ...نرجّعه
            return v
        # غير كده نقوله الاختيارات المسموحة ونعيد السؤال
        print("  type one of:", ", ".join(options))


# أسماء أركان اللوحة الأربعة. far = بعيد عنك (ناحية الكاميرا/اللوحة)، near = قريب منك
CORNERS = ["far-left", "far-right", "near-left", "near-right"]


# corner_signs: بتحول اسم الركن لعلامتين (+1/-1): الأولى للبعد (x)، والتانية لليمين/الشمال (y)
def corner_signs(name):
    # نقسم الاسم عند الشرطة: مثلاً far-left → a='far' و b='left'
    a, b = name.split("-")
    # far → +1 (x أكبر = قدّام أكتر) و near → -1.  left → +1 (y موجب = شمال) و right → -1
    return (1 if a == "far" else -1, 1 if b == "left" else -1)


# layout_report: بتطبع جدول بأماكن كل خانة (x,y)، والمسافة من القاعدة، وإيه ميل الجريبر عندها
def layout_report(cfg):
    # عناوين الجدول
    print("  spot       x(fwd)  y(left)  distance   gripper")
    # نلف على pick وبعدين الخانات من 0 لـ 8
    for key in ["pick"] + list(range(9)):
        # نجيب مكان النقطة (x,y,z)
        x, y, z = spot(cfg, key)
        # نجرب نحسب ميل الجريبر لو المكان ممكن...
        try:
            # الميل = pitch + 90 (لأن -90 معناها رأسي، فالـ 0 هنا = رأسي تماماً)
            tilt = spot_pitch(cfg, x, y, z) + 90
            # نكتب ملاحظة بالكلام: لو الميل أقل من درجة يبقى رأسي لتحت، لو موجب يبقى مايل لقدّام، لو سالب مايل لورا
            note = ("straight down" if abs(tilt) < 1 else
                    "tilted forward %d deg" % round(tilt) if tilt > 0 else "tilted back %d deg" % round(-tilt))
            # لو z المخزّن أقل من z الفعلي (يعني الكود رفعه عشان ما يخبطش في الترابيزة)...
            if spot_raw(cfg, key)[2] < z - 1e-6:
                # ...نضيف تنبيه بده
                note += "  (height raised to %.1f: lower = fingers in the table)" % z
        # لو المكان مش ممكن الوصول ليه...
        except IKError as e:
            # ...نكتب إنه مش ممكن بأمان
            note = "CANNOT REACH SAFELY"
        # اسم العرض: pick بيتعرض كـ pick(10)، والخانة بنضيفلها 1 عشان العرض من 1 لـ 9
        name = "pick(10)" if key == "pick" else "cell %d" % (key + 1)
        # نطبع سطر الجدول: الاسم، x، y، المسافة من القاعدة (فيثاغورث)، والملاحظة
        print("  %-9s %6.1f %8.1f %9.1f   %s" % (name, x, y, (x * x + y * y) ** 0.5, note))


# capture: بتخلّيك تحرك السيرفوهات بالكيبورد لحد ما الذراع يبقى شبه الشكل المطلوب، وبعدين Enter وبترجّع القيم
def capture(ser, start, title, lines):
    """Move the joints with keys until the arm looks like the described pose."""
    # cur = الوضع الحالي (أول 5 قيم من start)
    cur = [int(v) for v in start[:5]]
    # نطبع عنوان الشكل المطلوب
    print("\n== " + title + " ==")
    # نطبع شرح الشكل سطر سطر
    for l in lines:
        # (مسافتين قبل كل سطر عشان الشكل)
        print("  " + l)
    # نطبع شرح الأزرار
    print("  keys: q/a base | w/s shoulder | e/d elbow | t/g gripper UP/DOWN | r/f gripper sideways | + / - step | Enter = DONE")
    # تنبيه: لو زرار حرّك المفصل عكس المتوقع دوس العكس، ودوس - لخطوات أصغر
    print("  If a key moves the joint the wrong way, press the opposite key. Press - for smaller steps near the end.")
    # حجم الخطوة الابتدائي = 25 وحدة سيرفو
    step = 25
    # نحرك الذراع للوضع الابتدائي والجريبر مفتوح
    go(ser, cur + [OPEN])
    # لوب الأزرار: بيفضل شغال لحد Enter
    while True:
        # نقرا زرار واحد من الكيبورد
        k = get_key()
        # لو Enter (\r أو \n)...
        if k in ("\r", "\n"):
            # ...خلصنا، نرجّع القيم الحالية
            return cur
        # الكود \x03 = Ctrl+C...
        if k == "\x03":
            # ...نرمي الاستثناء ده عشان البرنامج يوقف بأمان
            raise KeyboardInterrupt
        # زرار + بيكبّر الخطوة (لحد 50)
        if k == "+":
            # نزوّد 5 بس ما نعديش 50، ونطبع الخطوة الجديدة، وcontinue يرجّعنا لأول اللوب
            step = min(50, step + 5); print("step", step); continue
        # زرار - بيصغّر الخطوة (لحد 1)
        if k == "-":
            # ننقّص 5 بس ما ننزلش عن 1
            step = max(1, step - 5); print("step", step); continue
        # لو الزرار من أزرار تحريك المفاصل...
        if k in ARM_KEYS:
            # نجيب رقم المفصل j واتجاهه d (+1/-1)
            j, d = ARM_KEYS[k]
            # نعدّل قيمة المفصل بخطوة (d × step) ونقصها بين LOW و HIGH للأمان
            cur[j] = min(HIGH, max(LOW, cur[j] + d * step))
            # نبعت الوضع الجديد للذراع
            go(ser, cur + [OPEN])
            # نطبع القيم الحالية عشان تعرف توصل لرقم معين
            print("values", cur[:5])


# build_servo: من الأشكال الأربعة (A,B,C,D) نبني جدول التحويل [قيمة سيرفو، زاوية، قيمة سيرفو، زاوية] لكل مفصل
def build_servo(A, B, C, D):
    """A = arm straight up, B = L shape, C = arm leaning 45 deg forward, D = L shape turned 45 deg left."""
    # avg = دالة صغيرة بتحسب المتوسط (lambda = دالة من سطر واحد) عشان نقلل خطأ القياس بالمتوسط بين أشكال شكلها مكافئ لنفس الزاوية
    avg = lambda *v: sum(v) / float(len(v))
    # m = القاموس اللي هيتبني
    m = {
        # القاعدة: الصفر درجة = متوسط قيم A,B,C (كلهم القاعدة بتبص على نفس الاتجاه)، و45 درجة = قيمة D (الشكل اللي القاعدة لافة فيه 45° شمال)
        "base": [avg(A[0], B[0], C[0]), 0, D[0], 45],
        # الكتف: 90 درجة (واقف رأسي) = متوسط A,B,D، و45 درجة (مايل 45°) = قيمة C
        "shoulder": [avg(A[1], B[1], D[1]), 90, C[1], 45],
        # الكوع: 0 درجة (الساعد مكمل الذراع) = متوسط A,C، و90 درجة (حرف L) = متوسط B,D
        "elbow": [avg(A[2], C[2]), 0, avg(B[2], D[2]), 90],
        # الرسغ: نفس فكرة الكوع (0 في A,C و90 في B,D)
        "wrist": [avg(A[4], C[4]), 0, avg(B[4], D[4]), 90],
    # نهاية القاموس
    }
    # لو قيمتين مرجعيتين قريبين أوي من بعض، نقول المستخدم يعيد أنهي شكل
    redo = {"base": "D", "shoulder": "C", "elbow": "B", "wrist": "B"}
    # نفحص كل مفصل (الاسم + النقطتين)...
    for name, (v0, a0, v1, a1) in m.items():
        # لو الفرق بين قيمتين أقل من 10 (يعني ما اتحركش كفاية، هيطلع ميل غير دقيق)...
        if abs(v1 - v0) < 10:
            # ...نرمي خطأ يقول أي مفصل ومحتاج إعادة أنهي شكل
            raise ValueError("%s: the two reference values are too close (%.0f and %.0f). "
                             "Do shape %s again and move that joint more." % (name, v0, v1, redo[name]))
    # نرجّع الجدول
    return m


# scale_report: السيرفوهات من نفس النوع المفروض تلف تقريباً نفس العدد من الوحدات لكل درجة. بنطبع المقياس ده ونحذّر لو فرق كبير
def scale_report(m):
    """Servos of the same kind should turn about the same number of counts per degree."""
    # sc = عدد الوحدات لكل درجة لكل مفصل ماعدا القاعدة: (فرق القيم ÷ فرق الزوايا) بالقيمة المطلقة
    sc = {k: abs((v[2] - v[0]) / (v[3] - v[1])) for k, v in m.items() if k != "base"}
    # نطبع المقياس لكل مفصل، وبعدين مقياس القاعدة لوحدها
    print("Counts per degree: " + ", ".join("%s %.2f" % (k, v) for k, v in sc.items()) + "  (base %.2f)"
          % abs((m["base"][2] - m["base"][0]) / (m["base"][3] - m["base"][1])))
    # أقل وأعلى مقياس بين الكتف والكوع والرسغ
    lo, hi = min(sc.values()), max(sc.values())
    # لو الأعلى أكبر من 1.3 ضعف الأقل (يعني فرق كبير)...
    if hi > 1.3 * lo:
        # ...نحذّر إن واحد من الأشكال غالباً مش مظبوط بالزاوية اللي في الصورة
        print("Note: these differ a lot. One shape was probably not exactly the angle in the picture.")
        # ...ونقول إنك تقدر تكمل لأن tune هيصلح الباقي
        print("      It is OK to continue, 'tune' will fix the rest. Or run setup again and redo that shape.")


# setup: الإعداد الكامل. فيه 3 أجزاء: (1) قياسات الذراع (2) مكان اللوحة (3) الأشكال المرجعية الأربعة
def setup(cfg):
    # عنوان البرنامج
    print("== Inverse kinematics setup ==")
    # الجزء 1: القياسات. Enter يقبل القيمة اللي ظاهرة (هي قياساتك اللي اتحفظت قبل كده)
    print("Part 1: the arm measurements. Press Enter to accept each number (they are already your measurements).")
    # ارتفاع محور الكتف عن الترابيزة
    cfg["H"] = ask_float("Height of the SHOULDER pivot above the table, cm (checked again later)", cfg["H"])
    # طول الذراع العلوي
    cfg["L1"] = ask_float("Shoulder pivot -> elbow pivot, cm", cfg["L1"])
    # طول الساعد
    cfg["L2"] = ask_float("Elbow pivot -> wrist pivot, cm", cfg["L2"])
    # المسافة من الرسغ لنقطة المسك
    cfg["L3"] = ask_float("Wrist pivot -> grip point (middle of the finger pads), cm", cfg["L3"])
    # ارتفاع مركز المكعب عن الترابيزة
    cfg["Z_GRIP"] = ask_float("Height of the cube's center above the table, cm", cfg["Z_GRIP"])
    # أقل وأقصى مسافة أفقية الذراع يوصلها عند ارتفاع المكعب
    lo1, hi1 = reach_range(cfg, cfg["Z_GRIP"])
    # نفس الحاجة عند ارتفاع الرفع (z + LIFT)، وده الأضيق لأن الذراع بيفرد أقل كلما طلع
    lo2, hi2 = reach_range(cfg, cfg["Z_GRIP"] + cfg["LIFT"])
    # نطبع المديين، وننبّه: خلّي كل الأماكن جوه المدى الأضيق
    print("\nThe arm can reach from %.0f to %.0f cm from the base axis at cube height," % (lo1, hi1))
    print("and from %.0f to %.0f cm at the lift height. Keep every spot inside the smaller range." % (lo2, hi2))
    # keep = هل هنستخدم أماكن اللوحة المحفوظة؟ في الأول لأ
    keep = False
    # لو فيه أماكن لوحة محفوظة في ik_config.json...
    if has_layout(cfg):
        # ...نعرضها
        print("\nPart 2: the board positions found in ik_config.json (x = forward, y = left, in cm from the base center):")
        # ...في جدول
        layout_report(cfg)
        # ...ونسأل: نستخدمها؟ (y/n)، keep = True لو y
        keep = ask_choice("Use these board positions?", ("y", "n")) == "y"
    # لو مش هنستخدم المحفوظ (أو مفيش) نسأل عن اللوحة من الأول...
    if not keep:
        # ...نمسح الأماكن المضبوطة يدوياً القديمة
        cfg["spots"] = {}
        # نطبع تعليمات: قف ورا الذراع وبُص ناحية اللوحة
        print("\nPart 2: where the board is. Stand BEHIND the arm, looking toward the board.")
        # far = بعيد عنك، near = قريب منك
        print("  'far' = away from you, 'near' = close to you.")
        # D = المسافة من مركز القاعدة لمركز الخانة الوسطى (خانة 5)
        D = ask_float("Distance from the CENTER of the base to the center of the board's middle cell (cell 5), cm", 15)
        # P = المسافة بين مراكز خانتين متجاورتين (حجم الخانة)
        P = ask_float("Distance between the centers of two neighbouring cells, cm", 5)
        # n1 = أي ركن من اللوحة فيه خانة 1 (فوق شمال في صورة الكاميرا)
        n1 = ask_choice("At which corner of the board is cell 1 (top-left in the camera picture)", CORNERS)
        # لوب لحد ما يختار ركن صح للخانة 3
        while True:
            # n3 = أي ركن فيه خانة 3 (فوق يمين في صورة الكاميرا)
            n3 = ask_choice("At which corner is cell 3 (top-right in the camera picture)", CORNERS)
            # نحوّل الركنين لعلامات +1/-1
            s1, s3 = corner_signs(n1), corner_signs(n3)
            # الركنين لازم يكونوا متجاورين (علامة واحدة بس مختلفة)، يعني على نفس الضلع
            if sum(1 for u, v in zip(s1, s3) if u != v) == 1:
                # تمام → نخرج من اللوب
                break
            # غلط → نقوله يختار ركن متجاور ونكرر السؤال
            print("  cells 1 and 3 must be on neighbouring corners (the same side of the board)")
        # خانة 7 هي الركن التالت: لو خانة 3 على نفس الصف (غيّرت y بس) تبقى 7 في الاتجاه المعاكس لـ x،
        # وإلا (3 غيّرت x بس) تبقى 7 في الاتجاه المعاكس لـ y
        s7 = (-s1[0], s1[1]) if s3 == (s1[0], -s1[1]) else (s1[0], -s1[1])
        # xy: دالة بتحول علامات (+1/-1) لإحداثيات الركن: x = D ± P  وy = ± P (لأن مركز الخانة الوسطى على (D, 0))
        xy = lambda sg: [D + sg[0] * P, sg[1] * P]
        # إحداثيات مكان الـ pick (المكعب الأخضر): قدّام كام وشمال كام (سالب = يمين)
        pk = ask_xy("PICK spot: forward distance, then left distance from the base center (negative = right)")
        # نحفظ الأركان الثلاثة (c1,c3,c7) ومكان الـ pick في الإعدادات. الباقي بيتحسب بالـ interpolation
        cfg["corners"] = {"c1": xy(s1), "c3": xy(s3), "c7": xy(s7), "pick": pk}
        # نفحص كل ركن ومكان الـ pick...
        for k in ("c1", "c3", "c7", "pick"):
            # r = المسافة من القاعدة (فيثاغورث)
            r = (cfg["corners"][k][0] ** 2 + cfg["corners"][k][1] ** 2) ** 0.5
            # لو المسافة برا المدى الأضيق (lo2..hi2) نحط تحذير OUT OF REACH
            flag = "" if lo2 <= r <= hi2 else "   <-- OUT OF REACH, move the board or the pick spot"
            # نطبع المسافة والتحذير لو فيه
            print("  %s is %.1f cm from the base center%s" % (k, r, flag))
        # نعرض جدول الأماكن الجديدة
        layout_report(cfg)

    # shapes = الأشكال المرجعية (A,B,C,D) اللي خلصناها، فاضية في الأول
    shapes = {}
    # لو فيه ملف تقدم من تشغيل سابق...
    if os.path.exists(PROGRESS):
        # نحاول نقراه...
        try:
            # ...ونحوله لقاموس
            prog = json.load(open(PROGRESS))
        # لو الملف بايظ...
        except Exception:
            # ...نعتبره فاضي
            prog = {}
        # have = الأشكال اللي اتحفظت فعلاً بين A و B و C و D
        have = [k for k in "ABCD" if k in prog]
        # لو فيه أشكال محفوظة...
        if have:
            # ...نقول للمستخدم أنهي أشكال لقيناها
            print("\nFound shapes saved from an earlier run: %s" % ", ".join(have))
            # ...ونسأل: نكمل بيهم ونعمل الناقصين بس؟
            if ask_choice("Keep them and only do the missing ones?", ("y", "n")) == "y":
                # لو آه: نرجّع الأشكال المحفوظة من الملف
                shapes = {k: prog[k] for k in have}
                # ولو فيه ارتفاع كتف محفوظ...
                if "H" in prog:
                    # ...نستخدمه
                    cfg["H"] = prog["H"]
                # نسأل لو عايز يعيد شكل معين (يكتب الحرف) أو Enter لو لأ
                redo = input("Do any of them again? Type the letters (for example C), or just press Enter for none: ").strip().upper()
                # لكل حرف كتبه...
                for k in redo:
                    # ...نمسح الشكل ده من المحفوظ عشان يتعمل تاني (pop بـ None الافتراضي عشان ما يضربش خطأ لو مش موجود)
                    shapes.pop(k, None)

    # remember: دالة جوه دالة، بتحفظ التقدم في الملف بعد كل شكل
    def remember():
        # نحفظ الأشكال + الارتفاع H في ملف PROGRESS
        json.dump(dict(shapes, H=cfg["H"]), open(PROGRESS, "w"))

    # الجزء 3: الأشكال الأربعة. شيل إيدك من الذراع قبل ما تدوس Enter
    print("\nPart 3: four reference shapes. Hands away from the arm, then press Enter.")
    # استخدم مسطرة زاوية أو تطبيق ميزان/منقلة في الموبايل عشان الزوايا تطلع دقيقة
    print("Use a square, a phone level or a protractor app to make the angles accurate.")
    # استنى Enter
    input()
    # افتح الاتصال مع الأردوينو
    ser = connect()
    # كل اللي جاي جوه try عشان لو حصل Ctrl+C أو خطأ نوقف بأمان
    try:
        # الذراع يروح للبيت (والجريبر مقفول)
        go(ser, HOME)
        # ويفتح الجريبر
        go(ser, HOME_OPEN)
        # شرح: البرنامج هيستناك، مفيش حاجة هتتحرك غير لما تدوس زرار
        print("\nNow the program WAITS for you. Nothing moves until you press a key.")
        # بيعلّم الكمبيوتر معنى أرقام السيرفو كزوايا حقيقية
        print("It teaches the computer what your servo numbers mean as real angles.")
        # هتحط الذراع في 4 أشكال، وتدوس Enter لما يشبه الوصف
        print("You will put the arm in 4 shapes, one by one. Press Enter when the arm looks like the description.")
        # الشغل بيتحفظ بعد كل شكل، تقدر توقف بـ Ctrl+C وتكمل بعدين
        print("Your work is saved after every shape, so you can stop with Ctrl+C and continue later.")
        # لو شكل A لسه ما اتعملش...
        if "A" not in shapes:
            # ...ننادي capture: الذراع كله واقف رأسي لفوق (A)
            shapes["A"] = capture(ser, HOME_OPEN, "SHAPE A of 4: the whole arm straight UP", [
                "The base faces STRAIGHT along the wooden plank, toward the black board.",
                "Upper arm vertical, forearm vertical, gripper pointing up (t/g tilt it): one straight vertical line."])
            # نسأل عن الارتفاع من الترابيزة لأعلى الجريبر (لو الذراع واقف) لنحسب منه ارتفاع الكتف
            h = input("Arm straight up: measure from the table to the very TOP of the gripper, cm (Enter to skip): ").strip()
            # لو كتب رقم...
            if h:
                # ...نجرب نحوله...
                try:
                    # ارتفاع الكتف H = الارتفاع الكلي − (L1+L2+L3+TIP) لأن الذراع كله واقف في خط مستقيم
                    cfg["H"] = float(h) - (cfg["L1"] + cfg["L2"] + cfg["L3"] + cfg["TIP"])
                    # نطبع النتيجة
                    print("Shoulder pivot height set to %.1f cm" % cfg["H"])
                # لو مش رقم...
                except ValueError:
                    # ...نخلي H زي ما هي
                    print("not a number, keeping H =", cfg["H"])
            # نحفظ التقدم
            remember()
        # شكل B: حرف L. نبدأ من الوضع اللي خلصنا بيه A (shapes["A"])
        if "B" not in shapes:
            # الذراع العلوي رأسي، الساعد أفقي ناحية اللوحة، الجريبر لتحت (زاويتين قايمتين)
            shapes["B"] = capture(ser, shapes["A"], "SHAPE B of 4: the letter L", [
                "Same base direction. Upper arm vertical.",
                "Forearm HORIZONTAL, pointing toward the board (a right angle at the elbow).",
                "Gripper pointing straight DOWN (a right angle at the wrist)."])
            # حفظ التقدم
            remember()
        # شكل C: الذراع مفرود بس مايل 45° لقدّام (الكتف بس هو اللي بيتحرك)
        if "C" not in shapes:
            shapes["C"] = capture(ser, shapes["A"], "SHAPE C of 4: leaning forward", [
                "Arm straight like shape A, but LEANING 45 degrees FORWARD, toward the board.",
                "Only the shoulder moves (w/s). The base stays facing along the plank."])
            # حفظ التقدم
            remember()
        # شكل D: حرف L تاني بس القاعدة بس هي اللي بتلف 45° ناحية الشمال (ناحية الخانات 7,8,9)
        if "D" not in shapes:
            shapes["D"] = capture(ser, shapes["B"], "SHAPE D of 4: the L turned left", [
                "The letter L again (same as shape B), but turn ONLY THE BASE (q/a).",
                "Seen from above, the forearm must point 45 degrees to the LEFT of the plank direction:",
                "toward cells 7, 8, 9, away from the pick spot. A protractor on the table helps."])
            # حفظ التقدم
            remember()
        # نفك الأشكال الأربعة لمتغيرات منفصلة
        A, B, C, D = shapes["A"], shapes["B"], shapes["C"], shapes["D"]
        # نبني جدول التحويل من الأشكال الأربعة
        cfg["servo"] = build_servo(A, B, C, D)
        # نطبع تقرير المقياس (وحدات/درجة) ونحذّر لو فيه فرق كبير
        scale_report(cfg["servo"])
        # نثبت قيمة لف الجريبر على اللي اتضبطت في شكل A (index 3)
        cfg["ROT"] = A[3]
        # نحفظ كل حاجة في ik_config.json
        save_cfg(cfg)
        # لو ملف التقدم موجود...
        if os.path.exists(PROGRESS):
            # ...نمسحه لأننا خلصنا خلاص
            os.remove(PROGRESS)
        # نتأكد: من قيم شكل A نحسب بالـ FK الارتفاع (z)
        x, y, z = fk_xyz(cfg, A)
        # رسالة الحفظ
        print("\nSaved ik_config.json")
        # قارن الارتفاع المحسوب بالمسطرة: لازم يتقارب
        print("Check: pose A height by the model = %.1f cm (a ruler should say about the same)." % z)
        # نجرب نحسب أوضاع اختبارية...
        try:
            # ...لمكان الـ pick والخانة رقم 5 (فهرسها 4)...
            for key in ("pick", 4):
                # ...ونطبع قيم السيرفو بتاعتها
                print("  spot", key, "-> servo values", pose_spot(cfg, key))
        # لو واحد منهم مش ممكن...
        except IKError as e:
            # ...نطبع تحذير
            print("Warning:", e)
        # نقول للمستخدم الخطوة الجاية: tune لضبط كل مكان بالمللي
        print("Next: python ik_setup.py tune   (fine-tune each spot by a few millimeters)")
        # الذراع يرجع للبيت مفتوح...
        go(ser, HOME_OPEN)
        # ...وبعدين مقفول
        go(ser, HOME)
    # لو المستخدم داس Ctrl+C أو حصل خطأ قيمة أو خطأ IK...
    except (KeyboardInterrupt, ValueError, IKError) as e:
        # ...نطبع سبب التوقف (الشغل المحفوظ مش بيضيع)
        print("Stopped:", e)


# tune: الضبط الدقيق: بتروح لكل مكان وتخليك تظبط (x,y,z) بخطوات صغيرة بالكيبورد، وبتحفظ النتيجة في spots
def tune(cfg, keys):
    # لو الإعداد الأساسي ما اتعملش أو مفيش أماكن لوحة...
    if not (cfg["servo"] and has_layout(cfg)):
        # ...نقول شغّل ik_setup.py الأول
        print("Run  python ik_setup.py  first.")
        # ...وننهي الدالة
        return
    # نفتح الاتصال
    ser = connect()
    # أحجام الخطوات المتاحة بالسم: 0.25 / 0.5 / 1 / 2
    steps = [0.25, 0.5, 1.0, 2.0]
    # si = رقم الخطوة الحالية في الليستة (1 = 0.5 سم)
    si = 1
    # نبدأ try عشان Ctrl+C
    try:
        # الذراع للبيت
        go(ser, HOME)
        # ويفتح الجريبر
        go(ser, HOME_OPEN)
        # نلف على كل مكان مطلوب ضبطه
        for key in keys:
            # اسم المكان للعرض (pick أو خانة رقم من 1)
            name = "PICK spot" if key == "pick" else "cell %d" % (int(key) + 1)
            # نجيب إحداثيات المكان الحالية
            x, y, z = spot(cfg, key)
            # أقصى رفع آمن فوق المكان (5 خطوات)
            lift = safe_lift(cfg, x, y, z, 5)
            # عنوان المكان
            print("\n== %s ==" % name)
            # لو ده الـ pick...
            if key == "pick":
                # ...نقول حط المكعب على مكان الـ pick عشان تشوف الفكّين حواليه
                print("Put the cube on the pick spot so you can see if the jaws surround it.")
            # شرح الأزرار: w/s أمام/ورا، q/a شمال/يمين، e/d فوق/تحت، r/f لف الجريبر، +/- الخطوة، Enter حفظ، n تخطي
            print("w/s forward/back | q/a left/right | e/d up/down | r/f turn gripper sideways | + / - step | Enter = save | n = skip")
            # نجرب نحسب مسار النزول...
            try:
                # المسار: من فوق المكان (z+lift) لنزول لـ z في 5 خطوات، بما فيها نقطة البداية
                path = vertical(cfg, x, y, z + lift, z, 5, include_start=True)
                # up = أول نقطة (فوق المكان)
                up = path[0]
            # لو مش ممكن الوصول...
            except IKError as e:
                # ...نقول هنتخطى المكان ده
                print("Skipping %s, the arm cannot get there: %s" % (name, e))
                # ...وننتقل للمكان اللي بعده
                continue
            # نلف القاعدة الأول لزاوية المكان (واقفين في وضع البيت)
            go(ser, [up[0]] + HOME_OPEN[1:])
            # نروح لنقطة فوق المكان
            go(ser, up + [OPEN])
            # ننزل بالتدريج على المسار...
            for p in path:
                # ...كل نقطة والجريبر مفتوح
                go(ser, p + [OPEN])
            # لوب الضبط بالأزرار
            while True:
                # نقرا زرار
                k = get_key()
                # Ctrl+C...
                if k == "\x03":
                    # ...نوقف
                    raise KeyboardInterrupt
                # Enter = حفظ المكان
                if k in ("\r", "\n"):
                    # نخزّن [x,y,z] مقرّبين لرقمين عشريين في spots تحت اسم المكان
                    cfg["spots"][str(key)] = [round(x, 2), round(y, 2), round(z, 2)]
                    # نكتب الملف
                    save_cfg(cfg)
                    # نطبع إن الحفظ تم
                    print("saved", name, cfg["spots"][str(key)])
                    # نطلع من لوب الضبط لنروح للمكان اللي بعده
                    break
                # n = تخطي من غير حفظ
                if k == "n":
                    # اخرج من اللوب
                    break
                # + = خطوة أكبر
                if k == "+":
                    # نزوّد الفهرس لحد آخر ليستة الخطوات
                    si = min(len(steps) - 1, si + 1); print("step %.2f cm" % steps[si]); continue
                # - = خطوة أصغر
                if k == "-":
                    # ننقّص الفهرس لحد 0
                    si = max(0, si - 1); print("step %.2f cm" % steps[si]); continue
                # s = حجم الخطوة الحالي بالسم
                s = steps[si]
                # نحضّر قيم جديدة (nx...) بنفس القديمة ونعدّل واحدة منهم حسب الزرار
                nx, ny, nz, nrot = x, y, z, cfg["ROT"]
                # w = قدّام (x يزيد)
                if k == "w": nx += s
                # s = ورا (x يقل)
                elif k == "s": nx -= s
                # q = شمال (y يزيد)
                elif k == "q": ny += s
                # a = يمين (y يقل)
                elif k == "a": ny -= s
                # e = فوق (z يزيد)
                elif k == "e": nz += s
                # d = تحت (z يقل)
                elif k == "d": nz -= s
                # r أو t = لف الجريبر +5
                elif k in ("r", "t"): nrot += 5
                # f أو g = لف الجريبر -5
                elif k in ("f", "g"): nrot -= 5
                # أي زرار تاني مش من الأزرار اللي فوق: نتجاهله (continue = ارجع لأول اللوب واستنى زرار جديد)
                else: continue
                # نحفظ قيمة لف الجريبر القديمة (ROT) عشان لو الحركة الجديدة طلعت مستحيلة نرجّعها زي ما كانت
                old_rot = cfg["ROT"]
                # نجرب القيمة الجديدة للف الجريبر في الإعدادات
                cfg["ROT"] = nrot
                # نحاول نحسب وضع النزول للإحداثيات الجديدة...
                try:
                    # ...(5 قيم سيرفو)
                    p = pose_down(cfg, nx, ny, nz)
                # لو الحركة مش ممكنة (برا المدى مثلاً)...
                except IKError as e:
                    # ...نرجّع لف الجريبر للقديم
                    cfg["ROT"] = old_rot
                    # ...نطبع السبب
                    print("cannot go there:", e)
                    # ...ونرجع لانتظار زرار جديد
                    continue
                # الحركة نجحت: نثبّت الإحداثيات الجديدة كإحداثيات حالية
                x, y, z = nx, ny, nz
                # نحرك الذراع للوضع الجديد (جريبر مفتوح)
                go(ser, p + [OPEN])
                # نطبع الإحداثيات ولف الجريبر وقيم السيرفو
                print("x=%.2f y=%.2f z=%.2f rot=%d  values=%s" % (x, y, z, cfg["ROT"], p))
            # بعد ما خلصنا الضبط: نحسب أقصى رفع آمن من المكان الجديد
            lift = safe_lift(cfg, x, y, z, 5)
            # نطلع لفوق في 5 خطوات...
            for q in vertical(cfg, x, y, z, z + lift, 5):
                # ...كل خطوة (عشان ما نخبطش في المكعب أو اللوحة)
                go(ser, q + [OPEN])
        # في الآخر نحفظ الإعدادات (لو ROT اتغير)
        save_cfg(cfg)
        # نرجع للبيت (مفتوح)...
        go(ser, HOME_OPEN)
        # ...وبعدين مقفول
        go(ser, HOME)
    # لو Ctrl+C...
    except KeyboardInterrupt:
        # ...نطبع إننا وقفنا ونقول اقطع الكهربا للأمان
        print("Stopped. Cut the power.")


# main: نقطة البداية، بتشوف إنت كتبت إيه في الـ terminal
def main():
    # args = الكلام اللي بعد اسم الملف
    args = sys.argv[1:]
    # نحمّل الإعدادات الحالية
    cfg = load_cfg()
    # لو أول كلمة هي tune...
    if args and args[0] == "tune":
        # ...نجهز ليستة الأماكن اللي هنضبطها
        keys = []
        # ...لكل كلمة بعد tune...
        for a in args[1:]:
            # ...لو pick نضيفها كـ "pick"، وإلا رقم الخانة ناقص 1 (فهرس من 0)
            keys.append("pick" if a == "pick" else int(a) - 1)
        # لو ما حددتش أماكن...
        if not keys:
            # ...نضبط الكل: pick وبعدها الخانات التسعة
            keys = ["pick"] + list(range(9))
        # نشغل الضبط
        tune(cfg, keys)
    # غير كده (من غير كلمة tune)...
    else:
        # ...نشغل الإعداد الكامل
        setup(cfg)


# الشرط ده معناه: نفّذ main() بس لو الملف اتشغّل مباشرة (مش لو اتستورد من ملف تاني)
if __name__ == "__main__":
    # نشغّل البرنامج
    main()
