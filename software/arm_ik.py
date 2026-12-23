# =====================================================================
# ملف: arm_ik.py  (الـ Inverse Kinematics بتاع الذراع = "الكينماتيكس العكسي")
# ده أهم ملف رياضي في المشروع. الفكرة ببساطة:
#   إحنا عارفين فين عايزين الجريبر يروح في الفراغ (x, y, z بالسنتيمتر)
#   والسؤال: السيرفوهات لازم تتحرك لأي زوايا/قيم عشان توصل للنقطة دي؟
#   ده اللي بيحله الـ IK. (عكسه الـ FK = لو عارف الزوايا تطلع المكان).
#
# الذراع عندنا 5 درجات حرية: قاعدة بتلف + 3 وصلات (كتف، كوع، رسغ) في مستوى رأسي واحد.
# كل الوحدات: سم (cm) ودرجات (degrees).
# المحاور:   x = قدّام (اتجاه الذراع لما زاوية القاعدة صفر)  |  y = شمال  |  z = لفوق من على الترابيزة
# الزوايا:
#   alpha = زاوية الذراع العلوي فوق الأفقي (90 يعني واقف رأسي لفوق)
#   B     = انحناء الكوع (0 = الساعد مكمل الذراع العلوي، 90 = منحني قدّام بزاوية قايمة)
#   W     = انحناء الرسغ (0 = الجريبر مكمل الساعد، 90 = زاوية قايمة)
# القاعدة الذهبية: الجريبر دايماً بيبص لتحت، يعني:  alpha - B - W = -90
# =====================================================================
"""Inverse kinematics for the 5-DOF arm: base rotation + 3 links in a vertical plane.

Units: cm and degrees.
  x = forward (the direction the arm faces at base angle 0), y = left, z = up from the table.
  alpha = upper-arm angle above horizontal (90 = straight up)
  B     = elbow bend  (0 = forearm continues the upper arm, 90 = bent forward at a right angle)
  W     = wrist bend  (0 = gripper continues the forearm,   90 = gripper bent at a right angle)
The gripper always points straight down:  alpha - B - W = -90.
"""
# المكتبات: json (قراءة/كتابة ملف الإعدادات)، math (جيب وجيب تمام وجذر..)، os (فحص وجود ملف)،
# sys (الخروج من البرنامج)، time (الانتظار وحساب الوقت)
import json, math, os, sys, time

# اسم ملف الإعدادات اللي فيه كل القياسات والمعايرة
CFG_FILE = "ik_config.json"
# أقل وأعلى قيمة مسموحة تتبعت لأي سيرفو (حماية عامة): 60 لحد 620
LOW, HIGH = 60, 620
# هامش الأمان في أقصى مدى: بنسيب 0.05 سم من أقصى فرد للذراع عشان ما نبقاش على الحد بالظبط (كان 0.2 وكان بيقلل المدى من غير لازمة)
REACH_MARGIN = 0.05   # cm kept free at full stretch (was 0.2, which cut the reach for no reason)


# نوع خطأ خاص بينا (IKError): بنرميه لما النقطة المطلوبة مستحيلة (بعيدة أوي، قريبة أوي، أو السيرفو هيعدي حدوده).
# وارث من Exception العادي، ومحتاجش جسم غير pass
class IKError(Exception):
    # pass = مفيش حاجة نضيفها، الكلاس شغّال كده
    pass


# DEFAULTS = القيم الافتراضية لو ملف ik_config.json ناقص حاجة
DEFAULTS = {
    # H = ارتفاع محور الكتف عن الترابيزة (بيتقاس في الـ setup)
    "H": 8.5,        # shoulder pivot height above the table (checked during setup)
    # L1 = طول الذراع العلوي (من محور الكتف لمحور الكوع) بالسم، مقاس بالمسطرة
    "L1": 13.0,      # shoulder pivot -> elbow pivot (measured)
    # L2 = طول الساعد (من الكوع للرسغ)
    "L2": 13.0,      # elbow pivot -> wrist pivot (measured)
    # L3 = من الرسغ لنقطة المسك (نص أصابع الجريبر)
    "L3": 10.0,      # wrist pivot -> grip point (middle of the finger pads)
    # TIP = من نقطة المسك لأعلى طرف الأصابع وهي مقفولة
    "TIP": 2.0,      # grip point -> very top of the closed fingers
    # Z_GRIP = ارتفاع نقطة المسك لما المكعب على الترابيزة (نص ارتفاع المكعب)
    "Z_GRIP": 2.0,   # height of the grip point when the cube sits on the table
    # LIFT = قد إيه نطلع لفوق بشكل مستقيم فوق أي مكان
    "LIFT": 7.0,     # how far to go straight up above a spot
    # ROT = قيمة السيرفو رقم 3 اللي بيلف الجريبر على جنب، بنسيبها ثابتة
    "ROT": 400,      # servo 3 value (r/f keys): turns the gripper sideways, kept fixed
    # MAX_TILT = أقصى ميل مسموح للجريبر لقدّام (بالدرجات) من الوضع الرأسي لو احتجنا
    "MAX_TILT": 40,  # the gripper may tilt FORWARD up to this many degrees from vertical, if needed
    # TILT_BACK = أقصى ميل لورا (ناحية القاعدة)
    "TILT_BACK": 25, # ... and BACKWARD (toward the base) up to this many degrees
    # Z_FLOOR = أقل ارتفاع مسموح لنقطة المسك. None يعني نستخدم TIP (يعني الأصابع ما تنزلش تحت الترابيزة)
    "Z_FLOOR": None, # lowest grip-point height; None = TIP (fingertips may not go below the table)
    # LIMITS = المدى الآمن لكل سيرفو (الأرقام اللي جرّبناها بإيدينا قبل كده من غير مشاكل)
    "LIMITS": {      # safe servo ranges = the values you already used by hand without any problem
        # القيم دي [أقل، أعلى] لكل من: القاعدة، الكتف، الكوع، الرسغ
        "base": [285, 570], "shoulder": [130, 350], "elbow": [345, 600], "wrist": [170, 420]},
    # servo = جدول التحويل من قيمة السيرفو لزاوية حقيقية (بيتملي من الـ setup). فاضي في الأول
    "servo": None,   # {"base": [v0, a0, v1, a1], "shoulder": ..., "elbow": ..., "wrist": ...}
    # corners = أركان اللوحة: c1 (خانة 1) و c3 (خانة 3) و c7 (خانة 7) ومكان الـ pick
    "corners": None, # {"c1": [x, y], "c3": [x, y], "c7": [x, y], "pick": [x, y]}
    # spots = مكان مضبوط يدوياً [x,y,z] لكل نقطة: "pick" و "0" لحد "8" (بيتملي من tune)
    "spots": {},     # fine-tuned [x, y, z] per spot: "pick", "0".."8"
}


