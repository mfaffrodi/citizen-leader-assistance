#!/bin/bash
SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))")
cat > /home/ubuntu/citizen-leader-assistance/config/admin.yaml << EOF
super_admin:
  username: admin
  password: "GantiSaatSetup!"

google_oauth:
  client_id: ""
  client_secret: ""
  redirect_uri: "https://wargakita.ndstudio.id/api/auth/google/callback"

app:
  domain: "wargakita.ndstudio.id"
  secret_key: "${SECRET}"
  api_port: 8788

composio:
  bin: "/home/ubuntu/.composio/composio"
EOF
chmod 600 /home/ubuntu/citizen-leader-assistance/config/admin.yaml
echo "Config created at config/admin.yaml"
