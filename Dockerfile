FROM racket/racket:8.14-full
RUN apt-get update && apt-get install -y python3-pip && rm -rf /var/lib/apt/lists/*
RUN pip3 install --break-system-packages flask flask-cors gunicorn
WORKDIR /app
COPY server.py .
CMD ["gunicorn", "-b", "0.0.0.0:8080", "-w", "2", "server:app"]