# دالة تحميل الإعدادات: بترجع قاموس فيه القيم الافتراضية متعدّل عليها اللي في الملف
def load_cfg(path=CFG_FILE):
    # نعمل نسخة عميقة (deep copy) من DEFAULTS بحيلة json (نحولها لنص وبعدين ترجع قاموس) عشان لما نعدل ما نبوّظش الأصل
    cfg = json.loads(json.dumps(DEFAULTS))
    # لو الملف موجود...
    if os.path.exists(path):
        # ...نقرا اللي فيه وندمجه فوق القيم الافتراضية (update بتستبدل اللي موجود وتسيب الباقي)
        cfg.update(json.load(open(path)))
    # نرجّع الإعدادات النهائية
    return cfg


# دالة حفظ الإعدادات في الملف
def save_cfg(cfg, path=CFG_FILE):
    # json.dump بتكتب القاموس في الملف، indent=1 عشان يطلع منظم وسهل القراءة
    json.dump(cfg, open(path, "w"), indent=1)


# ---------- servo value <-> angle (two reference points per joint) ----------
# val_to_ang: بتحوّل قيمة السيرفو (v) لزاوية بالدرجات.
# m = [v0, a0, v1, a1] يعني نقطتين معروفتين: لما السيرفو = v0 تبقى الزاوية a0، ولما السيرفو = v1 تبقى الزاوية a1
def val_to_ang(m, v):
    # نفك الأربع قيم من الليستة
    v0, a0, v1, a1 = m
    # معادلة الخط المستقيم (interpolation خطي): الزاوية = a0 + (v - v0) × ميل الخط، والميل = فرق الزوايا ÷ فرق القيم
    return a0 + (v - v0) * (a1 - a0) / (v1 - v0)


# ang_to_val: العكس تماماً — بتحوّل زاوية لقيمة سيرفو بنفس معادلة الخط بس مقلوبة
def ang_to_val(m, a):
    # نفك النقطتين المرجعيتين
    v0, a0, v1, a1 = m
    # قيمة السيرفو = v0 + (الزاوية - a0) × (فرق القيم ÷ فرق الزوايا)
    return v0 + (a - a0) * (v1 - v0) / (a1 - a0)


# ---------- planar arm ----------
# _acos: arccos بس بنفس الوقت بتحمينا من خطأ الحسابات العشرية
def _acos(c):
    # بنقص القيمة c لتبقى بين -1 و +1 بالظبط (لأن acos بتضرب خطأ لو الرقم عدّى 1 ولو بكسر صغير جداً بسبب تقريب الكمبيوتر)،
    # وبعدين نحسب acos وندّي الناتج بالدرجات بدل الراديان
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


