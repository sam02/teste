import json
import unittest
from unittest.mock import patch

import paho.mqtt.client as mqtt

from sensor_temperatura import (
    AplicacaoSensorTemperatura, ConfiguracaoMQTT, PublicadorMQTT, SensorTemperatura,
)


class TestSensor(unittest.TestCase):
    def test_limite_alerta(self):
        for t, esperado in [(29.99, False), (30, False), (30.01, True)]:
            with self.subTest(t=t):
                dados = json.loads(SensorTemperatura("teste", t, t).gerar_payload())
                self.assertEqual(dados["temperatura_c"], t)
                self.assertIs(dados["alerta_temp_alta"], esperado)


class TestPublicador(unittest.TestCase):
    def setUp(self):
        with patch.object(mqtt, "Client") as cliente:
            self.publicador = PublicadorMQTT(ConfiguracaoMQTT("localhost", 1883, "teste"))
            self.cliente = cliente.return_value
        self.cliente.loop_start.return_value = mqtt.MQTT_ERR_SUCCESS
        self.resultado = self.cliente.publish.return_value
        self.resultado.rc = mqtt.MQTT_ERR_SUCCESS

    def test_confirmacao(self):
        self.resultado.is_published.return_value = True
        self.publicador.publicar("leitura")
        self.cliente.publish.assert_called_once_with("teste", "leitura", qos=1)
        self.resultado.wait_for_publish.assert_called_once_with(timeout=10)

    def test_sem_confirmacao(self):
        self.resultado.is_published.return_value = False
        with self.assertRaises(TimeoutError):
            self.publicador.publicar("leitura")

    def test_fila_cheia(self):
        self.resultado.rc = mqtt.MQTT_ERR_QUEUE_SIZE
        with self.assertRaises(RuntimeError):
            self.publicador.publicar("leitura")
        self.resultado.wait_for_publish.assert_not_called()

    @patch("builtins.print")
    @patch("sensor_temperatura.time.sleep", side_effect=[None, None, KeyboardInterrupt])
    def test_recuperacao_e_encerramento(self, pausa, saida):
        self.cliente.is_connected.side_effect = [False, True, True]
        self.resultado.is_published.side_effect = [False, True]
        sensor = SensorTemperatura("teste", 31, 31)
        AplicacaoSensorTemperatura(sensor, self.publicador).executar()
        self.cliente.connect_async.assert_called_once_with("localhost", 1883)
        self.cliente.loop_start.assert_called_once()
        self.assertEqual(self.cliente.publish.call_count, 2)
        linhas = [c.args[0] for c in saida.call_args_list]
        self.assertEqual(sum(l.startswith("Publicado no tópico") for l in linhas), 1)
        self.cliente.disconnect.assert_called_once()
        self.cliente.loop_stop.assert_called_once()


class TestConfiguracao(unittest.TestCase):
    @patch("sys.argv", ["sensor_temperatura.py"])
    @patch("sensor_temperatura.AplicacaoSensorTemperatura")
    def test_hivemq_por_padrao(self, aplicacao):
        from sensor_temperatura import main

        main()
        config = aplicacao.call_args.args[1].configuracao
        self.assertEqual((config.broker, config.porta), ("broker.hivemq.com", 1883))
