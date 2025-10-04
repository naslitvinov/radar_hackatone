@echo off
chcp 65001 > nul
title RADAR News System

echo ========================================
echo    📡 RADAR NEWS COLLECTOR SYSTEM
echo ========================================
echo.
echo Доступные команды:
echo   1 - Автоматический сбор новостей
echo   2 - Тестирование селекторов
echo   3 - Запуск веб-приложения
echo.

set /p choice="Выберите команду (1/2/3): "

if "%choice%"=="1" (
    echo 🚀 Запуск автоматического сборщика новостей...
    python scripts\auto_collector.py
) else if "%choice%"=="2" (
    echo 🔍 Запуск тестирования селекторов...
    python find.py
) else if "%choice%"=="3" (
    echo 🌐 Запуск веб-приложения...
    python app.py
) else (
    echo ❌ Неверный выбор
)

pause