# ik_arm: قلب الـ IK. بتاخد r (المسافة الأفقية من محور القاعدة) و z (الارتفاع) وpitch (اتجاه الجريبر).
# بترجّع الزوايا الثلاثة (alpha, B, W) للكتف والكوع والرسغ.
# pitch=-90 يعني الجريبر عمودي لتحت، و -60 يعني مايل 30 درجة لقدّام
def ik_arm(cfg, r, z, pitch=-90.0):
    """Grip point at distance r from the base axis and height z.
    pitch = direction of the gripper in degrees (-90 = straight down, -60 = tilted 30 deg forward)."""
    # بنجيب الأبعاد من الإعدادات
    H, L1, L2, L3 = cfg["H"], cfg["L1"], cfg["L2"], cfg["L3"]
    # نحول pitch من درجات لراديان (math بتشتغل بالراديان)
    th = math.radians(pitch)
    # wx = مكان الرسغ الأفقي: بنطرح من r مسقط طول الجريبر L3 (لأن الجريبر مايل بزاوية th)
    wx = r - L3 * math.cos(th)             # wrist pivot, relative to the base axis
    # wz = مكان الرسغ الرأسي بالنسبة لمحور الكتف: z ناقص مسقط L3 ناقص ارتفاع الكتف H
    wz = z - L3 * math.sin(th) - H         # and relative to the shoulder pivot
    # d = المسافة المستقيمة من الكتف للرسغ (نظرية فيثاغورث: hypot = الجذر التربيعي لمجموع المربعات)
    d = math.hypot(wx, wz)
    # لو المسافة دي أكبر من اللي الذراع يقدر يفردها (L1+L2 ناقص هامش الأمان)...
    if d > L1 + L2 - REACH_MARGIN:
        # ...نرمي خطأ IKError برسالة بتقول احنا محتاجين كام سم والمتاح كام
        raise IKError("too far: needs %.2f cm of reach, the usable max is %.2f (r=%.1f, z=%.1f)"
                      % (d, L1 + L2 - REACH_MARGIN, r, z))
    # لو النقطة قريبة أوي من القاعدة (المسافة أقل من الفرق بين الوصلتين) الذراع مش هيعرف يلف حواليها...
    if d < abs(L1 - L2) + 0.2:
        # ...نرمي خطأ "قريب أوي من القاعدة"
        raise IKError("too close to the base (r=%.1f, z=%.1f)" % (r, z))
    # B = زاوية انحناء الكوع بقانون جيب التمام (Law of Cosines) على المثلث (L1, L2, d).
    # الزاوية الداخلية للكوع = acos((L1²+L2²−d²)/(2·L1·L2))، والانحناء B = 180 ناقص الزاوية الداخلية
    B = 180.0 - _acos((L1 * L1 + L2 * L2 - d * d) / (2 * L1 * L2))
    # S = الزاوية بين خط (الكتف→الرسغ) والذراع العلوي، برضه بقانون جيب التمام على نفس المثلث
    S = _acos((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))
    # alpha = زاوية الذراع العلوي = زاوية خط (الكتف→الرسغ) فوق الأفقي (atan2) + S.
    # الجمع (+) معناه حل "الكوع لفوق" (elbow-up) وده الحل الطبيعي، ولو طرحنا هيبقى الكوع لتحت
    alpha = math.degrees(math.atan2(wz, wx)) + S      # elbow-up solution
    # W = زاوية الرسغ من القاعدة الذهبية alpha − B − W = pitch  →  W = (alpha − B) − pitch
    W = (alpha - B) - pitch
    # نرجّع الزوايا التلاتة
    return alpha, B, W


# z_floor: أقل ارتفاع مسموح
def z_floor(cfg):
    # بنقرا Z_FLOOR من الإعدادات (get بترجع None لو مش موجود)
    f = cfg.get("Z_FLOOR")
    # لو None استخدم TIP، غير كده استخدم القيمة اللي في الإعدادات
    return cfg["TIP"] if f is None else f


# _tilts: بتولّد ليستة ميول الجريبر اللي هنجربها بالترتيب: 0 (رأسي تماماً) وبعدها +1 و -1 و +2 و -2 وهكذا.
# الفكرة نفضّل الجريبر الأكتر رأسية، ولو مش ينفع نميّل شوية شوية (+ قدّام، - ورا)
def _tilts(cfg):
    """0, +1, -1, +2, -2 ... : the most vertical gripper first (+ = tilted forward, - = tilted back)."""
    # fwd = أقصى ميل لقدّام، back = أقصى ميل لورا (من الإعدادات)
    fwd, back = int(cfg.get("MAX_TILT", 40)), int(cfg.get("TILT_BACK", 25))
    # نبدأ الليستة بـ 0
    out = [0]
    # نعدّي من 1 لحد أكبر الحدين
    for t in range(1, max(fwd, back) + 1):
        # لو لسه في حدود الميل الأمامي...
        if t <= fwd:
            # ...نضيف +t
            out.append(t)
        # لو لسه في حدود الميل الخلفي...
        if t <= back:
            # ...نضيف -t
            out.append(-t)
    # نرجّع الليستة
    return out


# _out_of_range: بتشوف هل أي مفصل قيمة السيرفو بتاعته خرجت برا المدى الآمن
def _out_of_range(cfg, vals):
    """Name of the first joint whose servo value is outside its safe range, or None."""
    # بنجيب جدول الحدود (أو قاموس فاضي لو مش موجود)
    lim = cfg.get("LIMITS") or {}
    # لكل مفصل k وقيمة السيرفو بتاعته v...
    for k, v in vals.items():
        # ...لو المفصل ده له حد معرّف وقيمته مش بين الأقل والأعلى...
        if k in lim and not (lim[k][0] <= v <= lim[k][1]):
            # ...نرجّع اسم المفصل المخالف
            return k
    # لو ولا واحد خالف نرجّع None (يعني كله تمام)
    return None


