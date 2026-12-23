# =====================================================================
# ملف: grid_points.py  (تحديد نقط الشبكة على صورة الكاميرا)
# الفكرة: الكاميرا بتصوّر لوحة XO. إحنا بنعمل كليك بالماوس على مركز كل خانة
# من الـ 9 خانات + مكان المكعب الأخضر (خانة 10 = مكان الـ pick).
# البرنامج بيحفظ إحداثيات البيكسل دي في xo_points.json،
# وبعد كده xo_vision.py بيقراها عشان يعرف يبص فين في الصورة.
# تشغيله:   python grid_points.py
# الأزرار:  u = تراجع عن آخر كليك | r = ابدأ من الأول | s = حفظ | q = خروج
# =====================================================================
# Click the 10 grid points on the camera picture, then save.
#   python grid_points.py
# Click the CENTRE of each square in order: 1 2 3 / 4 5 6 / 7 8 9, then spot 10.
# u = undo the last click | r = start over | s = save | q = quit

# cv2 = مكتبة OpenCV (الكاميرا والصور والنوافذ)، json = لحفظ وقراءة الملفات بصيغة JSON، os = للتعامل مع الملفات
import cv2, json, os

# اسم الملف اللي هنحفظ فيه النقط
PTS_FILE = "xo_points.json"
# cells = ليستة الخانات التسعة اللي هتتضاف مع كل كليك (فاضية في البداية)
# pick = إحداثيات خانة 10 (None يعني لسه ما اتحددتش)
cells, pick = [], None
# old = النقط القديمة المحفوظة قبل كده (عشان نعرضها رمادي للمقارنة)، في الأول None
old = None
# لو الملف القديم موجود...
if os.path.exists(PTS_FILE):
    # try: بنحاول نقراه، لو فيه مشكلة (ملف بايظ مثلاً) ما نوقعش البرنامج
    try:
        # نفتح الملف ونحوله من نص JSON لقاموس بايثون (dict) اسمه d
        d = json.load(open(PTS_FILE))
        # ناخد منه الخانات والـ PICK ونحطهم في old كـ tuple (زوج)
        old = (d["CELLS"], d["PICK"])
    # لو حصل أي خطأ في القراءة...
    except Exception:
        # ...نخلي old = None ونكمل عادي
        old = None

# نفتح الكاميرا رقم 0 (أول كاميرا في الجهاز)
cap = cv2.VideoCapture(0)
# نجرب نقرا صورة واحدة: ok = هل نجحت؟ و _f = الصورة نفسها (مش محتاجينها هنا فاسمها بـ _)
ok, _f = cap.read()
# لو الكاميرا ما اشتغلتش...
if not ok:
    # ...نطبع رسالة الخطأ
    print("The camera did not open.")
    # ...ونخرج من البرنامج بكود خطأ 1
    raise SystemExit(1)


# دي دالة الماوس (callback): OpenCV بينادي عليها لوحده في كل مرة تعمل حاجة بالماوس فوق النافذة.
# event = نوع الحدث (كليك، تحريك...) | x,y = مكان الماوس بالبيكسل | الباقي مش بنستخدمه
def on_mouse(event, x, y, flags, param):
    # global = معناها إننا هنعدل على المتغيرات اللي برّه الدالة (cells و pick) مش نعمل نسخ محلية
    global cells, pick
    # لو الحدث ده هو كليك الزرار الشمال...
    if event == cv2.EVENT_LBUTTONDOWN:
        # ...ولسه ما خدناش 9 خانات...
        if len(cells) < 9:
            # ...نضيف النقطة دي [x, y] لليستة الخانات
            cells.append([x, y])
            # نطبع رقم الخانة وإحداثياتها عشان تتابع
            print("cell %d -> %d,%d" % (len(cells), x, y))
        # لو الـ 9 خانات اكتملوا ولسه الـ pick ما اتحددش...
        elif pick is None:
            # ...الكليك ده يبقى هو مكان خانة 10
            pick = [x, y]
            # نطبع إحداثيات خانة 10
            print("spot 10 -> %d,%d" % (x, y))


# نعمل نافذة اسمها "grid" عشان نعرض فيها الصورة
cv2.namedWindow("grid")
# نربط دالة الماوس on_mouse بالنافذة دي
cv2.setMouseCallback("grid", on_mouse)
# تعليمات للمستخدم: كليك على مركز كل مربع بالترتيب 1 2 3 / 4 5 6 / 7 8 9 وبعدين خانة 10
print("Click the CENTRE of each square: 1 2 3 / 4 5 6 / 7 8 9, then spot 10.")
# تعليمات الأزرار
print("u = undo   r = reset   s = save   q = quit")

