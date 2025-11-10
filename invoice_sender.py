import os
import time
import pyodbc
import requests
import json
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import logging
from logging.handlers import RotatingFileHandler
import cloudinary
import cloudinary.uploader
import cloudinary.api

file_handler = RotatingFileHandler(
    'invoice_sender.log',
    maxBytes=10*1024*1024,
    backupCount=5,
    encoding='utf-8'
)
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[file_handler, logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

CONFIG = {
    'DB_PATH': r'C:\Users\Mohamed Malek\المصدر.accdb',
    'DB_PASSWORD': 'HF58ab47',
    'INVOICES_FOLDER': r'C:\Users\Mohamed Malek\Downloads\invoices',
    'SENT_FOLDER': r'C:\Users\Mohamed Malek\Downloads\Sent',
    'API_USER_ID': 'wefwefwefwe',
    'API_SECRET': 'fwefwefwefew',
    'BOT_ID': 'fwefwefwefwef',
    'TOKEN_URL': 'https://api.sendpulse.com/oauth/access_token',
    'CONTACTS_URL': 'https://api.sendpulse.com/whatsapp/contacts',
    'GET_CONTACT_BY_PHONE_URL': 'https://api.sendpulse.com/whatsapp/contacts/getByPhone',
    'SEND_TEMPLATE_URL': 'https://api.sendpulse.com/whatsapp/contacts/sendTemplate',
    'COUNTRY_CODE': '+20',
    'WAIT_TIME': 3,
    'CLOUDINARY_CLOUD_NAME': 'wefwef',
    'CLOUDINARY_API_KEY': 'wefwefwef',
    'CLOUDINARY_API_SECRET': 'wefwefwefwefwef-nAil1VBg',
    'TEMPLATE_NAME': 'invoice_notifications',
}

cloudinary.config(
    cloud_name=CONFIG['CLOUDINARY_CLOUD_NAME'],
    api_key=CONFIG['CLOUDINARY_API_KEY'],
    api_secret=CONFIG['CLOUDINARY_API_SECRET']
)

_token_cache = {"token": None, "expires_at": 0}


def get_access_token(force_refresh=False):
    try:
        current_time = time.time()
        
        if (not force_refresh and _token_cache["token"] and current_time < _token_cache["expires_at"]):
            logger.debug("♻️ استخدام Token محفوظ")
            return _token_cache["token"]
        
        logger.info("🔑 جاري الحصول على Access Token جديد...")
        payload = {
            'grant_type': 'client_credentials',
            'client_id': CONFIG['API_USER_ID'],
            'client_secret': CONFIG['API_SECRET']
        }
        response = requests.post(CONFIG['TOKEN_URL'], json=payload, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            token = data.get('access_token')
            expires_in = data.get('expires_in', 3600)
            
            if token:
                _token_cache["token"] = token
                _token_cache["expires_at"] = current_time + expires_in - 300
                logger.info(f"✅ تم الحصول على Token بنجاح (صالح لـ {expires_in//60} دقيقة)")
                return token
            else:
                logger.error("❌ Token غير موجود في الاستجابة")
                return None
        else:
            logger.error(f"❌ فشل الحصول على Token: {response.status_code} - {response.text}")
            return None
            
    except Exception as e:
        logger.error(f"❌ خطأ في get_access_token: {e}", exc_info=True)
        return None


def clear_token_cache():
    global _token_cache
    _token_cache = {"token": None, "expires_at": 0}
    logger.info("🗑️ تم مسح Token Cache")


def get_db_connection():
    conn_str = (
        r'DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};'
        f'DBQ={CONFIG["DB_PATH"]};'
        f'PWD={CONFIG["DB_PASSWORD"]};'
    )
    return pyodbc.connect(conn_str)


def get_latest_invoice():
    try:
        logger.info("📊 جاري قراءة آخر فاتورة من قاعدة البيانات...")
        conn = get_db_connection()
        cursor = conn.cursor()
        query = """
            SELECT TOP 1
                c.[اسم العميل],
                c.[الهاتف بالمفتاح],
                c.[الهاتف],
                f.[رقم الفاتورة],
                f.[تاريخ أخذ المقاس]
            FROM الفواتير f
            INNER JOIN العملاء c ON f.[رقم العميل] = c.[رقم العميل]
            ORDER BY f.[رقم الفاتورة] DESC
        """
        cursor.execute(query)
        row = cursor.fetchone()
        if row:
            whatsapp = row[1] if row[1] else row[2]
            data = {
                'customer_name': row[0],
                'whatsapp': whatsapp,
                'invoice_number': row[3],
                'date': row[4]
            }
            cursor.close()
            conn.close()
            logger.info(f"✅ تم العثور على فاتورة: {data['invoice_number']}")
            return data
        else:
            cursor.close()
            conn.close()
            logger.warning("⚠️ لم يتم العثور على فواتير")
            return None
    except Exception as e:
        logger.error(f"❌ خطأ في قراءة قاعدة البيانات: {e}", exc_info=True)
        return None


def format_phone(phone):
    if not phone:
        return None
    phone_str = str(phone).strip()
    clean = ''.join(filter(lambda x: x.isdigit() or x == '+', phone_str))
    if not clean:
        return None
    if not clean.startswith('+'):
        if clean.startswith('0'):
            clean = CONFIG['COUNTRY_CODE'] + clean[1:]
        else:
            clean = CONFIG['COUNTRY_CODE'] + clean
    logger.debug(f"تنسيق الرقم: {phone} → {clean}")
    return clean


def get_or_create_contact(phone, token):
    try:
        formatted_phone = format_phone(phone)
        if not formatted_phone:
            logger.error(f"❌ رقم هاتف غير صالح: {phone}")
            return None
        
        logger.info("="*70)
        logger.info(f"🔍 جاري البحث عن Contact: {formatted_phone}")
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        params = {"bot_id": CONFIG['BOT_ID'], "phone": formatted_phone}
        
        get_response = requests.get(
            CONFIG['GET_CONTACT_BY_PHONE_URL'],
            headers=headers,
            params=params,
            timeout=15
        )
        
        logger.info(f"📊 GET Status: {get_response.status_code}")
        
        if get_response.status_code == 200:
            result = get_response.json()
            if result.get('success') and result.get('data'):
                contact_id = result['data'].get('id')
                if contact_id:
                    logger.info(f"✅ Contact موجود - ID: {contact_id}")
                    logger.info("="*70)
                    return contact_id
        
        logger.info("⚠️ Contact غير موجود - جاري الإنشاء...")
        
        create_payload = {"bot_id": CONFIG['BOT_ID'], "phone": formatted_phone}
        
        create_response = requests.post(
            CONFIG['CONTACTS_URL'],
            headers=headers,
            json=create_payload,
            timeout=15
        )
        
        logger.info(f"📊 CREATE Status: {create_response.status_code}")
        
        if create_response.status_code in [200, 201]:
            result = create_response.json()
            if result.get('success') and result.get('data'):
                contact_id = result['data'].get('id')
                if contact_id:
                    logger.info(f"✅ تم إنشاء Contact - ID: {contact_id}")
                    logger.info("="*70)
                    return contact_id
        
        if create_response.status_code == 400 and "already exists" in create_response.text.lower():
            logger.info("⚠️ Contact موجود فعلاً - جاري البحث في القائمة...")
            
            list_params = {"bot_id": CONFIG['BOT_ID']}
            
            list_response = requests.get(
                CONFIG['CONTACTS_URL'],
                headers=headers,
                params=list_params,
                timeout=15
            )
            
            logger.info(f"📊 LIST Status: {list_response.status_code}")
            
            if list_response.status_code == 200:
                result = list_response.json()
                if result.get('success') and result.get('data'):
                    contacts = result['data']
                    for contact in contacts:
                        if contact.get('phone') == formatted_phone:
                            contact_id = contact.get('id')
                            logger.info(f"✅ تم العثور على Contact في القائمة - ID: {contact_id}")
                            logger.info("="*70)
                            return contact_id
        
        logger.error("❌ فشل الحصول على Contact ID")
        logger.info("="*70)
        return None
        
    except Exception as e:
        logger.error(f"❌ خطأ في get_or_create_contact: {e}", exc_info=True)
        logger.info("="*70)
        return None


def upload_pdf_to_cloudinary(pdf_path, invoice_number):
    try:
        logger.info("="*70)
        logger.info(f"☁️ جاري رفع PDF إلى Cloudinary...")
        logger.info(f"   الملف: {os.path.basename(pdf_path)}")
        
        result = cloudinary.uploader.upload(
            pdf_path,
            resource_type="raw",
            public_id=f"invoices/invoice_{invoice_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            folder="invoices",
            overwrite=True,
            invalidate=True,
            tags=[f"invoice_{invoice_number}", "pdf"]
        )
        
        pdf_url = result['secure_url']
        logger.info(f"✅ تم رفع PDF بنجاح!")
        logger.info(f"   الرابط: {pdf_url}")
        logger.info("="*70)
        return pdf_url
        
    except Exception as e:
        logger.error(f"❌ خطأ في رفع PDF إلى Cloudinary: {e}", exc_info=True)
        return None


def send_whatsapp_template(phone, customer_name, invoice_number, pdf_url, retry_count=0):
    try:
        logger.info("="*70)
        logger.info("📤 بدء عملية إرسال Template Message")
        logger.info("="*70)

        token = get_access_token()
        if not token:
            logger.error("❌ فشل الحصول على Token")
            return False

        contact_id = get_or_create_contact(phone, token)
        if not contact_id:
            logger.error("❌ فشل الحصول على Contact ID")
            return False

        formatted_phone = format_phone(phone)
        logger.info(f"📱 الرقم المنسق: {formatted_phone}")
        logger.info(f"🆔 Contact ID: {contact_id}")
        logger.info(f"📋 Template: {CONFIG['TEMPLATE_NAME']}")

        payload = {
            "contact_id": contact_id,
            "template": {
                "name": CONFIG['TEMPLATE_NAME'],
                "language": {"code": "ar"},
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": customer_name},
                            {"type": "text", "text": str(invoice_number)},
                            {"type": "text", "text": pdf_url if pdf_url else "غير متوفر"}
                        ]
                    }
                ]
            }
        }

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        logger.info(f"📋 Payload: {json.dumps(payload, ensure_ascii=False, indent=2)}")
        logger.info("🚀 جاري إرسال Template...")
        
        response = requests.post(
            CONFIG['SEND_TEMPLATE_URL'],
            headers=headers,
            json=payload,
            timeout=30
        )

        logger.info(f"📊 Status Code: {response.status_code}")
        logger.info(f"📊 Response: {response.text}")

        if response.status_code == 401 and retry_count < 1:
            logger.warning("⚠️ Token منتهي الصلاحية - جاري المحاولة مرة أخرى...")
            clear_token_cache()
            time.sleep(1)
            return send_whatsapp_template(phone, customer_name, invoice_number, pdf_url, retry_count + 1)

        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                logger.info(f"🎉 تم إرسال Template بنجاح!")
                return True
            else:
                logger.error(f"❌ فشل الإرسال: {result}")
                return False
        else:
            logger.error(f"❌ فشل الإرسال - Status: {response.status_code}")
            return False

    except Exception as e:
        logger.error(f"❌ خطأ: {e}", exc_info=True)
        return False
    finally:
        logger.info("="*70)


