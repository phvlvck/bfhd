import telebot
import requests
import json
import time

# ========== إعدادات البوت ==========
TOKEN = "7139975054:AAGdWZWjN8cRYVGpzUmyuNzf6UPf1eU2FQE"  # استبدله بتوكن البوت الخاص بك
bot = telebot.TeleBot(TOKEN)

# ========== بيانات الحساب الثابتة ==========
MSISDN = "7801447160"
PASSWORD = "12345Ssaefz"
NAME = "سيف"

# ========== حالة المستخدمين ==========
active_loops = {}
user_data = {}

# ========== هيدرات الطلبات الأساسية ==========
BASE_HEADERS = {
    'User-Agent': "okhttp/4.11.0",
    'Connection': "Keep-Alive",
    'Accept-Encoding': "gzip",
    'Skel-Accept-Language': "ar",
    'Skel-Platform': "Android",
    'Skel-OS-Version': "11",
    'Skel-Fix-Version': "6.5.0",
    'Skel-Installation-Id': "3e73851ccf1f10414cc767af41a1deec7b1a8ca6",
    'Content-Type': "application/json; charset=UTF-8"
}

# ========== دوال API ==========
def login():
    url = "https://mw-mobileapp.iq.zain.com/api/user/login"
    payload = {"msisdn": MSISDN, "password": PASSWORD}
    resp = requests.post(url, data=json.dumps(payload), headers=BASE_HEADERS)
    print("🔐 تسجيل الدخول:\n" + resp.text)
    return resp

def delete_account(token):
    url = "https://mw-mobileapp.iq.zain.com/api/user/delete"
    headers = BASE_HEADERS.copy()
    headers['Authorization'] = f"Bearer {token}"
    resp = requests.delete(url, headers=headers)
    print("🗑️ حذف الحساب:\n" + resp.text)
    return resp

def pre_registration_check():
    url = "https://mw-mobileapp.iq.zain.com/api/v2/number/pre-registration-check"
    params = {'msisdn': MSISDN}
    resp = requests.get(url, params=params, headers=BASE_HEADERS)
    print("📋 فحص ما قبل التسجيل:\n" + resp.text)
    return resp

def request_otp():
    url = "https://mw-mobileapp.iq.zain.com/api/otp/request"
    payload = {"msisdn": MSISDN}
    resp = requests.post(url, data=json.dumps(payload), headers=BASE_HEADERS)
    print("📩 طلب OTP:\n" + resp.text)
    return resp

def confirm_otp(code):
    url = "https://mw-mobileapp.iq.zain.com/api/otp/confirm"
    payload = {"code": code, "msisdn": MSISDN}
    resp = requests.post(url, data=json.dumps(payload), headers=BASE_HEADERS)
    print("🔐 تأكيد OTP:\n" + resp.text)
    return resp

def create_account(otp_confirmation):
    url = "https://mw-mobileapp.iq.zain.com/api/user/create"
    payload = {
        "msisdn": MSISDN,
        "name": NAME,
        "otp_confirmation": otp_confirmation,
        "password": PASSWORD,
        "referral_user_id": ""
    }
    resp = requests.post(url, data=json.dumps(payload), headers=BASE_HEADERS)
    print("🆕 إنشاء الحساب:\n" + resp.text)
    return resp

# ========== الدورة الرئيسية (حذف + إنشاء) ==========
def run_cycle(chat_id):
    if not active_loops.get(chat_id):
        return

    try:
        print("\n" + "="*40)
        print("🔄 بدء دورة جديدة (تسجيل دخول -> حذف -> إنشاء)")
        bot.send_message(chat_id, "🔄 بدء دورة جديدة...")

        # 1. تسجيل الدخول (الحساب موجود)
        resp = login()
        login_data = resp.json()
        if login_data.get("status") != "success":
            bot.send_message(chat_id, "❌ فشل تسجيل الدخول. تأكد من أن الحساب موجود.")
            active_loops[chat_id] = False
            return

        access_token = login_data["data"]["access_token"]
        user_data[chat_id] = {'access_token': access_token}
        bot.send_message(chat_id, "✅ تم تسجيل الدخول.")

        # 2. حذف الحساب
        resp = delete_account(access_token)
        bot.send_message(chat_id, f"🗑️ تم حذف الحساب (كود {resp.status_code})")

        # 3. فحص التسجيل
        resp = pre_registration_check()
        bot.send_message(chat_id, "📋 فحص التسجيل: الرقم متاح.")

        # 4. طلب OTP لأول مرة
        resp = request_otp()
        bot.send_message(chat_id, "📩 تم إرسال رمز التحقق. انتظر...")

        # 5. طلب الرمز من المستخدم
        msg = bot.send_message(chat_id, "✏️ أدخل رمز التحقق الذي وصلك:")
        bot.register_next_step_handler(msg, process_otp)

    except Exception as e:
        print(f"⚠️ خطأ في run_cycle: {e}")
        bot.send_message(chat_id, "⚠️ حدث خطأ، جاري إعادة المحاولة...")
        time.sleep(3)
        if active_loops.get(chat_id):
            run_cycle(chat_id)

