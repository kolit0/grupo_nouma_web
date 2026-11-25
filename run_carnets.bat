@echo off
title Sistema de Gestion de Carnets Nouma (Identiti)
echo =========================================================
echo    Iniciando Servidor de Carnets Nouma (Identiti)
echo =========================================================
echo.
cd /d "%~dp0Crud-Nouma\Crud-Nouma"
if exist ".venv\Scripts\python.exe" (
    echo Usando entorno virtual .venv...
    echo.
    echo Servidor activo en:
    echo   -> http://localhost:8000/
    echo   -> http://localhost:8000/lista-de-empleados/
    echo.
    echo Presione Ctrl + C para detener el servidor.
    echo =========================================================
    echo.
    ".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
) else (
    echo Usando Python del sistema...
    python manage.py runserver 127.0.0.1:8000
)
pause
