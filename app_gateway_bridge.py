"""
===============================================================================
Módulo:      app_gateway_bridge.py
Descripción: Integración multiprotocolo (UDP -> TCP -> MQTT -> OPC UA) 
             que recibe la telemetría del AGV, consulta su
             estado de alarma y envía los datos al resto del sistema.
Asignatura:  EOII
Autores:     Marc Martí Ochaita, Ian Francisco Garcia Ruiz
Fecha:       12-12-2026
===============================================================================
"""

# Imports
import socket
import json
import argparse
import paho.mqtt.client as mqtt
from asyncua import ua
from asyncua.sync import Client

# Variables globales
HOST_LOCAL = "127.0.0.1"
PUERTO_UDP = 3000
PUERTO_TCP = 5000
PUERTO_MQTT = 1883
PUERTO_OPCUA = 4840
ITERACIONES = 360

BUFFER_UDP_BYTES = 4096
KEEPALIVE_MQTT_S = 60
TOPIC_MQTT_TELEMETRIA = "planta1/celda1/robots/telemetria"
ESTADO_SIN_EVALUAR = "SIN_EVALUAR"
NAMESPACE_URI_OPCUA = "urn:freeopcua:python:server"
RUTA_ENDPOINT_OPCUA = "/freeopcua/server/"


