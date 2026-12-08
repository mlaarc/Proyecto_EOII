"""
===============================================================================
Módulo:      app_mqtt_pubsub.py
Descripción: Cliente MQTT con modos de suscripción (monitor y alarmas), 
             publicación de prueba y modo combinado.
Asignatura:  EOII
Autores:     Marc Martí Ochaita, Ian Francisco Garcia Ruiz
Fecha:       08-12-2026
===============================================================================
"""

# Imports
import argparse
import json
import time
import paho.mqtt.client as mqtt

# Variables globales
HOST_LOCAL = "127.0.0.1"
PUERTO_MQTT = 1883
ITERACIONES = 360
ITERACIONES_DEMO = 10

# Constantes de configuración MQTT
TOPIC_BASE = "planta1/celda1/robots"
TOPIC_FILTRO = "planta1/celda1/robots/+"
TOPIC_TELEMETRIA = "planta1/celda1/robots/telemetria"
QOS_MQTT = 1
KEEPALIVE_MQTT_S = 60
TIMEOUT_LOOP_S = 0.2
PERIODO_PUB_S = 0.5


# Clase encargada de gestionar la suscripción y detección de alarmas MQTT
class MonitorMQTT:
    def __init__(self, topic_filtro=TOPIC_FILTRO):
        # Inicializa el filtro de suscripción, contadores y lista de tramas recibidas
        self.topic_filtro = topic_filtro
        self.total_mensajes = 0
        self.total_alarmas = 0
        self.mensajes_recibidos = []

    def on_connect(self, client, userdata, flags, rc):
        # Callback ejecutado al establecer conexión con el bróker Mosquitto
        if rc == 0:
            print(f"[MQTT] Conectado al broker. Suscrito a '{self.topic_filtro}'")
            client.subscribe(self.topic_filtro, qos=QOS_MQTT)
        else:
            print(f"[MQTT] Error de conexion (rc={rc})")

    def on_message(self, client, userdata, msg):
        # Callback ejecutado al recibir un mensaje en los topics suscritos
        self.total_mensajes += 1
        raw = msg.payload.decode("utf-8", errors="replace")

        try:
            datos = json.loads(raw)
            self.mensajes_recibidos.append(datos)

            robot_id = datos.get("robot_id", "ROBOT_AGV_01")
            seq = datos.get("seq", "?")
            server_status = datos.get("server_status", "SIN_EVALUAR")
            temp_motor = datos.get("temp_motor", "?")
            battery = datos.get("battery", "?")

            print(
                f"[{msg.topic}] robot={robot_id} seq={seq} "
                f"estado={server_status} bat={battery}% temp={temp_motor}C"
            )

            # Comprobar si el estado evaluado corresponde a una alarma activa
            if isinstance(server_status, str) and server_status.startswith("ALARM_"):
                self.total_alarmas += 1
                if server_status == "ALARM_LOW_BATTERY":
                    print(f"[ALARMA] {robot_id} seq={seq} {server_status} battery={battery}%")
                else:
                    print(f"[ALARMA] {robot_id} seq={seq} {server_status} temp_motor={temp_motor}C")
        except json.JSONDecodeError:
            self.mensajes_recibidos.append(raw)
            print(f"[{msg.topic}] {raw}")


# Función para ejecutar el modo suscriptor con el hilo de red de paho-mqtt
def ejecutar_monitor(host=HOST_LOCAL, port=PUERTO_MQTT, topic=TOPIC_FILTRO, num_iter=ITERACIONES):
    monitor = MonitorMQTT(topic_filtro=topic)
    client = mqtt.Client()
    client.on_connect = monitor.on_connect
    client.on_message = monitor.on_message

    client.connect(host, port, KEEPALIVE_MQTT_S)
    client.loop_start()

    try:
        while num_iter == 0 or monitor.total_mensajes < num_iter:
            time.sleep(TIMEOUT_LOOP_S)
    except KeyboardInterrupt:
        print("\nMonitor MQTT detenido por el usuario.")
    finally:
        # Detener hilo de red, cerrar sesión MQTT y mostrar resumen estadístico
        client.loop_stop()
        client.disconnect()
        print(f"Resumen MQTT -> Mensajes recibidos: {monitor.total_mensajes} | "f"Alarmas detectadas: {monitor.total_alarmas}")

    return monitor.mensajes_recibidos