# اللوب الرئيسي: بيفضل شغال لحد ما نخرج (كل لفة = فريم جديد من الكاميرا)
while True:
    # نقرا فريم (صورة) جديد من الكاميرا
    ok, frame = cap.read()
    # لو القراءة فشلت (الكاميرا اتفصلت مثلاً)...
    if not ok:
        # ...نطبع رسالة...
        print("Lost the camera.")
        # ...ونكسر اللوب (break)
        break
    # لو فيه نقط قديمة محفوظة...
    if old:
        # ...لكل نقطة من الخانات القديمة...
        for c in old[0]:
            # ...نرسم عليها دايرة رمادي صغيرة (نصف قطرها 3 بيكسل). int عشان الإحداثيات لازم تكون أرقام صحيحة
            cv2.circle(frame, (int(c[0]), int(c[1])), 3, (140, 140, 140), -1)
        # نفس الكلام بس لنقطة الـ pick القديمة
        cv2.circle(frame, (int(old[1][0]), int(old[1][1])), 3, (140, 140, 140), -1)
        # نكتب نص صغير فوق الشمال بيشرح إن النقط الرمادي هي النقط اللي البرنامج بيستخدمها حالياً
        cv2.putText(frame, "grey dots = the points it uses now", (5, 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (140, 140, 140), 1)
    # لكل خانة إنت دوست عليها (i = رقمها من 0، c = إحداثياتها)...
    for i, c in enumerate(cells):
        # ...نرسم دايرة حمرا (اللون في OpenCV ترتيبه BGR يعني (0,0,255) = أحمر) والـ -1 معناها دايرة ممتلية
        cv2.circle(frame, tuple(c), 4, (0, 0, 255), -1)
        # ...ونكتب جنبها رقم الخانة (i+1 عشان نعرض من 1 مش من 0) بأحمر
        cv2.putText(frame, str(i + 1), (c[0] + 6, c[1] - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    # لو إنت حددت خانة 10...
    if pick:
        # ...نرسم عليها دايرة خضرا (0,255,0 = أخضر)...
        cv2.circle(frame, tuple(pick), 4, (0, 255, 0), -1)
        # ...ونكتب جنبها الرقم 10
        cv2.putText(frame, "10", (pick[0] + 6, pick[1] - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    # done = عدد النقط اللي اتعملت لحد دلوقتي (الخانات + 1 لو الـ pick اتحدد). الحد الأقصى 10
    done = len(cells) + (1 if pick else 0)
    # نكتب في آخر الصورة شريط معلومات: عملت كام نقطة من 10 وإيه الأزرار
    cv2.putText(frame, "clicked %d of 10    u undo   r reset   s save   q quit" % done,
                (5, frame.shape[0] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
    # نعرض الفريم بعد الرسم في نافذة "grid"
    cv2.imshow("grid", frame)
    # cv2.waitKey(1) = بتستنى ميلي ثانية واحدة لو اتدوس زرار، وبترجع كود الزرار.
    # & 0xFF = بناخد آخر 8 بت بس من الرقم (حركة تقنية عشان يشتغل صح على كل الأنظمة)
    k = cv2.waitKey(1) & 0xFF
    # لو اتدوس q...
    if k == ord("q"):
        # ...اخرج من اللوب
        break
    # لو اتدوس u (undo = تراجع)...
    elif k == ord("u"):
        # ...لو الـ pick متحدد، الأول نمسحه هو (لأنه آخر حاجة اتعملت)...
        if pick is not None:
            # ...نخليه None تاني
            pick = None
        # ...ولو ما فيش pick بس فيه خانات...
        elif cells:
            # ...نشيل آخر خانة من الليستة (pop)
            cells.pop()
    # لو اتدوس r (reset = ابدأ من الأول)...
    elif k == ord("r"):
        # ...نفضّي الخانات ونخلي الـ pick = None
        cells, pick = [], None
    # لو اتدوس s (save = حفظ)...
    elif k == ord("s"):
        # ...لازم الـ 9 خانات + الـ pick كلهم يكونوا متحددين قبل الحفظ...
        if len(cells) == 9 and pick is not None:
            # ...نحفظ القاموس {CELLS, PICK} في ملف xo_points.json (الـ "w" يعني كتابة وبيمسح القديم)
            json.dump({"CELLS": cells, "PICK": pick}, open(PTS_FILE, "w"))
            # نطبع إن الحفظ تم
            print("Saved %s" % PTS_FILE)
        # لو لسه ناقص نقط...
        else:
            # ...نقول للمستخدم يكمّل (ونعرض عمل كام من 10)
            print("Click all 10 points first (%d of 10 done)." % done)

# بعد ما نخرج من اللوب: نحرر الكاميرا عشان برامج تانية تعرف تستخدمها
cap.release()
# نقفل كل نوافذ OpenCV المفتوحة
cv2.destroyAllWindows()