# ========== معالجة رمز التحقق ==========
def process_otp(message):
    chat_id = message.chat.id
    if not active_loops.get(chat_id):
        return

    otp_code = message.text.strip()
    print(f"📥 المستخدم أدخل الرمز: {otp_code}")
    bot.send_message(chat_id, "🔐 جاري تأكيد الرمز...")

    resp = confirm_otp(otp_code)
    confirm_data = resp.json()

    if confirm_data.get("status") != "success":
        # فشل التأكيد (غالباً انتهاء صلاحية أو خطأ)
        error_msg = confirm_data.get("error", {}).get("message", "رمز غير صالح")
        bot.send_message(chat_id, f"❌ فشل التأكيد: {error_msg}\nجاري طلب رمز جديد...")
        print(f"❌ فشل تأكيد OTP: {resp.text}")

        # نطلب OTP جديد فوراً ونسأل المستخدم مرة أخرى
        resp = request_otp()
        if resp.json().get("status") == "success":
            msg = bot.send_message(chat_id, "📩 رمز جديد أُرسل. أدخله الآن:")
            bot.register_next_step_handler(msg, process_otp)
        else:
            bot.send_message(chat_id, "⚠️ فشل طلب رمز جديد. أعد المحاولة لاحقاً.")
            time.sleep(3)
            if active_loops.get(chat_id):
                run_cycle(chat_id)
    else:
        # نجاح التأكيد
        otp_confirmation = confirm_data["data"]["confirmation"]
        print(f"✅ confirmation: {otp_confirmation}")
        bot.send_message(chat_id, "✅ تم تأكيد الرمز.")

        # إنشاء الحساب
        resp = create_account(otp_confirmation)
        create_data = resp.json()
        if create_data.get("status") == "success":
            print("🎉 تم إنشاء الحساب بنجاح!")
            bot.send_message(chat_id, "🎉 تم إنشاء الحساب بنجاح! جاري إعادة الدورة...")
        else:
            bot.send_message(chat_id, f"⚠️ فشل إنشاء الحساب: {resp.text}")

        time.sleep(2)
        # بدء دورة جديدة كاملة (حذف الحساب الذي أنشأناه للتو)
        run_cycle(chat_id)

# ========== أوامر البوت ==========
@bot.message_handler(commands=['start'])
def start_command(message):
    chat_id = message.chat.id
    active_loops[chat_id] = True
    user_data[chat_id] = {}
    print("🚀 بدء الحلقة للمستخدم", chat_id)
    bot.send_message(chat_id, "🚀 تم تشغيل الحذف وإعادة الإنشاء المتكرر.\nاستخدم /stop للإيقاف.")
    run_cycle(chat_id)

@bot.message_handler(commands=['stop'])
def stop_command(message):
    chat_id = message.chat.id
    active_loops[chat_id] = False
    print("⏹️ إيقاف الحلقة للمستخدم", chat_id)
    bot.send_message(chat_id, "⏹️ تم إيقاف الحلقة.")

@bot.message_handler(func=lambda m: m.text == "ابدأ")
def start_ar(message):
    start_command(message)

@bot.message_handler(func=lambda m: m.text == "توقف")
def stop_ar(message):
    stop_command(message)

# ========== تشغيل البوت ==========
print("🤖 البوت قيد التشغيل...")
bot.polling(none_stop=True)