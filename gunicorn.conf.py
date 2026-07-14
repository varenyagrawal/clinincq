# Gunicorn configuration for clinic queue
# SSE requires worker-class=gthread or gevent (not the default sync worker)
# because sync workers hold one thread per request and SSE connections are long-lived.
workers = 2
worker_class = "gthread"
threads = 4
bind = "127.0.0.1:8000"
timeout = 120
keepalive = 5
accesslog = "/var/log/clinic_queue/access.log"
errorlog  = "/var/log/clinic_queue/error.log"
loglevel  = "info"