def process_new_invoice(pdf_path):
    try:
        filename = os.path.basename(pdf_path)
        logger.info("\n" + "="*70)
        logger.info(f"📄 ملف جديد: {filename}")
        logger.info("="*70)

        time.sleep(CONFIG['WAIT_TIME'])

        invoice_data = get_latest_invoice()
        if not invoice_data:
            logger.error("❌ لم يتم العثور على بيانات فاتورة")
            return

        logger.info(f"✅ فاتورة: {invoice_data['invoice_number']}")
        logger.info(f"   العميل: {invoice_data['customer_name']}")
        logger.info(f"   الواتساب: {invoice_data['whatsapp']}")

        if not invoice_data['whatsapp']:
            logger.warning("⚠️ لا يوجد رقم واتساب!")
            return

        pdf_url = None
        if pdf_path and os.path.exists(pdf_path):
            pdf_url = upload_pdf_to_cloudinary(pdf_path, invoice_data['invoice_number'])

        success = send_whatsapp_template(
            phone=invoice_data['whatsapp'],
            customer_name=invoice_data['customer_name'],
            invoice_number=invoice_data['invoice_number'],
            pdf_url=pdf_url
        )

        if success:
            try:
                os.makedirs(CONFIG['SENT_FOLDER'], exist_ok=True)
                sent_path = os.path.join(CONFIG['SENT_FOLDER'], filename)
                
                if os.path.exists(sent_path):
                    os.remove(sent_path)
                
                os.rename(pdf_path, sent_path)
                logger.info(f"✅ تم نقل الملف إلى: {CONFIG['SENT_FOLDER']}")
            except Exception as e:
                logger.warning(f"⚠️ فشل نقل الملف: {e}")
                try:
                    os.remove(pdf_path)
                    logger.info(f"✅ تم حذف الملف")
                except:
                    pass
            
            log_sent_invoice(invoice_data['invoice_number'])
            logger.info("🎉 نجحت العملية!")
        else:
            logger.error("❌ فشلت العملية")

        logger.info("="*70 + "\n")

    except Exception as e:
        logger.error(f"❌ خطأ: {e}", exc_info=True)


