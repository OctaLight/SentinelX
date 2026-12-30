@echo off
setlocal
REM SentinelX Windows 启动入口：先检查上游更新并询问是否同步，再启动服务。
REM 用法：scripts\start.cmd [--check|--sync|-y]
REM 跳过检查：set SENTINELX_NO_CHECK=1

set "ROOT=%~dp0.."
set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY where py >nul 2>nul && set "PY=py"

if defined PY (
  %PY% "%ROOT%\scripts\sentinelx_startup.py" %*
  if errorlevel 1 exit /b 1
) else (
  echo [SentinelX] 未找到 Python，跳过上游检查并直接启动 1>&2
)

if defined SENTINELX_START_CMD (
  call %SENTINELX_START_CMD%
) else (
  where decepticon >nul 2>nul
  if not errorlevel 1 (
    decepticon
  ) else (
    echo [SentinelX] 未找到 decepticon CLI，改用 docker compose 启动核心栈
    docker compose --profile cli up -d
  )
)
endlocal
