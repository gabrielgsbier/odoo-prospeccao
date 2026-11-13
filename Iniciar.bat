@echo off
rem Abre a tela da prospeccao no navegador. Feche esta janela para parar.
cd /d "%~dp0"
title Prospeccao
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 app.py
    goto fim
)
where python >nul 2>nul
if %errorlevel%==0 (
    python app.py
    goto fim
)
echo.
echo Python nao encontrado. Instale em https://www.python.org/downloads/
echo (marque "Add python.exe to PATH" na instalacao) e abra este arquivo de novo.
echo.
pause
:fim