# _try: بتجرّب تحل الـ IK لنقطة معينة وتتأكد كمان إن السيرفوهات في الحدود الآمنة.
# بترجع (alpha,B,W) لو نجحت، أو نص بيشرح السبب لو فشلت (عشان ما نرميش خطأ في كل تجربة)
def _try(cfg, r, z, pitch):
    """(alpha, B, W) if the arm can do it, otherwise a string with the reason."""
    # نجرب الحل الرياضي...
    try:
        # ...ممكن يرمي IKError...
        alpha, B, W = ik_arm(cfg, r, z, pitch)
    # ...لو رمى نمسكه ونرجّع رسالته كنص
    except IKError as e:
        # ...(الرسالة بتتحول لنص بـ str)
        return str(e)
    # m = جدول التحويل زوايا→قيم سيرفو
    m = cfg.get("servo")
    # لو الجدول موجود (يعني اتعمل setup)...
    if m:
        # ...نحوّل زوايا الكتف والكوع والرسغ لقيم سيرفو ونشوف لو أي واحد خرج برا المدى المسموح.
        # (القاعدة مش هنا لأن زاويتها بتتحسب لوحدها بعدين)
        bad = _out_of_range(cfg, {"shoulder": ang_to_val(m["shoulder"], alpha),
                                  "elbow": ang_to_val(m["elbow"], B),
                                  "wrist": ang_to_val(m["wrist"], W)})
        # لو bad مش None (يعني فيه مفصل خرج برا المدى الآمن)...
        if bad:
            # لو فيه مفصل خرج برا الحدود نرجّع رسالة بتقول أنهي سيرفو والنقطة إيه
            return "the %s servo would leave its safe range (r=%.1f, z=%.1f)" % (bad, r, z)
    # لو كله تمام نرجّع الزوايا التلاتة
    return (alpha, B, W)


# best_pitch: بتدوّر على أكتر اتجاه رأسي للجريبر ينفع يوصل للنقطة (r,z) ويفضل في الحدود الآمنة
def best_pitch(cfg, r, z):
    """The most vertical gripper direction that reaches (r, z) inside the safe servo ranges."""
    # reason = آخر سبب فشل (عشان لو فشلنا في الكل نعرض سبب مفيد)
    reason = ""
    # نجرب كل ميل بالترتيب (من الأكتر رأسية للأقل)...
    for t in _tilts(cfg):
        # ...نجرب النقطة بـ pitch = -90 + t
        res = _try(cfg, r, z, -90.0 + t)
        # لو النتيجة مش نص (يعني نجحت)...
        if not isinstance(res, str):
            # ...نرجّع الـ pitch ده فوراً
            return -90.0 + t
        # لو فشلت نحفظ سبب الفشل ونكمل للميل اللي بعده
        reason = res
    # لو جربنا كل الميول وفشلنا كلهم، نرمّي خطأ فيه الأسباب والحدود اللي جربناها
    raise IKError("cannot reach r=%.1f cm, z=%.1f cm with the gripper tilted %d forward / %d back (%s)"
                  % (r, z, cfg.get("MAX_TILT", 40), cfg.get("TILT_BACK", 25), reason))


# path_pitches: لما الجريبر يطلع أو ينزل على خط مستقيم عدة ارتفاعات (heights)، لازم نختار pitch لكل ارتفاع.
# الهدف: أقرب ما يكون لرأسي في أول ارتفاع (الأوطى)، وبعدها يتغير أقل حاجة ممكنة وإحنا طالعين (عشان حركة ناعمة)
def path_pitches(cfg, r, heights):
    """One gripper direction per height (heights from low to high).
    As vertical as possible at the lowest height, then it changes as little as it can going up."""
    # tilts = الميول المختارة لكل ارتفاع
    tilts = []
    # لكل ارتفاع (i = ترتيبه، z = قيمته)...
    for i, z in enumerate(heights):
        # ok = كل الميول اللي بتنجح فعلاً عند الارتفاع ده (اللي نتيجتها مش نص خطأ)
        ok = [t for t in _tilts(cfg) if not isinstance(_try(cfg, r, z, -90.0 + t), str)]
        # لو مفيش ولا ميل ينفع...
        if not ok:
            # ...ننادي best_pitch اللي هترمي خطأ مشروح بالسبب (القصد منها بس نطلع الرسالة)
            best_pitch(cfg, r, z)               # raises an IKError that explains why
        # لو ده أول ارتفاع (الأوطى)...
        if i == 0:
            # ...ناخد أصغر ميل مطلق (الأقرب لرأسي)
            tilts.append(min(ok, key=abs))
        # غير كده...
        else:
            # ...ناخد الميل الأقرب لميل الارتفاع اللي قبله (عشان التغيير يكون قليل)، ولو متساويين نفضّل الأقرب للرأسي
            tilts.append(min(ok, key=lambda u: (abs(u - tilts[-1]), abs(u))))
    # نحول الميول لـ pitches حقيقية (-90 + ميل) ونرجّعها
    return [-90.0 + t for t in tilts]


# fk_arm: الـ Forward Kinematics = العكس: لو معايا زوايا السيرفوهات، أطلع مكان الجريبر (r, z). بنستخدمها للتأكد من صحة الحسابات
def fk_arm(cfg, alpha, B, W):
    # نجيب الأبعاد
    H, L1, L2, L3 = cfg["H"], cfg["L1"], cfg["L2"], cfg["L3"]
    # delta = زاوية الساعد المطلقة = alpha − B
    delta = alpha - B
    # eps = زاوية الجريبر المطلقة = delta − W
    eps = delta - W
    # r (المسافة الأفقية) = مجموع مساقط الثلاث وصلات على الأفقي (كل وصلة طولها × cos لزاويتها)
    r = L1 * math.cos(math.radians(alpha)) + L2 * math.cos(math.radians(delta)) + L3 * math.cos(math.radians(eps))
    # z (الارتفاع) = ارتفاع الكتف H + مجموع مساقط الوصلات على الرأسي (طول × sin)
    z = H + L1 * math.sin(math.radians(alpha)) + L2 * math.sin(math.radians(delta)) + L3 * math.sin(math.radians(eps))
    # نرجّع (r, z)
    return r, z


