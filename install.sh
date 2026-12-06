#!/usr/bin/env bash
set -e

INSTALL_DIR="/opt/xui-bot"
SERVICE_NAME="xui-bot.service"
SYSTEMD_PATH="/etc/systemd/system/${SERVICE_NAME}"
CLI_BIN="/usr/local/bin/xui-bot"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

print_banner() {
    echo -e "${CYAN}${BOLD}"
    echo "╭──────────────────────────────────────────────────────────╮"
    echo "│    ⚡ 3x-ui Telegram Store, Mini App & SSL Installer     │"
    echo "╰──────────────────────────────────────────────────────────╯"
    echo -e "${NC}"
}

check_root() {
    if [ "$EUID" -ne 0 ]; then
        echo -e "${RED}خطا: لطفاً این اسکریپت را با دسترسی root (یا با sudo) اجرا کنید.${NC}"
        exit 1
    fi
}

check_os() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        case "$ID" in
            ubuntu|debian)
                ;;
            *)
                echo -e "${YELLOW}هشدار: سیستم‌عامل ($NAME) رسماً تست نشده است (پیشنهاد: Ubuntu / Debian 20.04+).${NC}"
                ;;
        esac
    fi
}

install_packages() {
    echo -e "\n${BLUE}در حال بررسی و نصب پیش‌نیازهای سیستم...${NC}"
    apt-get update -qq
    apt-get install -y -qq python3 python3-venv python3-pip curl git nginx openssl
    echo -e "${GREEN}پیش‌نیازها نصب شدند.${NC}"
}

