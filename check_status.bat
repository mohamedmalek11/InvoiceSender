@echo off
chcp 65001 >nul
echo ========================================
echo  حالة خدمة إرسال الفواتير
echo ========================================
echo.

set "NSSM_PATH=%~dp0nssm.exe"
set "SERVICE_NAME=InvoiceSender"

if not exist "%NSSM_PATH%" (
    echo ❌ NSSM غير موجود
    pause
    exit /b 1
)

"%NSSM_PATH%" status "%SERVICE_NAME%"

echo.
echo ========================================
echo  آخر 20 سطر من السجل
echo ========================================
powershell -Command "Get-Content '%~dp0invoice_sender.log' -Tail 20 -Encoding UTF8"

echo.
pause
