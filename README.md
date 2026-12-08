# Proyecto_EOII
# 🤖 Sistema Multiprotocolo de Supervisión de un Robot AGV

![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white)
![Protocolos](https://img.shields.io/badge/Protocolos-UDP%20%7C%20TCP%20%7C%20MQTT%20%7C%20OPC%20UA-brightgreen)
![SCADA](https://img.shields.io/badge/SCADA-Ignition%208.1-orange)
![UPV](https://img.shields.io/badge/UPV-ETSINF%20%7C%20GIIROB-red)

Trabajo práctico integrador de la asignatura **Entornos Operativos para Robótica e Informática Industrial (EOII)** del Grado en Ingeniería en Informática Industrial y Robótica (ETSINF - Universitat Politècnica de València).

El proyecto implementa en Python la cadena completa de comunicaciones industriales de una celda de fabricación flexible con un vehículo guiado autónomo (**`ROBOT_AGV_01`**), integrando protocolos desde nivel de campo hasta supervisión SCADA en tiempo real.

---

## 🏗️ Arquitectura y Flujo de Datos

Cada medida generada por el robot recorre la siguiente cadena de comunicaciones en bucle cerrado (con IP fija `127.0.0.1` y puertos configurables por línea de comandos):

    [1. Sensor AGV] ──(UDP :3000)──▶ [2. Gateway Bridge] ◀──(TCP :5000)──▶ [3. Servidor Control]
                                            │         │
                         ┌──────────────────┘         └──────────────────┐
                         ▼ (MQTT :1883)                                  ▼ (OPC UA :4840)
                [4. Bróker Mosquitto]                           [5. Servidor OPC UA]
                         │                                               │
                         ▼ (sub '+')                                     ▼ (Cliente OPC UA)
                [Monitor MQTT]                                  [6. Ignition SCADA / HMI]

1. **Generación de telemetría (`UDP`):** `app_udp_sensor.py` simula el estado físico del AGV (posición X/Y, batería, temperatura de motor y estado operativo) y emite tramas JSON cada `0.5 s`. Opcionalmente envía una copia al driver UDP de Ignition (`:3001`).
2. **Pasarela de integración (`Bridge`):** `app_gateway_bridge.py` recibe los datagramas UDP y actúa como nodo central de reparto manteniendo conexiones persistentes con el resto de servicios.
3. **Decisión de control (`TCP concurrente`):** El *bridge* reenvía cada trama JSON terminada en `\n` al servidor `app_tcp_concurrency.py` (un hilo `threading.Thread` por cliente) y espera su `ACK` con el veredicto (`server_status`).
4. **Difusión Pub/Sub (`MQTT`):** El *bridge* incorpora `server_status` a la trama y la publica con `QoS 1` en `planta1/celda1/robots/telemetria`. El monitor `app_mqtt_pubsub.py` se suscribe mediante el comodín `+` (`planta1/celda1/robots/+`) y alerta de las alarmas.
5. **Modelado de datos (`OPC UA`):** El *bridge* actualiza las variables del nodo `Robot1` en `app_opcua_server.py`, mientras que `app_opcua_client.py` simula la temperatura ambiente en `PlantaIndustrial.Temperatura`.
6. **Supervisión (`Ignition SCADA`):** Ignition se conecta como cliente OPC UA al servidor Python para mostrar históricos, indicadores y alarmas en la pantalla HMI.

---

## ⚙️ Reglas de Control y Estados

El servidor TCP evalúa cada trama recibida aplicando las siguientes reglas por orden de prioridad:

| Condición | `server_status` devuelto | Descripción |
| :--- | :--- | :--- |
| `temp_motor > 40.0` | `ALARM_HIGH_TEMP` | Sobretemperatura de motor (prioritaria) |
| `battery < 20.0` | `ALARM_LOW_BATTERY` | Batería baja: requiere estación de carga |
| *En otro caso* | `NORMAL` | Operación dentro de parámetros nominales |
| *Fallo TCP / NACK* | `SIN_EVALUAR` | Asignado por el *bridge* si el servidor TCP no responde |

---

## 📁 Estructura del Repositorio

| Módulo | Descripción | Puerto por defecto |
| :--- | :--- | :---: |
| `app_udp_sensor.py` | Simulador del robot AGV y emisor de telemetría JSON por UDP | `3000` (y `3001` SCADA) |
| `app_gateway_bridge.py` | Pasarela central multiprotocolo (`UDP → TCP → MQTT → OPC UA`) | Escucha en `3000` |
| `app_tcp_concurrency.py` | Servidor de control TCP concurrente (un hilo por cliente) | `5000` |
| `app_mqtt_pubsub.py` | Publicador de prueba y monitor suscriptor con comodín `+` | `1883` (Mosquitto) |
| `app_opcua_server.py` | Servidor OPC UA síncrono (`asyncua.sync`) con nodos `Robot1` y `PlantaIndustrial` | `4840` |
| `app_opcua_client.py` | Cliente OPC UA simulador de temperatura ambiente y lector de estado | `4840` |

---

## 🛠️ Requisitos e Instalación

- **Python 3.11+**
- **Bróker MQTT:** Eclipse Mosquitto ejecutándose localmente en el puerto `1883`.
- **SCADA:** Ignition 8.1 (Gateway + Designer).
- **Dependencias Python:**

      pip install paho-mqtt asyncua

---

## 🚀 Puesta en Marcha

Para levantar el sistema completo, arranca cada servicio en una terminal independiente siguiendo el orden lógico del flujo de datos (primero servidores/bróker, después pasarela y por último emisores):

    # 0. Bróker MQTT Mosquitto
    mosquitto -p 1883

    # 1. Servidor OPC UA
    python app_opcua_server.py --port 4840 --runtime 0

    # 2. Servidor de control TCP concurrente
    python app_tcp_concurrency.py --port 5000 --num-iter 0

    # 3. Monitor suscriptor MQTT
    python app_mqtt_pubsub.py --mode sub --num-iter 0

    # 4. Pasarela de integración (Gateway Bridge)
    python app_gateway_bridge.py --udp-port 3000 --tcp-port 5000 --mqtt-port 1883 --opcua-port 4840 --num-iter 0

    # 5. Sensor UDP del robot AGV
    python app_udp_sensor.py --port 3000 --scada-port 3001 --num-iter 0

    # 6. (Opcional) Cliente OPC UA de temperatura ambiente
    python app_opcua_client.py --port 4840 --num-iter 10

### Pruebas unitarias rápidas

    # Prueba de concurrencia TCP (3 clientes en paralelo con retardo simulado)
    python app_tcp_concurrency.py --self-test --clients 3 --num-iter 5 --process-delay 0.1

    # Prueba combinada MQTT (publicación y suscripción simultáneas)
    python app_mqtt_pubsub.py --mode both --num-iter 10

> **Nota:** Todos los módulos principales admiten `--num-iter 0` para ejecución continua o un entero positivo (por defecto `360`, equivalente a 3 minutos a `0.5 s` por ciclo) para pruebas acotadas.

---

## 📊 Estado del Desarrollo

- [x] `app_udp_sensor.py` — Simulador físico del AGV y emisión UDP con `argparse`
- [x] `app_gateway_bridge.py` — Recepción UDP, consulta TCP y publicación MQTT persistente (`QoS 1`)
- [x] `app_tcp_concurrency.py` — Servidor TCP multihilo, evaluación de alarmas y modo `--self-test`
- [x] `app_mqtt_pubsub.py` — Monitor suscriptor (`planta1/celda1/robots/+`) y publicador de prueba
- [ ] `app_opcua_server.py` & `app_opcua_client.py` — Espacio de direcciones OPC UA
- [ ] Integración OPC UA en `app_gateway_bridge.py` + Pantalla HMI en Ignition SCADA

---

## 👥 Autores

- **Marc Martí Ochaita**
- **Ian Francisco Garcia Ruiz**