prompt_config() {
    echo -e "\n${CYAN}${BOLD}--- تنظیمات اولیه ربات و وب‌اپ ---${NC}"

    while true; do
        read -rp "1. توکن ربات تلگرام (از @BotFather): " BOT_TOKEN
        if [[ -n "$BOT_TOKEN" && "$BOT_TOKEN" == *":"* ]]; then
            break
        fi
        echo -e "${RED}توکن نامعتبر است (فرمت صحیح: 123456:ABC-DEF).${NC}"
    done

    while true; do
        read -rp "2. شناسه عددی ادمین اصلی (Super Admin Telegram ID): " SUPER_ADMIN_ID
        if [[ "$SUPER_ADMIN_ID" =~ ^[0-9]+$ && "$SUPER_ADMIN_ID" -gt 0 ]]; then
            break
        fi
        echo -e "${RED}شناسه نامعتبر است! فقط عدد صحیح مثبت مجاز است.${NC}"
    done

    while true; do
        read -rp "3. آدرس کامل پنل 3x-ui (مثال: https://host:port/basepath): " PANEL_URL
        PANEL_URL="${PANEL_URL%/}"
        if [[ "$PANEL_URL" =~ ^https?:// ]]; then
            break
        fi
        echo -e "${RED}آدرس باید با http:// یا https:// شروع شود.${NC}"
    done

    read -rp "4. نام کاربری پنل (پیش‌فرض admin): " PANEL_USERNAME
    PANEL_USERNAME="${PANEL_USERNAME:-admin}"

    while true; do
        echo -n "5. رمز عبور پنل: "
        stty -echo
        read -r PANEL_PASSWORD
        stty echo
        echo ""
        if [ -n "$PANEL_PASSWORD" ]; then
            break
        fi
        echo -e "${RED}رمز عبور نمی‌تواند خالی باشد.${NC}"
    done

    read -rp "6. کد 2FA در صورت فعال بودن (اختیاری): " PANEL_LOGIN_SECRET

    read -rp "7. بررسی گواهی SSL/TLS پنل؟ (y/N - پیش‌فرض خیر): " VERIFY_SSL_INPUT
    if [[ "$VERIFY_SSL_INPUT" =~ ^[yY]$ ]]; then
        PANEL_VERIFY_SSL="true"
    else
        PANEL_VERIFY_SSL="false"
    fi

    read -rp "8. دامنه وب‌اپ تلگرام برای SSL خودکار (اختیاری، مثال: app.example.com): " WEBAPP_DOMAIN
    WEBAPP_DOMAIN="${WEBAPP_DOMAIN#https://}"
    WEBAPP_DOMAIN="${WEBAPP_DOMAIN#http://}"
    WEBAPP_DOMAIN="${WEBAPP_DOMAIN%/}"
}

deploy_files() {
    echo -e "\n${BLUE}در حال کپی فایل‌ها به ${INSTALL_DIR}...${NC}"
    mkdir -p "${INSTALL_DIR}"
    mkdir -p "${INSTALL_DIR}/data"
    mkdir -p "${INSTALL_DIR}/data/billing"
    mkdir -p "${INSTALL_DIR}/data/archive"

    CURRENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    if [ "$CURRENT_DIR" != "$INSTALL_DIR" ]; then
        cp -r "${CURRENT_DIR}/"* "${INSTALL_DIR}/" || true
        cp -r "${CURRENT_DIR}/".[!.]* "${INSTALL_DIR}/" 2>/dev/null || true
    fi

    echo -e "${BLUE}در حال ساخت محیط مجازی Python و نصب وابستگی‌ها...${NC}"
    if [ ! -d "${INSTALL_DIR}/.venv" ]; then
        python3 -m venv "${INSTALL_DIR}/.venv"
    fi

    "${INSTALL_DIR}/.venv/bin/pip" install --upgrade pip -q
    "${INSTALL_DIR}/.venv/bin/pip" install -r "${INSTALL_DIR}/requirements.txt" -q
    echo -e "${GREEN}محیط مجازی آماده شد.${NC}"
}

install_cli_command() {
    cat > "${CLI_BIN}" <<'EOF'
#!/usr/bin/env bash
exec /opt/xui-bot/.venv/bin/python /opt/xui-bot/scripts/cli.py "$@"
EOF
    chmod +x "${CLI_BIN}"
    echo -e "${GREEN}دستور مدیریتی CLI نصب شد: ${BOLD}xui-bot${NC}"
}

write_env_file() {
    echo -e "\n${BLUE}در حال نوشتن فایل تنظیمات (.env)...${NC}"
    cat > "${INSTALL_DIR}/.env" <<EOF
BOT_TOKEN=${BOT_TOKEN}
SUPER_ADMIN_ID=${SUPER_ADMIN_ID}
PANEL_URL=${PANEL_URL}
PANEL_USERNAME=${PANEL_USERNAME}
PANEL_PASSWORD=${PANEL_PASSWORD}
PANEL_LOGIN_SECRET=${PANEL_LOGIN_SECRET}
PANEL_VERIFY_SSL=${PANEL_VERIFY_SSL}
PANEL_TIMEOUT=15.0

DATABASE_URL=sqlite+aiosqlite:///data/bot.db
EXCEL_OUTPUT_DIR=data/billing
ARCHIVE_DIR=data/archive

WEBAPP_ENABLED=true
WEBAPP_HOST=127.0.0.1
WEBAPP_PORT=8787
WEBAPP_DOMAIN=${WEBAPP_DOMAIN}
WEBAPP_URL=

LOG_LEVEL=INFO
ENFORCER_INTERVAL_SECONDS=60
NOTIFY_INTERVAL_MINUTES=15
CLEANUP_INTERVAL_MINUTES=60
EOF

    chmod 600 "${INSTALL_DIR}/.env"
    echo -e "${GREEN}فایل .env با دسترسی 600 ذخیره شد.${NC}"
}

run_preflight_check() {
    echo -e "\n${BLUE}در حال تست اتصال زنده به پنل...${NC}"
    set +e
    SSL_FLAG=""
    if [ "$PANEL_VERIFY_SSL" = "true" ]; then
        SSL_FLAG="--verify-ssl"
    fi

    OUTPUT=$("${INSTALL_DIR}/.venv/bin/python" "${INSTALL_DIR}/scripts/preflight.py" \
        --url "$PANEL_URL" \
        --user "$PANEL_USERNAME" \
        --password "$PANEL_PASSWORD" \
        --secret "$PANEL_LOGIN_SECRET" \
        $SSL_FLAG)
    PREFLIGHT_STATUS=$?
    set -e

    if [ $PREFLIGHT_STATUS -eq 0 ]; then
        echo -e "${GREEN}$OUTPUT${NC}"
    elif [ $PREFLIGHT_STATUS -eq 2 ]; then
        echo -e "${YELLOW}$OUTPUT${NC}"
        read -rp "نسخه پنل خارج از نسخه‌های تست‌شده است. ادامه می‌دهید؟ (y/N): " CONT
        if [[ ! "$CONT" =~ ^[yY]$ ]]; then
            echo -e "${RED}نصب متوقف شد.${NC}"
            exit 1
        fi
    else
        echo -e "${RED}$OUTPUT${NC}"
        read -rp "اتصال ناموفق بود. اطلاعات ورود را دوباره وارد می‌کنید؟ (Y/n): " RETRY
        if [[ "$RETRY" =~ ^[nN]$ ]]; then
            echo -e "${YELLOW}نصب بدون تأیید اتصال ادامه می‌یابد.${NC}"
        else
            prompt_config
            write_env_file
            run_preflight_check
        fi
    fi
}

run_migrations() {
    echo -e "\n${BLUE}در حال اجرای مایگریشن‌های دیتابیس...${NC}"
    cd "${INSTALL_DIR}"
    "${INSTALL_DIR}/.venv/bin/alembic" upgrade head
    echo -e "${GREEN}دیتابیس آماده شد.${NC}"
}

setup_systemd() {
    echo -e "\n${BLUE}در حال راه‌اندازی سرویس systemd...${NC}"
    cp "${INSTALL_DIR}/xui-bot.service" "${SYSTEMD_PATH}"
    systemctl daemon-reload
    systemctl enable "${SERVICE_NAME}" -q
    systemctl restart "${SERVICE_NAME}"
    echo -e "${GREEN}سرویس ${SERVICE_NAME} فعال شد.${NC}"
}

setup_ssl_if_configured() {
    if [ -n "$WEBAPP_DOMAIN" ]; then
        echo -e "\n${BLUE}در حال دریافت گواهی SSL و تنظیم Nginx برای ${WEBAPP_DOMAIN}...${NC}"
        "${INSTALL_DIR}/.venv/bin/python" "${INSTALL_DIR}/scripts/cli.py" ssl "$WEBAPP_DOMAIN" || true
    fi
}

print_success() {
    echo -e "\n${GREEN}${BOLD}╭──────────────────────────────────────────────────────────╮${NC}"
    echo -e "${GREEN}${BOLD}│          ✅ نصب ربات با موفقیت به پایان رسید             │${NC}"
    echo -e "${GREEN}${BOLD}╰──────────────────────────────────────────────────────────╯${NC}"
    echo -e "شناسه ادمین اصلی: ${BOLD}${SUPER_ADMIN_ID}${NC}"
    echo -e "مسیر نصب: ${BOLD}${INSTALL_DIR}${NC}"
    echo -e "پنل CLI مدیریت سرور (SSL / دامنه / ریستارت): ${CYAN}${BOLD}xui-bot${NC}"
    echo -e "\nدر تلگرام دستور ${CYAN}${BOLD}/start${NC} و برای پنل مدیریت ${CYAN}${BOLD}/admin${NC} را بزنید.\n"
}

cmd_install() {
    print_banner
    check_root
    check_os
    install_packages
    prompt_config
    deploy_files
    install_cli_command
    write_env_file
    run_preflight_check
    run_migrations
    setup_systemd
    setup_ssl_if_configured
    print_success
}

cmd_update() {
    check_root
    echo -e "${BLUE}در حال به‌روزرسانی ربات...${NC}"
    systemctl stop "${SERVICE_NAME}" || true

    cd "${INSTALL_DIR}"
    if [ -d ".git" ]; then
        git pull || true
    fi

    "${INSTALL_DIR}/.venv/bin/pip" install -r requirements.txt -q
    "${INSTALL_DIR}/.venv/bin/alembic" upgrade head
    install_cli_command

    systemctl start "${SERVICE_NAME}"
    echo -e "${GREEN}ربات به‌روزرسانی و مجدداً راه‌اندازی شد.${NC}"
}

cmd_reconfigure() {
    check_root
    echo -e "${BLUE}تنظیم مجدد ربات...${NC}"
    prompt_config
    write_env_file
    run_preflight_check
    systemctl restart "${SERVICE_NAME}"
    setup_ssl_if_configured
    echo -e "${GREEN}تنظیمات اعمال و سرویس ری‌استارت شد.${NC}"
}

cmd_status() {
    "${INSTALL_DIR}/.venv/bin/python" "${INSTALL_DIR}/scripts/cli.py" status || systemctl status "${SERVICE_NAME}" --no-pager
    echo -e "\n${CYAN}--- لاگ‌های اخیر ---${NC}"
    journalctl -u "${SERVICE_NAME}" -n 20 --no-pager
}

cmd_ssl() {
    check_root
    "${INSTALL_DIR}/.venv/bin/python" "${INSTALL_DIR}/scripts/cli.py" ssl "$@"
}

cmd_cli() {
    "${INSTALL_DIR}/.venv/bin/python" "${INSTALL_DIR}/scripts/cli.py" "$@"
}

cmd_uninstall() {
    check_root
    echo -e "${RED}${BOLD}در حال حذف ربات از سرور...${NC}"

    if [ -f "${INSTALL_DIR}/data/bot.db" ]; then
        read -rp "بک‌آپ از دیتابیس (data/bot.db) ذخیره شود؟ (Y/n): " DO_BACKUP
        if [[ ! "$DO_BACKUP" =~ ^[nN]$ ]]; then
            BACKUP_FILE="/root/xui_bot_backup_$(date +%Y%m%d_%H%M%S).db"
            cp "${INSTALL_DIR}/data/bot.db" "$BACKUP_FILE"
            echo -e "${GREEN}فایل بک‌آپ در ${BACKUP_FILE} ذخیره شد.${NC}"
        fi
    fi

    read -rp "سرویس و پوشه ${INSTALL_DIR} حذف شوند؟ (y/N): " CONFIRM_DEL
    if [[ "$CONFIRM_DEL" =~ ^[yY]$ ]]; then
        systemctl stop "${SERVICE_NAME}" 2>/dev/null || true
        systemctl disable "${SERVICE_NAME}" 2>/dev/null || true
        rm -f "${SYSTEMD_PATH}" "${CLI_BIN}" /etc/nginx/sites-enabled/xui-bot /etc/nginx/sites-available/xui-bot
        systemctl daemon-reload
        systemctl reload nginx 2>/dev/null || true
        rm -rf "${INSTALL_DIR}"
        echo -e "${GREEN}حذف با موفقیت انجام شد.${NC}"
    else
        echo -e "${YELLOW}عملیات لغو شد.${NC}"
    fi
}

ACTION="${1:-install}"
shift || true

case "$ACTION" in
    install)
        cmd_install
        ;;
    update)
        cmd_update
        ;;
    reconfigure)
        cmd_reconfigure
        ;;
    status)
        cmd_status
        ;;
    ssl|domain)
        cmd_ssl "$@"
        ;;
    cli)
        cmd_cli "$@"
        ;;
    uninstall)
        cmd_uninstall
        ;;
    *)
        echo -e "${RED}دستور نامعتبر است.${NC}"
        echo "استفاده: $0 [install | update | reconfigure | status | ssl <domain> | cli | uninstall]"
        exit 1
        ;;
esac