# pose_xyz: أهم دالة للمستخدمين التانيين: بتاخد نقطة (x,y,z) في الفراغ وبترجّع 5 قيم سيرفو [قاعدة، كتف، كوع، لف الجريبر (ثابت)، رسغ]
def pose_xyz(cfg, x, y, z, pitch=None):
    """Servo values [base, shoulder, elbow, roll (fixed), wrist up/down] for a grip point at (x, y, z)."""
    # m = جدول التحويل
    m = cfg["servo"]
    # لو ما فيهوش (يعني ما اتعملش setup)...
    if not m:
        # ...نرمي خطأ ونقول شغّل ik_setup.py الأول
        raise IKError("servo mapping missing, run: python ik_setup.py")
    # لو z أقل من الأرضية بفرق مش تافه (1e-6 = هامش صغير جداً لأخطاء التقريب)...
    if z < z_floor(cfg) - 1e-6:
        # ...نرمي خطأ: ده هيخلي الأصابع تخبط في الترابيزة
        raise IKError("z=%.1f cm is below the table (the fingertips would press into it, lowest is %.1f)"
                      % (z, z_floor(cfg)))
    # r = المسافة الأفقية من محور القاعدة للنقطة (فيثاغورث على x و y)
    r = math.hypot(x, y)
    # phi = زاوية القاعدة المطلوبة (atan2(y,x) بالدرجات) عشان الذراع يبص ناحية النقطة
    phi = math.degrees(math.atan2(y, x))
    # لو ما حدّدناش pitch...
    if pitch is None:
        # ...نختار أحسن واحد بـ best_pitch
        pitch = best_pitch(cfg, r, z)
    # نحل الـ IK بالـ pitch ده
    res = _try(cfg, r, z, pitch)
    # لو الحل رجع نص (فشل)...
    if isinstance(res, str):
        # ...نرمي IKError برسالته
        raise IKError(res)
    # نفك الزوايا التلاتة
    alpha, B, W = res
    # نحوّل كل زاوية لقيمة سيرفو بالجدول: القاعدة (phi) والكتف (alpha) والكوع (B).
    # وبعدها ROT الثابتة (لف الجريبر)، وبعدها الرسغ (W)
    vals = [ang_to_val(m["base"], phi), ang_to_val(m["shoulder"], alpha),
            # ...(تكملة نفس الليستة): بعد الكوع جاية قيمة ROT الثابتة (لف الجريبر)، وبعدها قيمة الرسغ (W) المحوّلة لسيرفو
            ang_to_val(m["elbow"], B), cfg["ROT"], ang_to_val(m["wrist"], W)]
    # نتأكد كمان إن قيمة سيرفو القاعدة جوه الحدود (باقي السيرفوهات اتفحصت في _try)
    bad = _out_of_range(cfg, {"base": vals[0]})
    # لو القاعدة خارج الحدود...
    if bad:
        # ...ناخد الحدين الأدنى والأقصى...
        lo, hi = cfg["LIMITS"]["base"]
        # ...ونرمي خطأ فيه الرقم المطلوب والمسموح وبيقولك تغيّر LIMITS.base لو الذراع فعلاً يقدر يلف أكتر
        raise IKError("the base servo would leave its safe range: needs %d, allowed %d..%d "
                      "(x=%.1f, y=%.1f). Change LIMITS.base in ik_config.json if the arm can really turn that far."
                      % (round(vals[0]), lo, hi, x, y))
    # نقرّب كل القيم لأرقام صحيحة (السيرفو بياخد أعداد صحيحة بس)
    out = [int(round(v)) for v in vals]
    # فحص نهائي: لو أي قيمة برا النطاق العام 60..620...
    if any(v < LOW or v > HIGH for v in out):
        # ...نرمي خطأ بالقيم
        raise IKError("servo value outside %d..%d: %s for (x=%.1f, y=%.1f, z=%.1f)" % (LOW, HIGH, out, x, y, z))
    # نرجّع القيم الخمسة النهائية
    return out


# safe_lift: بتحسب أقصى ارتفاع لفوق ينفع نطلعه فوق مكان معين.
# الأماكن البعيدة ممكن ما تقدرش تطلع 7 سم كاملة، فبدل ما نرفضها نطلع أقل
def safe_lift(cfg, x, y, z, n=6):
    """Biggest lift (<= cfg LIFT) that this spot can really do: far spots lift less instead of being refused."""
    # r = المسافة الأفقية للنقطة
    r = math.hypot(x, y)
    # top = أقصى LIFT (من الإعدادات)
    top = float(cfg["LIFT"])
    # نبدأ بـ lift = top
    lift = top
    # نجرّب لحد ما نوصل لـ 1 سم (أقل حد منطقي)
    while lift >= 1.0:
        # try: نجرب نحسب الـ pitches للمسار الرأسي ده مقسوم لـ n+1 نقطة...
        try:
            # ...(لو نجح المسار ده بيرجع من غير خطأ)
            path_pitches(cfg, r, [z + lift * k / float(n) for k in range(n + 1)])
            # ...ونرجّع الارتفاع ده
            return lift
        # لو رمى IKError (المسار مش ممكن)...
        except IKError:
            # ...نقلّل الارتفاع ربع سم ونجرب تاني
            lift -= 0.25
    # لو مفيش ولا ارتفاع نجح، نرجّع الارتفاع العادي عشان اللي بينادي يشوف الخطأ الحقيقي
    return top      # nothing works: return the normal lift so the caller gets the real IKError


