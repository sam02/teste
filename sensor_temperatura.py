"""Aplicação orientada a objeto para sensor de temperatura com envio via MQTT."""

from __future__ import annotations

import argparse
import json
import random
import time
from dataclasses import dataclass
from datetime import datetime, timezone

import paho.mqtt.client as mqtt


@dataclass
class ConfiguracaoMQTT:
    broker: str
    porta: int
    topico: str
    client_id: str = "sensor-temperatura-001"
    qos: int = 1


class SensorTemperatura:
    """Simula leituras de um sensor de temperatura."""

    def __init__(
        self,
        sensor_id: str,
        temp_min: float = 18.0,
        temp_max: float = 32.0,
        limiar_alerta_c: float = 30.0,
    ) -> None:
        self.sensor_id = sensor_id
        self.temp_min = temp_min
        self.temp_max = temp_max
        self.limiar_alerta_c = limiar_alerta_c

    def ler_temperatura(self) -> float:
        """Retorna uma temperatura simulada em graus Celsius."""
        return round(random.uniform(self.temp_min, self.temp_max), 2)

    def gerar_dados(self) -> dict[str, str | float | bool]:
        """Gera os dados da leitura com metadados e status de alerta."""
        temperatura = self.ler_temperatura()
        return {
            "sensor_id": self.sensor_id,
            "temperatura_c": temperatura,
            "alerta_temp_alta": temperatura > self.limiar_alerta_c,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        }

    def gerar_payload(self) -> str:
        """Gera o payload JSON com metadados da leitura."""
        return json.dumps(self.gerar_dados(), ensure_ascii=False)


class PublicadorMQTT:
    """Encapsula o cliente MQTT para publicar mensagens."""

    def __init__(self, configuracao: ConfiguracaoMQTT) -> None:
        self.configuracao = configuracao
        self.cliente = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2, client_id=configuracao.client_id
        )
        self.cliente.reconnect_delay_set(min_delay=1, max_delay=30)
        self.cliente.max_queued_messages_set(10)

    def conectar(self) -> None:
        self.cliente.connect_async(self.configuracao.broker, self.configuracao.porta)
        codigo = self.cliente.loop_start()
        if codigo != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(mqtt.error_string(codigo))

    def conectado(self) -> bool:
        return self.cliente.is_connected()

    def publicar(self, mensagem: str) -> None:
        resultado = self.cliente.publish(self.configuracao.topico, mensagem, qos=self.configuracao.qos)
        if resultado.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(mqtt.error_string(resultado.rc))
        resultado.wait_for_publish(timeout=10)
        if not resultado.is_published():
            raise TimeoutError("Sem confirmação MQTT após 10 segundos")

    def desconectar(self) -> None:
        try:
            self.cliente.disconnect()
        finally:
            self.cliente.loop_stop()


class AplicacaoSensorTemperatura:
    """Orquestra leitura do sensor e envio periódico via MQTT."""

    def __init__(self, sensor: SensorTemperatura, publicador: PublicadorMQTT, intervalo_segundos: int = 5) -> None:
        self.sensor = sensor
        self.publicador = publicador
        self.intervalo_segundos = intervalo_segundos

    def executar(self) -> None:
        self.publicador.conectar()
        print("Iniciando sensor MQTT... (CTRL+C para parar)")

        try:
            while True:
                if not self.publicador.conectado():
                    print("Aguardando conexão MQTT...")
                    time.sleep(self.intervalo_segundos)
                    continue

                dados = self.sensor.gerar_dados()
                payload = json.dumps(dados, ensure_ascii=False)
                try:
                    self.publicador.publicar(payload)
                except (RuntimeError, TimeoutError) as erro:
                    print(f"Publicação sem confirmação: {erro}")
                else:
                    print(f"Publicado no tópico '{self.publicador.configuracao.topico}': {payload}")

                if dados["alerta_temp_alta"]:
                    print(
                        "⚠️ ALERTA: Temperatura acima de "
                        f"{self.sensor.limiar_alerta_c:.1f}°C "
                        f"(leitura atual: {dados['temperatura_c']}°C)."
                    )

                time.sleep(self.intervalo_segundos)
        except KeyboardInterrupt:
            print("\nEncerrando aplicação.")
        finally:
            self.publicador.desconectar()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--broker", default="broker.hivemq.com")
    parser.add_argument("--porta", type=int, default=1883)
    args = parser.parse_args()
    configuracao = ConfiguracaoMQTT(
        broker=args.broker,
        porta=args.porta,
        topico="casa/sala/temperatura",
    )

    sensor = SensorTemperatura(sensor_id="temp-001")
    publicador = PublicadorMQTT(configuracao)
    app = AplicacaoSensorTemperatura(sensor, publicador, intervalo_segundos=3)
    app.executar()


if __name__ == "__main__":
    main()
