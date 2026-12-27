proxy_http_version 1.1;
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto https;
proxy_set_header Connection "";
proxy_buffering on;
# Setzt der Proxy selbst (security_headers.inc); sonst stünden sie doppelt in der Antwort
proxy_hide_header X-Content-Type-Options;
proxy_hide_header Referrer-Policy;