# Clase para la creación de conexiones y gestión del Gateway Bridge
class DataGatewayBridge:
    def __init__(
        self,
        udp_port=PUERTO_UDP,
        tcp_port=PUERTO_TCP,
        num_iter=ITERACIONES,
        mqtt_port=PUERTO_MQTT,
        opcua_port=PUERTO_OPCUA,
    ):
        # Inicializa los puertos de comunicación y el número máximo de iteraciones
        self.udp_port = udp_port
        self.tcp_port = tcp_port
        self.num_iter = num_iter
        self.mqtt_port = mqtt_port
        self.opcua_port = opcua_port

    def start_bridge(self):
        # Crear y conectar socket UDP para recibir datos del sensor
        udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp_server_address = (HOST_LOCAL, self.udp_port)
        udp_socket.bind(udp_server_address)
        print(f"Gateway Bridge escuchando UDP en {udp_server_address}...")

        # Crear y conectar socket TCP para enviar datos a "app_tcp_concurrency.py"
        tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        tcp_server_address = (HOST_LOCAL, self.tcp_port)
        tcp_conectado = False
        tcp_lector = None
        try:
            tcp_socket.connect(tcp_server_address)
            # Convertir socket en makefile para separar datos en saltos de línea
            tcp_lector = tcp_socket.makefile("r", encoding="utf-8")
            tcp_conectado = True
            print(f"Conectado al servidor TCP en {tcp_server_address}")
        except Exception as e:
            print(f"¡¡¡AVISO!!! No hay conexión TCP: {e}")

        # Establecer conexión persistente con el bróker MQTT
        client_mqtt = mqtt.Client()
        mqtt_conectado = False
        try:
            client_mqtt.connect(HOST_LOCAL, self.mqtt_port, KEEPALIVE_MQTT_S)
            client_mqtt.loop_start()
            mqtt_conectado = True
            print(f"Conectado a MQTT: {self.mqtt_port}")
        except Exception as e:
            print(f"¡¡¡AVISO!!! No hay conexión MQTT: {e}")

        # [AÑADIDO OPC UA] Establecer conexión persistente con el servidor OPC UA y localizar nodos
        opcua_url = f"opc.tcp://{HOST_LOCAL}:{self.opcua_port}{RUTA_ENDPOINT_OPCUA}"
        client_opcua = Client(url=opcua_url)
        opcua_conectado = False
        var_pos_x = var_pos_y = var_bateria = var_temp_motor = var_estado = None
        try:
            client_opcua.connect()
            idx = client_opcua.get_namespace_index(NAMESPACE_URI_OPCUA)
            objects = client_opcua.nodes.objects

            var_pos_x = objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_x"])
            var_pos_y = objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_y"])
            var_bateria = objects.get_child([f"{idx}:Robot1", f"{idx}:Bateria"])
            var_temp_motor = objects.get_child([f"{idx}:Robot1", f"{idx}:TempMotor"])
            var_estado = objects.get_child([f"{idx}:Robot1", f"{idx}:Estado"])

            opcua_conectado = True
            print(f"Conectado a OPC UA: {opcua_url}")
        except Exception as e:
            print(f"¡¡¡AVISO!!! No hay conexión OPC UA: {e}")

        contador = 0

        while self.num_iter == 0 or contador < self.num_iter:
            # Recibir JSON desde el sensor UDP
            data, client = udp_socket.recvfrom(BUFFER_UDP_BYTES)
            mensaje_texto = data.decode('utf-8')
            trama = json.loads(mensaje_texto)

            # Enviar datos al servidor TCP y esperar su respuesta
            server_status = ESTADO_SIN_EVALUAR
            if tcp_conectado:
                try:
                    tcp_socket.sendall((json.dumps(trama) + "\n").encode("utf-8"))

                    # Bloquear hasta recibir la línea completa con el veredicto
                    linea_ack = tcp_lector.readline()
                    if linea_ack:
                        ack = json.loads(linea_ack)
                        if ack.get("status") == "ACK":
                            server_status = ack.get("server_status", ESTADO_SIN_EVALUAR)
                    else:
                        print("El servidor TCP cerró la conexión.")
                        tcp_conectado = False
                except Exception as e:
                    print(f"Error comunicando con TCP: {e}")
                    tcp_conectado = False

            # Meter el estado evaluado a los datos
            trama["server_status"] = server_status
            print(f"Recibido de {client} -> estado={server_status}: {trama}")

            # Publicar datos en el topic MQTT con QoS 1
            if mqtt_conectado:
                client_mqtt.publish(TOPIC_MQTT_TELEMETRIA, json.dumps(trama), qos=1)

            # Escribir los datos en los nodos del Robot1
            if opcua_conectado:
                try:
                    var_pos_x.write_value(ua.Variant(float(trama.get("pos_x", 0.0)), ua.VariantType.Double))
                    var_pos_y.write_value(ua.Variant(float(trama.get("pos_y", 0.0)), ua.VariantType.Double))
                    var_bateria.write_value(ua.Variant(float(trama.get("battery", 100.0)), ua.VariantType.Double))
                    var_temp_motor.write_value(ua.Variant(float(trama.get("temp_motor", 0.0)), ua.VariantType.Double))
                    var_estado.write_value(ua.Variant(str(server_status), ua.VariantType.String))
                except Exception as e:
                    print(f"Error escribiendo en OPC UA: {e}")
                    opcua_conectado = False

            contador += 1

        # Cerrar sockets y desconectar cliente MQTT
        udp_socket.close()
        if tcp_lector:
            tcp_lector.close()
        tcp_socket.close()
        if mqtt_conectado:
            client_mqtt.loop_stop()
            client_mqtt.disconnect()
        # Desconectar cliente OPC UA
        if opcua_conectado:
            client_opcua.disconnect()
        print("Gateway Bridge cerrado")


# Main
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Pasarela de integración Gateway Bridge")
    parser.add_argument("--udp-port", type=int, default=PUERTO_UDP, help="Puerto UDP de escucha")
    parser.add_argument("--tcp-port", type=int, default=PUERTO_TCP, help="Puerto TCP del servidor de control")
    parser.add_argument("--mqtt-port", type=int, default=PUERTO_MQTT, help="Puerto del bróker MQTT")
    parser.add_argument("--opcua-port", type=int, default=PUERTO_OPCUA, help="Puerto del servidor OPC UA")
    parser.add_argument("--num-iter", type=int, default=ITERACIONES, help="Número de tramas a procesar")

    args = parser.parse_args()

    bridge = DataGatewayBridge(
        udp_port=args.udp_port,
        tcp_port=args.tcp_port,
        num_iter=args.num_iter,
        mqtt_port=args.mqtt_port,
        opcua_port=args.opcua_port
    )
    bridge.start_bridge()