# spot_pitch: بترجّع زاوية الجريبر في آخر نقطة (الأوطى) من حركة النزول المستقيمة
def spot_pitch(cfg, x, y, z):
    """Gripper direction at the bottom of the straight-down move at a spot (raises if the move is impossible)."""
    # r = المسافة الأفقية للمكان
    r = math.hypot(x, y)
    # lift = أمان الرفع لهذا المكان
    lift = safe_lift(cfg, x, y, z)
    # نحسب pitches لتلات ارتفاعات (z، نص الرفعة، الرفعة الكاملة) ونرجّع أول واحد (عند z الأوطى)
    return path_pitches(cfg, r, [z, z + lift / 2.0, z + lift])[0]


# pose_down: الوضع (5 قيم سيرفو) عند أسفل المكان بنفس زاوية الجريبر بتاعة الحركة الرأسية
def pose_down(cfg, x, y, z):
    """The pose at the bottom of a spot, with the same gripper direction as the vertical move."""
    # بنحسب pitch المناسب ونعدّيه لـ pose_xyz
    return pose_xyz(cfg, x, y, z, pitch=spot_pitch(cfg, x, y, z))


# fk_xyz: بتاخد 5 قيم سيرفو وترجّع (x,y,z) الحقيقي — ده للتأكد من الحسابات أو لعرض مكان الذراع
def fk_xyz(cfg, pose):
    # m = الجدول
    m = cfg["servo"]
    # phi = زاوية القاعدة بالراديان (من قيمة سيرفو القاعدة)
    phi = math.radians(val_to_ang(m["base"], pose[0]))
    # نحسب (r, z) من زوايا الكتف والكوع والرسغ بالـ FK.
    # بنحوّل قيمة كل سيرفو لزاويته الأول (val_to_ang): pose[1]=الكتف، pose[2]=الكوع، pose[4]=الرسغ
    # (pose[0] القاعدة اتحسبت فوق في phi، و pose[3] هو لف الجريبر ومش بيأثر على المكان)
    r, z = fk_arm(cfg, val_to_ang(m["shoulder"], pose[1]), val_to_ang(m["elbow"], pose[2]),
                  val_to_ang(m["wrist"], pose[4]))
    # نحوّل من (r, phi) لـ (x, y): x = r·cos(phi) و y = r·sin(phi)، وz زي ما هي
    return r * math.cos(phi), r * math.sin(phi), z


# reach_range: بترجّع أقل وأقصى مسافة أفقية (من محور القاعدة) ينفع الجريبر يوصلها عند ارتفاع z
def reach_range(cfg, z):
    """(min, max) horizontal distance from the base axis for a grip point at height z."""
    # نجيب الأبعاد
    H, L1, L2, L3 = cfg["H"], cfg["L1"], cfg["L2"], cfg["L3"]
    # wz = ارتفاع الرسغ بالنسبة للكتف لما الجريبر رأسي لتحت (يعني الرسغ فوق نقطة المسك بـ L3)
    wz = z + L3 - H
    # dmax = أقصى مسافة كتف→رسغ، dmin = أقل مسافة
    dmax, dmin = L1 + L2 - REACH_MARGIN, abs(L1 - L2) + 0.2
    # rmax = أقصى مسافة أفقية بفيثاغورث (الجذر √(dmax² − wz²)) وmax(0,..) عشان ما ناخدش جذر رقم سالب
    rmax = math.sqrt(max(0.0, dmax * dmax - wz * wz))
    # rmin = نفس الفكرة للحد الأدنى
    rmin = math.sqrt(dmin * dmin - wz * wz) if dmin > abs(wz) else 0.0
    # نرجّع (الأدنى، الأقصى)
    return rmin, rmax


# ---------- board layout ----------
# cell_xy: بتحسب مكان (x,y) في الفراغ لأي خانة من الـ 9 (i من 0 لـ 8) من أركان اللوحة
def cell_xy(cfg, i):
    # c = الأركان (corners) من الإعدادات
    c = cfg["corners"]
    # divmod(i,3) بترجع (صف، عمود) للخانة. مثلاً الخانة 5 (فهرسها 4) تبقى صف 1 عمود 1
    row, col = divmod(i, 3)
    # c1 = ركن خانة 1، c3 = ركن خانة 3، c7 = ركن خانة 7
    c1, c3, c7 = c["c1"], c["c3"], c["c7"]
    # مكان الخانة = ركن 1 + (عمود × نص مسافة 1→3) + (صف × نص مسافة 1→7). يعني interpolation على الشبكة.
    # بنحسبها لـ k=0 (x) و k=1 (y)
    return [c1[k] + col * (c3[k] - c1[k]) / 2.0 + row * (c7[k] - c1[k]) / 2.0 for k in (0, 1)]


