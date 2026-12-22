#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

PROJECT_DIR="$(cd "$(dirname "\${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="$HOME/.socials-venv"
PGDATA="$PREFIX/var/lib/socials-postgres"
PG_LOG="$HOME/.socials-postgres.log"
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
    say "Установи приложение Termux:Widget из того же источника, что и Termux, добавь виджет на главный экран и нажимай Socials."
}

if [[ "\${1:-}" == "--install-widget" ]]; then
    [[ -n "\${PREFIX:-}" ]] || die "Этот скрипт предназначен для Termux на Android."
    install_widget
    exit 0
fi

[[ -n "\${PREFIX:-}" && -d "$PREFIX" ]] || die "Запускай скрипт внутри Termux на Android."
command -v pkg >/dev/null 2>&1 || die "Не найдена команда pkg. Установи актуальный Termux."

cd "$PROJECT_DIR"

say "Устанавливаю системные зависимости (при первом запуске это займёт время)..."
pkg update -y
pkg install -y python postgresql clang pkg-config libffi openssl python-cryptography git

say "Подготавливаю Python-окружение..."
if [[ ! -x "$VENV_DIR/bin/python" ]]; then
    python -m venv --system-site-packages "$VENV_DIR"
fi

if [[ ! -f "$VENV_DIR/.socials-deps-installed" || "$PROJECT_DIR/requirements.txt" -nt "$VENV_DIR/.socials-deps-installed" ]]; then
    export CFLAGS="\${CFLAGS:-} -I$PREFIX/include"
    export LDFLAGS="\${LDFLAGS:-} -L$PREFIX/lib"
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
export DB_PORT
export DB_NAME
export DB_USER
export DB_PASSWORD=""
export DB_POOL_MIN=1
export DB_POOL_MAX=4
export SECRET_KEY
SECRET_KEY="$(cat "$SECRET_FILE")"

say "Socials запускается. Открой http://127.0.0.1:$APP_PORT на этом телефоне."
say "Остановка: Ctrl+C в Termux. PostgreSQL останется запущенным для следующего старта."
if command -v termux-open-url >/dev/null 2>&1; then
    termux-open-url "http://127.0.0.1:$APP_PORT" >/dev/null 2>&1 || true
fi

exec "$VENV_DIR/bin/python" "$PROJECT_DIR/main.py"
