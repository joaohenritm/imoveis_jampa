@echo off
cd /d "%~dp0"
echo Atualizando a base. Leva cerca de 35 minutos. Nao feche esta janela.
copy /y dados\imoveis.db dados\imoveis_backup.db >nul
python -u coletar.py > dados\coleta_ultima.log 2>&1
if errorlevel 1 (echo Deu erro. Veja dados\coleta_ultima.log) else (echo Base atualizada.)
pause
