FROM nginx:1.30.9-alpine

COPY index.html /usr/share/nginx/html/index.html
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Development certificates are mounted read-only at runtime, never copied.
