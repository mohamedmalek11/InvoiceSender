@echo off
chcp 65001 >nul
echo ========================================
echo  تثبيت خدمة إرسال الفواتير
echo ========================================
echo.

REM التحقق من صلاحيات المسؤول
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo ❌ يرجى تشغيل هذا الملف كمسؤول Administrator
    echo اضغط بزر الماوس الأيمن واختر "Run as administrator"
    pause
    exit /b 1
)

echo ✅ صلاحيات المسؤول متوفرة
echo.

REM تعيين المتغيرات
set "SCRIPT_DIR=%~dp0"
set "PYTHON_PATH=C:\Python311\python.exe"
set "SCRIPT_PATH=%SCRIPT_DIR%invoice_sender.py"
set "SERVICE_NAME=InvoiceSender"

echo 📂 مجلد البرنامج: %SCRIPT_DIR%
echo 🐍 مسار Python: %PYTHON_PATH%
echo 📄 مسار السكريبت: %SCRIPT_PATH%
echo.

REM التحقق من وجود Python
if not exist "%PYTHON_PATH%" (
    echo ❌ Python غير موجود في المسار المحدد
    echo يرجى تعديل المسار في السطر 17 من هذا الملف
    pause
    exit /b 1
)

echo ✅ Python موجود
echo.

REM التحقق من وجود السكريبت
if not exist "%SCRIPT_PATH%" (
    echo ❌ ملف invoice_sender.py غير موجود
    pause
    exit /b 1
)

echo ✅ ملف السكريبت موجود
echo.

REM تثبيت المكتبات
echo 📦 جاري تثبيت المكتبات المطلوبة...
"%PYTHON_PATH%" -m pip install --upgrade pip
"%PYTHON_PATH%" -m pip install -r "%SCRIPT_DIR%requirements.txt"

if %errorLevel% neq 0 (
    echo ❌ فشل تثبيت المكتبات
    pause
    exit /b 1
)

echo ✅ تم تثبيت المكتبات بنجاح
echo.

REM تحميل NSSM إذا لم يكن موجود
set "NSSM_PATH=%SCRIPT_DIR%nssm.exe"
if not exist "%NSSM_PATH%" (
    echo ⚠️ NSSM غير موجود
    echo يرجى تحميل nssm.exe من https://nssm.cc/download
    echo ووضعه في مجلد: %SCRIPT_DIR%
    pause
    exit /b 1
)

echo ✅ NSSM موجود
echo.

REM حذف الخدمة القديمة إن وجدت
echo 🗑️ التحقق من وجود خدمة قديمة...
"%NSSM_PATH%" stop "%SERVICE_NAME%" 2>nul
"%NSSM_PATH%" remove "%SERVICE_NAME%" confirm 2>nul
echo.

REM تثبيت الخدمة الجديدة
echo 🔧 جاري تثبيت الخدمة...
"%NSSM_PATH%" install "%SERVICE_NAME%" "%PYTHON_PATH%" "%SCRIPT_PATH%"

if %errorLevel% neq 0 (
    echo ❌ فشل تثبيت الخدمة
    pause
    exit /b 1
)

echo ✅ تم تثبيت الخدمة
echo.

REM إعدادات الخدمة
echo ⚙️ جاري ضبط إعدادات الخدمة...
"%NSSM_PATH%" set "%SERVICE_NAME%" AppDirectory "%SCRIPT_DIR%"
"%NSSM_PATH%" set "%SERVICE_NAME%" DisplayName "Invoice Sender - WhatsApp Automation"
"%NSSM_PATH%" set "%SERVICE_NAME%" Description "نظام إرسال الفواتير تلقائياً عبر WhatsApp"
"%NSSM_PATH%" set "%SERVICE_NAME%" Start SERVICE_AUTO_START
"%NSSM_PATH%" set "%SERVICE_NAME%" AppStdout "%SCRIPT_DIR%service_output.log"
"%NSSM_PATH%" set "%SERVICE_NAME%" AppStderr "%SCRIPT_DIR%service_error.log"
"%NSSM_PATH%" set "%SERVICE_NAME%" AppRotateFiles 1
"%NSSM_PATH%" set "%SERVICE_NAME%" AppRotateBytes 10485760

echo ✅ تم ضبط الإعدادات
echo.

REM تشغيل الخدمة
echo 🚀 جاري تشغيل الخدمة...
"%NSSM_PATH%" start "%SERVICE_NAME%"

if %errorLevel% neq 0 (
    echo ❌ فشل تشغيل الخدمة
    pause
    exit /b 1
)

echo.
echo ========================================
echo  🎉 تم التثبيت بنجاح!
echo ========================================
echo.
echo ✅ الخدمة تعمل الآن في الخلفية
echo ✅ سيتم تشغيلها تلقائياً عند بدء التشغيل
echo.
echo 📝 أوامر مفيدة:
echo    - إيقاف:    nssm stop %SERVICE_NAME%
echo    - تشغيل:    nssm start %SERVICE_NAME%
echo    - إعادة:    nssm restart %SERVICE_NAME%
echo    - الحالة:   nssm status %SERVICE_NAME%
echo    - حذف:      nssm remove %SERVICE_NAME% confirm
echo.
pause
