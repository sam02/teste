# Sensor de Temperatura com MQTT (POO em Python)

Aplicação orientada a objeto que simula um sensor de temperatura, publica leituras em um tópico MQTT e emite alerta para temperaturas acima de 30°C.

## Estrutura

- `ConfiguracaoMQTT`: dados de conexão do broker.
- `SensorTemperatura`: simula leitura e monta payload JSON.
- `PublicadorMQTT`: encapsula conexão e publicação MQTT.
- `AplicacaoSensorTemperatura`: executa ciclo de leitura/publicação.

## Como executar

1. Crie um ambiente virtual (opcional):

```bash
python -m venv .venv
source .venv/bin/activate
```

2. Instale dependências:

```bash
pip install -r requirements.txt
```

3. Execute:

```bash
python sensor_temperatura.py
```

Por padrão, o sensor usa o broker público do HiveMQ em `broker.hivemq.com`, porta `1883`, tópico `casa/sala/temperatura`.
A porta 1883 não usa TLS. Envie apenas dados de teste, pois qualquer pessoa pode assinar o tópico.


## Alerta de temperatura

O payload enviado agora inclui o campo `alerta_temp_alta`. Quando a leitura ultrapassa `30.0°C`, esse campo fica `true` e uma mensagem de alerta é exibida no terminal.

## Desenvolvimento local e testes

Com as dependências instaladas, execute `python -m unittest -v`. Os testes
usam um cliente MQTT simulado e dispensam acesso à rede.

Para testar a entrega real, inicie um broker MQTT local e ajuste a porta
conforme necessário. Por exemplo, com Mosquitto instalado, execute
`mosquitto -p 18884` e, em outro terminal, rode:

```bash
python sensor_temperatura.py --broker 127.0.0.1 --porta 18884
```

Para conferir as leituras em outro terminal, use
`mosquitto_sub -h 127.0.0.1 -p 18884 -t casa/sala/temperatura -q 1`.
Encerre com Ctrl+C. Sem argumentos o sensor usa o broker público.

O cliente Paho processa a rede em segundo plano e tenta reconectar com
intervalos crescentes de 1 a 30 segundos. Enquanto estiver desconectado,
o sensor pausa as leituras. A fila comporta até 10 mensagens.
Cada publicação aguarda até 10 segundos pela confirmação do broker.
Após esse prazo, a aplicação informa a falta de confirmação e continua.
A mensagem ainda pode chegar depois. Com QoS 1 pode haver duplicatas.
