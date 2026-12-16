"""Paho MQTT client manager with automatic reconnect and graceful broker-offline fallback."""
from __future__ import annotations

import json
import logging
from typing import Callable, Optional
import paho.mqtt.client as mqtt

from app.config import settings

logger = logging.getLogger("smart_toilet.mqtt")


class MQTTManager:
    def __init__(self) -> None:
        self.connected: bool = False
        self._client: Optional[mqtt.Client] = None
        self._on_telemetry_cb: Optional[Callable[[dict], None]] = None

    def start(self, on_telemetry: Callable[[dict], None]) -> None:
        self._on_telemetry_cb = on_telemetry
        if not settings.MQTT_ENABLED:
            logger.info("MQTT disabled via configuration.")
            return
        try:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="smart_toilet_backend")
            if settings.MQTT_USERNAME:
                client.username_pw_set(settings.MQTT_USERNAME, settings.MQTT_PASSWORD)
            client.on_connect = self._on_connect
            client.on_disconnect = self._on_disconnect
            client.on_message = self._on_message
            client.connect_async(settings.MQTT_BROKER_HOST, settings.MQTT_BROKER_PORT, keepalive=60)
            client.loop_start()
            self._client = client
            logger.info(
                "MQTT client started (broker=%s:%s)",
                settings.MQTT_BROKER_HOST,
                settings.MQTT_BROKER_PORT,
            )
        except Exception as exc:
            logger.warning("MQTT client could not initialize (%s); HTTP telemetry remains active.", exc)
            self.connected = False

    def stop(self) -> None:
        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self.connected = False

    def _on_connect(self, client, _userdata, _flags, reason_code, _properties=None) -> None:
        if reason_code == 0:
            self.connected = True
            topic = f"{settings.MQTT_TOPIC_PREFIX}/+/telemetry"
            client.subscribe(topic, qos=1)
            logger.info("MQTT connected and subscribed to %s", topic)
        else:
            self.connected = False
            logger.warning("MQTT connection failed with code %s", reason_code)

    def _on_disconnect(self, _client, _userdata, _flags, _reason_code, _properties=None) -> None:
        self.connected = False

    def _on_message(self, _client, _userdata, msg) -> None:
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
            parts = msg.topic.split("/")
            if "device_id" not in payload and len(parts) >= 3:
                payload["device_id"] = parts[1]
            payload["source"] = "mqtt"
            if self._on_telemetry_cb:
                self._on_telemetry_cb(payload)
        except Exception as exc:
            logger.error("Failed to process MQTT message on %s: %s", msg.topic, exc)

    def publish_command(self, device_id: str, command: dict) -> bool:
        if not self._client or not self.connected:
            return False
        topic = f"{settings.MQTT_TOPIC_PREFIX}/{device_id}/commands"
        try:
            self._client.publish(topic, json.dumps(command), qos=1)
            return True
        except Exception as exc:
            logger.warning("MQTT publish failed: %s", exc)
            return False


mqtt_manager = MQTTManager()

