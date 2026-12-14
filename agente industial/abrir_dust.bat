@echo off
rem Liga a Dust AI e abre a tela da equipe no navegador (pede a senha se o login de 7 dias acabou).
rem Para desligar, feche esta janela. O atalho "Dust AI" da area de trabalho aponta para este arquivo.
cd /d "%~dp0"
title Dust AI
set ENDERECO=http://127.0.0.1:8000/equipe

rem Ja estava ligada (clicou de novo no atalho): so abre o navegador.
curl -s -o nul http://127.0.0.1:8000/api/status && (start "" %ENDERECO% & exit /b)

echo Dust AI ligada. Para desligar, feche esta janela.
echo.
rem Abre o navegador assim que o servidor responder (tenta por ate 30 s).
start "" /b cmd /c "for /l %%i in (1,1,30) do (curl -s -o nul http://127.0.0.1:8000/api/status && (start %ENDERECO% & exit) & ping -n 2 127.0.0.1 >nul)"
.venv\Scripts\python app.py
echo.
echo A Dust AI parou. Se apareceu um erro acima, mande para o Claude.
pause
