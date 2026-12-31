#!/bin/bash
# Run in the VM with sudo: install Nginx and deploy the shared page and config.
# Expects index.html and nginx.conf next to this script. Does not upgrade other packages.
set -euo pipefail
cd "$(dirname "$0")"

sha256sum -c - <<'EOF'
7a303135d547283065657909a776bdc3bde0564c189147a931e397fc8a43fd9b  index.html
f9ea18ab08eecbdb028a5f83a356d64f8ed239b482d432c9c304d26b0e68ddab  nginx.conf
EOF

DEBIAN_FRONTEND=noninteractive apt-get install -y --no-upgrade nginx sysbench curl

cp -n /etc/nginx/nginx.conf /etc/nginx/nginx.conf.original
install -m 644 index.html /var/www/html/index.html
install -m 644 nginx.conf /etc/nginx/nginx.conf
nginx -t
systemctl enable nginx
systemctl restart nginx

echo "--- check ---"
sha256sum /var/www/html/index.html /etc/nginx/nginx.conf
dpkg-query -W nginx sysbench curl
echo "nginx: $(systemctl is-active nginx)"
curl -fsS -o /dev/null -w 'http=%{http_code} bytes=%{size_download}\n' --max-time 10 http://127.0.0.1/
echo "STEP B DONE"
