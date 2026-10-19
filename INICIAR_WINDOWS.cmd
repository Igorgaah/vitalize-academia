@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
  echo Instale o Python 3.12 ou superior com o launcher py antes de continuar.
  echo Depois execute este arquivo novamente.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv
  if errorlevel 1 goto falha
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto falha
echo.
echo Abra http://127.0.0.1:5000 no navegador.
echo Mantenha esta janela aberta enquanto usa o sistema.
echo Para encerrar, pressione Ctrl+C.
echo.
".venv\Scripts\python.exe" serve.py
pause
exit /b
:falha
echo Nao foi possivel preparar o ambiente. Confira o Python e a conexao com a internet.
pause
exit /b 1