# spot_raw: بترجّع [x,y,z] للمكان زي ما هو متخزن (لو اتضبط يدوي بالـ tune بنستخدمه)
def spot_raw(cfg, key):
    """[x, y, z] exactly as stored (fine-tuned value if it exists)."""
    # نحول المفتاح لنص
    k = str(key)
    # لو المكان ده ليه قيمة مضبوطة يدوياً...
    if k in cfg["spots"]:
        # ...نرجّع نسخة منها
        return list(cfg["spots"][k])
    # وإلا: لو "pick" ناخد مكان الـ pick من الأركان، غير كده نحسب الخانة من الشبكة
    xy = cfg["corners"]["pick"] if k == "pick" else cell_xy(cfg, int(k))
    # ونرجّع [x, y, Z_GRIP]
    return [xy[0], xy[1], cfg["Z_GRIP"]]


# spot: زي spot_raw بس بنضمن إن z ما تنزلش تحت الأرضية
def spot(cfg, key):
    """[x, y, z] of 'pick' or a cell index 0..8, with z never below the table."""
    # نجيب القيم
    x, y, z = spot_raw(cfg, key)
    # نرجّعها بعد ما ناخد الأكبر بين z وأرضية الطاولة
    return [x, y, max(z, z_floor(cfg))]


# pose_spot: بترجّع قيم السيرفو لمكان معين، ولو lift مش صفر بترفع فوق المكان بالقدر ده
def pose_spot(cfg, key, lift=0.0):
    # نجيب (x,y,z) للمكان
    x, y, z = spot(cfg, key)
    # لو مفيش رفع...
    if not lift:
        # ...نرجّع وضع النزول للمكان
        return pose_down(cfg, x, y, z)
    # غير كده: نقيّد الرفع بأقصى رفع آمن
    lift = min(lift, safe_lift(cfg, x, y, z))
    # ونحسب خطوة واحدة رأسية لفوق ونرجّع آخر وضع فيها
    return vertical(cfg, x, y, z, z + lift, 1)[-1]


# vertical: بتولّد ليستة أوضاع (poses) على خط رأسي مستقيم من ارتفاع z0 لـ z1 في n خطوة.
# زاوية الجريبر ممكن تتغير بالتدريج لو الذراع محتاج ده عشان يفضل في الحدود الآمنة
def vertical(cfg, x, y, z0, z1, n, include_start=False):
    """Poses along a straight vertical line from z0 to z1 (n steps; z0 itself only with include_start=True).
    The gripper angle may change slowly along the way if the arm needs it to stay inside its safe ranges."""
    # r = المسافة الأفقية (ثابتة لأن الحركة رأسية)
    r = math.hypot(x, y)
    # lo و hi = أقل وأعلى ارتفاع في المسار
    lo, hi = min(z0, z1), max(z0, z1)
    # نحسب pitch لكل ارتفاع على المسار من الأوطى للأعلى
    pitches = path_pitches(cfg, r, [lo + (hi - lo) * k / float(n) for k in range(n + 1)])
    # out = ليستة الأوضاع الناتجة
    out = []
    # نبدأ من 0 لو بنضمّن نقطة البداية، وإلا نبدأ من 1
    for i in range(0 if include_start else 1, n + 1):
        # k = ترتيب هذا الوضع في ليستة الـ pitches (لو بنطلع = i، ولو بننزل بنعكس n−i)
        k = i if z1 >= z0 else n - i
        # نحسب وضع النقطة z0 + الخطوة i ونضيفه لليستة
        out.append(pose_xyz(cfg, x, y, z0 + (z1 - z0) * i / float(n), pitch=pitches[k]))
    # نرجّع الأوضاع
    return out


# has_layout: هل في معلومات كفاية عن مكان اللوحة؟
def has_layout(cfg):
    # لو فيه corners نرجّع True
    if cfg.get("corners"):
        # ...نرجّع True (الأركان موجودة يعني اللوحة معروفة المكان)
        return True
    # وإلا نتأكد إن كل الأماكن (pick و0..8) متخزنة يدوياً في spots
    return all(k in cfg["spots"] for k in ["pick"] + [str(i) for i in range(9)])


# ---------- hardware helpers ----------
# جزء الهاردوير: get_key بتقرا زرار واحد من الكيبورد بدون Enter
try:
    # msvcrt مكتبة خاصة بـ Windows بس. لو اتستوردت بنجاح...
    import msvcrt

    # ...نعرّف get_key تستخدم getwch (بتقرا حرف واحد فوراً)
    def get_key():
        # ...وبترجّع الحرف اللي اتدوس مباشرة من غير ما ننتظر Enter (ميزة Windows)
        return msvcrt.getwch()
# لو الاستيراد فشل (مش Windows، زي لينكس أو ماك)...
except ImportError:
    # ...نعرّف بديل: نطلب من المستخدم يكتب حرف ويدوس Enter
    def get_key():
        # ...نطلب من المستخدم يكتب حرف ويدوس Enter (لأن لينكس/ماك مفيهمش msvcrt)
        s = input("key + Enter: ")
        # لو ما كتبش حاجة نرجّع Enter (\r)، وإلا نرجّع أول حرف بس
        return s[:1] if s else "\r"


