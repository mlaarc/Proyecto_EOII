# Imports
import socket
import json
import argparse
import paho.mqtt.client as mqtt


class DataGatewayBridge:
    def __init__(self, udp_port=3000, tcp_port=5000, num_iter=360, mqtt_port=1883, opcua_port=4840):
        self.udp_port = udp_port
        self.tcp_port = tcp_port
        self.num_iter = num_iter
        self.mqtt_port = mqtt_port
        self.opcua_port = opcua_port

    def start_bridge(self):
        # Crear y conectar el socket UDP
        udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        server_address = ('127.0.0.1', self.udp_port)
        udp_socket.bind(server_address)
        print(f"Gateway Bridge escuchando UDP en {server_address}...")

        # Conexión a MQTT
        client_mqtt = mqtt.Client()
        mqtt_conectado = False
        try:
            client_mqtt.connect("127.0.0.1", self.mqtt_port, 60)
            client_mqtt.loop_start()
            mqtt_conectado = True
            print(f"Conectado a MQTT: {self.mqtt_port}")
        except Exception as e:
            print(f"¡¡¡AVISO!!! No hay conexión MQTT: {e}")

        contador = 0

        while self.num_iter == 0 or contador < self.num_iter:
            # Recibir JSON del sensor UDP
            data, client = udp_socket.recvfrom(4096)

            # Decodificar JSON
            mensaje_texto = data.decode('utf-8')
            trama = json.loads(mensaje_texto)

            # Mientras no esté integrado el servidor TCP, el estado es SIN_EVALUAR
            trama["server_status"] = "SIN_EVALUAR"

            print(f"Recibido de {client}: {trama}")

            # Publicar en el topic
            if mqtt_conectado:
                client_mqtt.publish("planta1/celda1/robots/telemetria", json.dumps(trama), qos=1)

            contador += 1

        udp_socket.close()
        
        if mqtt_conectado:
            client_mqtt.loop_stop()
            client_mqtt.disconnect()
        print("Gateway Bridge cerrado")

# Main
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Pasarela de integración Gateway Bridge")
    parser.add_argument("--udp-port", type=int, default=3000, help="Puerto UDP de escucha")
    parser.add_argument("--tcp-port", type=int, default=5000, help="Puerto TCP del servidor de control")
    parser.add_argument("--mqtt-port", type=int, default=1883, help="Puerto del bróker MQTT")
    parser.add_argument("--opcua-port", type=int, default=4840, help="Puerto del servidor OPC UA")
    parser.add_argument("--num-iter", type=int, default=360, help="Número de tramas a procesar")

    args = parser.parse_args()

    bridge = DataGatewayBridge(
        udp_port=args.udp_port,
        tcp_port=args.tcp_port,
        num_iter=args.num_iter,
        mqtt_port=args.mqtt_port,
        opcua_port=args.opcua_port
    )
    bridge.start_bridge()
