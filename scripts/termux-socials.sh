#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

[[ -n "${PREFIX:-}" && -d "$PREFIX" ]] || {
    echo "Этот скрипт нужно запускать внутри Termux на Android." >&2
    exit 1
}

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="$HOME/.socials-venv"
PGDATA="$PREFIX/var/lib/socials-postgres"
PG_LOG="$HOME/.socials-postgres.log"
APP_LOG="$HOME/.socials-app.log"
SYSTEM_MARKER="$HOME/.socials-termux-system-ready"
STATE_DIR="$HOME/.config/socials"
SECRET_FILE="$STATE_DIR/secret_key"
DB_NAME="socials"
DB_USER="postgres"
DB_PORT="5432"
APP_PORT="8000"

say() { printf '\n[Socials] %s\n' "$*"; }
die() { printf '\n[Socials] ОШИБКА: %s\n' "$*" >&2; exit 1; }

install_widget() {
    local shortcuts="$HOME/.shortcuts"
    mkdir -p "$shortcuts"
    cat > "$shortcuts/Socials" <<EOF
#!/data/data/com.termux/files/usr/bin/bash
bash "$PROJECT_DIR/scripts/termux-socials.sh"
EOF
    chmod +x "$shortcuts/Socials"
    say "Ярлык создан: $shortcuts/Socials"
    say "Установи Termux:Widget из того же источника, что и Termux, добавь виджет на главный экран и нажимай Socials."
}

if [[ "${1:-}" == "--install-widget" ]]; then
    install_widget
    exit 0
fi

command -v pkg >/dev/null 2>&1 || die "Не найдена команда pkg. Установи актуальный Termux."
cd "$PROJECT_DIR"

if [[ ! -f "$SYSTEM_MARKER" ]]; then
    say "Устанавливаю системные зависимости (при первом запуске это займёт время)..."
    pkg update -y
    pkg install -y python postgresql clang pkg-config libffi openssl python-cryptography git curl
    touch "$SYSTEM_MARKER"
fi

say "Подготавливаю Python-окружение..."
if [[ ! -x "$VENV_DIR/bin/python" ]]; then
    python -m venv --system-site-packages "$VENV_DIR"
fi

if [[ ! -f "$VENV_DIR/.socials-deps-installed" || "$PROJECT_DIR/requirements.txt" -nt "$VENV_DIR/.socials-deps-installed" ]]; then
    export CFLAGS="${CFLAGS:-} -I$PREFIX/include"
    export LDFLAGS="${LDFLAGS:-} -L$PREFIX/lib"
    "$VENV_DIR/bin/python" -m pip install -r "$PROJECT_DIR/requirements.txt"
    touch "$VENV_DIR/.socials-deps-installed"
fi

say "Проверяю PostgreSQL..."
mkdir -p "$(dirname "$PGDATA")"
if [[ ! -f "$PGDATA/PG_VERSION" ]]; then
    mkdir -p "$PGDATA"
    initdb -D "$PGDATA" -U "$DB_USER" --auth=trust --encoding=UTF8
fi

if ! pg_ctl -D "$PGDATA" status >/dev/null 2>&1; then
    pg_ctl -D "$PGDATA" -l "$PG_LOG" -o "-h 127.0.0.1 -p $DB_PORT" -w start
fi

if ! psql -h 127.0.0.1 -p "$DB_PORT" -U "$DB_USER" -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$DB_NAME'" | grep -q 1; then
    createdb -h 127.0.0.1 -p "$DB_PORT" -U "$DB_USER" "$DB_NAME"
fi

say "Готовлю локальный секрет сессии..."
mkdir -p "$STATE_DIR"
if [[ ! -s "$SECRET_FILE" ]]; then
    "$VENV_DIR/bin/python" -c 'import secrets; print(secrets.token_urlsafe(48))' > "$SECRET_FILE"
    chmod 600 "$SECRET_FILE"
fi

export ENVIRONMENT=development
export DEBUG=false
export HOST=127.0.0.1
export PORT="$APP_PORT"
export DB_HOST=127.0.0.1
export DB_PORT DB_NAME DB_USER
export DB_PASSWORD=""
export DB_POOL_MIN=1
export DB_POOL_MAX=4
export SECRET_KEY
SECRET_KEY="$(cat "$SECRET_FILE")"

say "Запускаю сервер..."
"$VENV_DIR/bin/python" "$PROJECT_DIR/main.py" >> "$APP_LOG" 2>&1 &
APP_PID=$!
trap 'kill "$APP_PID" 2>/dev/null || true' INT TERM EXIT

READY=0
for _ in $(seq 1 30); do
    if curl --silent --fail "http://127.0.0.1:$APP_PORT/" >/dev/null; then
        READY=1
        break
    fi
    if ! kill -0 "$APP_PID" 2>/dev/null; then
        tail -n 60 "$APP_LOG" >&2 || true
        die "Приложение завершилось при запуске. Лог: $APP_LOG"
    fi
    sleep 1
done

if [[ "$READY" -ne 1 ]]; then
    tail -n 60 "$APP_LOG" >&2 || true
    die "Сервер не ответил за 30 секунд. Лог: $APP_LOG"
fi

say "Готово: http://127.0.0.1:$APP_PORT"
say "Остановка: Ctrl+C в Termux. Данные PostgreSQL сохраняются между запусками."
if command -v termux-open-url >/dev/null 2>&1; then
    termux-open-url "http://127.0.0.1:$APP_PORT" >/dev/null 2>&1 || true
fi

wait "$APP_PID"