def log_sent_invoice(invoice_number):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        query = """
            UPDATE الفواتير 
            SET [ملاحظات المقاس] = 'واتساب ' + ?
            WHERE [رقم الفاتورة] = ?
        """
        cursor.execute(query, (datetime.now().strftime('%Y-%m-%d %H:%M'), invoice_number))
        conn.commit()
        cursor.close()
        conn.close()
        logger.info("✅ تم تحديث قاعدة البيانات")
    except Exception as e:
        logger.warning(f"⚠️ فشل تحديث قاعدة البيانات: {e}")


class InvoiceHandler(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return
        if event.src_path.lower().endswith('.pdf'):
            process_new_invoice(event.src_path)


def test_cloudinary_connection():
    try:
        logger.info("🔍 اختبار اتصال Cloudinary...")
        cloudinary.api.ping()
        logger.info(f"✅ Cloudinary متصل!")
        return True
    except Exception as e:
        logger.error(f"❌ فشل الاتصال بـ Cloudinary: {e}")
        return False


def run_observer():
    logger.info("\n" + "="*70)
    logger.info("🚀 نظام إرسال الفواتير - WhatsApp Template Messages")
    logger.info("="*70)
    logger.info(f"📂 المجلد: {CONFIG['INVOICES_FOLDER']}")
    logger.info(f"🤖 Bot ID: {CONFIG['BOT_ID']}")
    logger.info(f"📋 Template: {CONFIG['TEMPLATE_NAME']}")
    logger.info("="*70)

    if not os.path.exists(CONFIG['DB_PATH']):
        logger.error("❌ قاعدة البيانات غير موجودة!")
        raise FileNotFoundError("Database not found")

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM العملاء")
        count = cursor.fetchone()[0]
        logger.info(f"\n✅ قاعدة البيانات: {count} عميل")
        cursor.close()
        conn.close()
    except Exception as e:
        logger.error(f"❌ فشل الاتصال بقاعدة البيانات: {e}")
        raise

    token = get_access_token()
    if token:
        logger.info("✅ SendPulse جاهز!")
    else:
        logger.error("❌ فشل SendPulse")

    logger.info("")
    if not test_cloudinary_connection():
        logger.warning("⚠️ Cloudinary غير متصل")

    os.makedirs(CONFIG['INVOICES_FOLDER'], exist_ok=True)
    os.makedirs(CONFIG['SENT_FOLDER'], exist_ok=True)

    logger.info("\n⏳ المراقبة نشطة... (Ctrl+C للإيقاف)")
    logger.info("="*70 + "\n")

    event_handler = InvoiceHandler()
    observer = Observer()
    observer.schedule(event_handler, CONFIG['INVOICES_FOLDER'], recursive=False)
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("\n⏸️ جاري الإيقاف...")
        observer.stop()
        observer.join()
        logger.info("👋 تم الإيقاف بنجاح\n")
        raise


def main():
    restart_delay = 30
    max_restarts = 10
    restart_count = 0
    
    while True:
        try:
            logger.info(f"🔄 محاولة التشغيل #{restart_count + 1}")
            run_observer()
            break
            
        except KeyboardInterrupt:
            logger.info("👋 تم الإيقاف بواسطة المستخدم")
            break
            
        except Exception as e:
            restart_count += 1
            logger.error(f"❌ خطأ فادح: {e}", exc_info=True)
            
            if restart_count >= max_restarts:
                logger.error(f"❌ تم الوصول للحد الأقصى من إعادة التشغيل ({max_restarts})")
                logger.error("❌ البرنامج سيتوقف - يرجى التحقق من السجلات")
                break
            
            logger.info(f"🔄 إعادة التشغيل خلال {restart_delay} ثانية... (محاولة {restart_count}/{max_restarts})")
            time.sleep(restart_delay)


if __name__ == "__main__":
    main()
