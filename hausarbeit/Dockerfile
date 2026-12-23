FROM ghcr.io/home-assistant/base:3.24

RUN apk add --no-cache python3 py3-websockets tzdata

COPY app /app
WORKDIR /app

# with-contenv reicht Token und Zeitzone von Home Assistant an die App weiter.
CMD ["/command/with-contenv", "python3", "-u", "-m", "hausarbeit"]

LABEL \
    org.opencontainers.image.title="Hausarbeit" \
    org.opencontainers.image.description="Hausarbeit abhaken, erinnert werden und mit Punkten aufsteigen" \
    org.opencontainers.image.licenses="MIT"