# Función para publicar tramas sintéticas de prueba en el bróker MQTT
def ejecutar_publicador(host=HOST_LOCAL, port=PUERTO_MQTT, topic=TOPIC_TELEMETRIA, num_iter=ITERACIONES_DEMO):
    client = mqtt.Client()
    client.connect(host, port, KEEPALIVE_MQTT_S)
    client.loop_start()

    try:
        contador = 0
        while num_iter == 0 or contador < num_iter:
            contador += 1
            payload = json.dumps({
                "robot_id": "ROBOT_AGV_01",
                "seq": contador,
                "pos_x": 1.0,
                "pos_y": 2.0,
                "battery": 85.0,
                "temp_motor": 36.5,
                "status": "MOVING",
                "server_status": "NORMAL",
            })
            client.publish(topic, payload, qos=QOS_MQTT)
            time.sleep(PERIODO_PUB_S)
    except KeyboardInterrupt:
        print("\nPublicador MQTT detenido por el usuario.")
    finally:
        client.loop_stop()
        client.disconnect()


# Interfaz obligatoria de prueba: recibe `count` mensajes con comodín '+' y los devuelve
def run_mqtt_demo(broker=HOST_LOCAL, port=PUERTO_MQTT, count=ITERACIONES_DEMO, topic_base=TOPIC_BASE):
    topic_filtro = f"{topic_base}/+"
    return ejecutar_monitor(host=broker, port=port, topic=topic_filtro, num_iter=count)


# Main
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Monitor/Publicador MQTT para telemetria")
    parser.add_argument("--mode", type=str, default="sub", choices=["sub", "pub", "both"])
    parser.add_argument("--topic-base", type=str, default=TOPIC_BASE)
    parser.add_argument("--num-iter", type=int, default=ITERACIONES)
    parser.add_argument("--host", type=str, default=HOST_LOCAL)
    parser.add_argument("--port", type=int, default=PUERTO_MQTT)
    args = parser.parse_args()

    topic_sub = f"{args.topic_base}/+"
    topic_pub = f"{args.topic_base}/telemetria"

    if args.mode == "pub":
        ejecutar_publicador(host=args.host, port=args.port, topic=topic_pub, num_iter=args.num_iter)
    elif args.mode == "both":
        # Suscribe y publica simultáneamente usando el hilo de red de paho-mqtt
        monitor = MonitorMQTT(topic_filtro=topic_sub)
        client = mqtt.Client()
        client.on_connect = monitor.on_connect
        client.on_message = monitor.on_message
        client.connect(args.host, args.port, KEEPALIVE_MQTT_S)
        client.loop_start()

        try:
            # Esperar a que se complete la suscripción inicial
            time.sleep(PERIODO_PUB_S)

            total = args.num_iter if args.num_iter > 0 else ITERACIONES_DEMO
            for i in range(1, total + 1):
                estado = "ALARM_HIGH_TEMP" if i % 5 == 0 else "NORMAL"
                temp = 42.5 if estado == "ALARM_HIGH_TEMP" else 35.0
                payload = json.dumps({
                    "robot_id": "ROBOT_AGV_01",
                    "seq": i,
                    "pos_x": 1.0,
                    "pos_y": 2.0,
                    "battery": 80.0,
                    "temp_motor": temp,
                    "status": "MOVING",
                    "server_status": estado,
                })
                client.publish(topic_pub, payload, qos=QOS_MQTT)
                time.sleep(0.3)
        except KeyboardInterrupt:
            print("\nModo combinado MQTT detenido por el usuario.")
        finally:
            client.loop_stop()
            client.disconnect()
            print(f"Resumen MQTT -> Mensajes recibidos: {monitor.total_mensajes} | "f"Alarmas detectadas: {monitor.total_alarmas}")
    else:
        ejecutar_monitor(host=args.host, port=args.port, topic=topic_sub, num_iter=args.num_iter)
