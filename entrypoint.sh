#!/bin/bash
set -e

# Must run as root — iptables requires NET_ADMIN
if [ "$(id -u)" != "0" ]; then
    echo "ERROR: entrypoint must start as root to apply firewall rules" >&2
    exit 1
fi

echo "Applying egress firewall rules..."
iptables -F OUTPUT
iptables -A OUTPUT -o lo -j ACCEPT
iptables -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -m conntrack --ctstate NEW -j DROP
echo "Egress locked."

echo "Dropping to mcpuser (uid 1001)..."
exec gosu mcpuser python mcpserver.py    # privilege drop + exec — PID 1 is now mcpuser
