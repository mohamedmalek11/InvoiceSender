@echo off
chcp 65001 >nul
echo ========================================
echo  إزالة خدمة إرسال الفواتير
echo ========================================
echo.

net session >nul 2>&1
if %errorLevel% neq 0 (
    echo ❌ يرجى تشغيل هذا الملف كمسؤول
    pause
    exit /b 1
)

set "NSSM_PATH=%~dp0nssm.exe"
set "SERVICE_NAME=InvoiceSender"

echo 🛑 جاري إيقاف الخدمة...
"%NSSM_PATH%" stop "%SERVICE_NAME%"
timeout /t 2 /nobreak >nul

echo 🗑️ جاري حذف الخدمة...
"%NSSM_PATH%" remove "%SERVICE_NAME%" confirm

if %errorLevel% equ 0 (
    echo.
    echo ✅ تم حذف الخدمة بنجاح
) else (
    echo.
    echo ❌ فشل حذف الخدمة
)

echo.
pause