# find_port: بتدوّر على بورت الأردوينو بين البورتات الموصلة
def find_port():
    # ناخد مكتبة pyserial لإظهار قايمة البورتات
    import serial.tools.list_ports
    # قايمة كل البورتات المتاحة
    ports = list(serial.tools.list_ports.comports())
    # لكل بورت...
    for p in ports:
        # ...نجمع وصفه واسم المصنّع في نص واحد
        d = (p.description or "") + (p.manufacturer or "")
        # لو فيه كلمة Arduino أو CH340 (شريحة USB اللي بتكون على بوردات الأردوينو الصيني)...
        if "Arduino" in d or "CH340" in d:
            # ...ده الأردوينو، نرجّع اسم البورت
            return p.device
    # لو مفيش تعرّف واضح بس فيه بورت واحد بس...
    if len(ports) == 1:
        # ...نفترض إنه هو
        return ports[0].device
    # وإلا نطبع قايمة البورتات...
    print("Ports found:")
    # ...نعدّي على كل البورتات المتاحة...
    for p in ports:
        # ...ونطبع اسم كل بورت ووصفه عشان المستخدم يعرف يختار
        print(" ", p.device, p.description)
    # ...ونطلب من المستخدم يكتب اسم البورت يدوي (زي COM3)
    return input("Type the port name (for example COM3): ").strip()


# wait_done: بتستنى رد "done" من الأردوينو بعد ما نبعتله أمر حركة (secs = أقصى مهلة 30 ثانية)
def wait_done(ser, secs=30):
    # بنسجل وقت البداية
    t = time.time()
    # طول ما لسه ما عدّتش المهلة...
    while time.time() - t < secs:
        # try: نقرا سطر من الأردوينو...
        try:
            # ...ونحوله لنص عادي ونشيل المسافات الزيادة
            line = ser.readline().decode(errors="ignore").strip()
        # لو الاتصال اتقطع...
        except Exception as e:
            # ...نطبع إن USB اتفصل...
            print("The USB connection to the Arduino was lost:", e)
            # ...ونقترح الحل: افحص الكابل وكهربا السيرفوهات
            print("-> check the USB cable and the servo power supply, then start again.")
            # ...ونوقف البرنامج
            sys.exit(1)
        # لو السطر "done" يبقى الحركة خلصت...
        if line == "done":
            # ...نخرج من الدالة بنجاح
            return
        # لو الأردوينو رجّع "ready" في نص الحركة معناه إنه عمل restart...
        if line == "ready":
            # ...نطبع إن الأردوينو عمل restart في نص الحركة (يعني نظامه اتفصل وبدأ من الأول)
            print("The Arduino RESTARTED in the middle of a move.")
            # ...ده غالباً بيحصل لما مصدر الكهربا ضعيف وبيحصل هبوط جهد
            print("-> almost always a power problem (servo supply too weak, voltage dips). Cut the power.")
            # ...ونوقف البرنامج لأن الذراع ممكن يكون في وضع غير معروف
            sys.exit(1)
    # لو خلصت المهلة من غير ما يرد...
    print("Arm did not answer. Cut the power.")
    # ...نوقف البرنامج ونقول افصل الكهربا (أمان)
    sys.exit(1)


# go: الدالة الأساسية لتحريك الذراع. بتاخد القيم (p) وبتبعتها للأردوينو وبتستنى لحد ما يخلص
def go(ser, p):
    # نقص كل قيمة لتبقى بين LOW و HIGH (حماية) ونحولها أرقام صحيحة
    p = [min(HIGH, max(LOW, int(v))) for v in p]
    # try: نبعت الأمر على شكل "M v1 v2 v3 v4 v5 v6" ثم سطر جديد (الأردوينو بيفهم الصيغة دي)...
    try:
        # ...encode() بتحول النص لبايتات (الـ serial بيبعت بايتات مش نص)
        ser.write(("M " + " ".join(str(v) for v in p) + "\n").encode())
    # لو الكتابة فشلت...
    except Exception as e:
        # ...نطبع إن USB اتفصل...
        print("The USB connection to the Arduino was lost:", e)
        # ...ونوقف البرنامج
        sys.exit(1)
    # بعد الإرسال نستنى "done"
    wait_done(ser)


# connect: بتفتح الاتصال مع الأردوينو وبترجّع الكائن
def connect():
    # نستورد serial
    import serial
    # نفتح البورت اللي لقيناه بسرعة 9600 baud (لازم تكون نفس السرعة في كود الأردوينو) وtimeout=1 ثانية
    ser = serial.Serial(find_port(), 9600, timeout=1)
    # نستنى 2.5 ثانية لأن الأردوينو بيعمل restart تلقائي لما الاتصال يتفتح، ومحتاج وقت يجهز
    time.sleep(2.5)
    # نسجل الوقت
    t = time.time()
    # نستنى لحد 8 ثواني...
    while time.time() - t < 8:
        # ...لو الأردوينو بعت "ready" معناه جاهز...
        if ser.readline().decode(errors="ignore").strip() == "ready":
            # ...نرجّع الاتصال
            return ser
    # لو خلصت الـ 8 ثواني من غير "ready"...
    print("Never saw ready")
    # ...نوقف البرنامج
    sys.exit(1)
