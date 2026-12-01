# Imports
import socket
import json
import time
import random
import argparse
from datetime import datetime

# Clase para simular el AGV
class SimuladorAGV:

    # Valores iniciales del AGV
    def __init__(self, robot_id="ROBOT_AGV_01"):
        self.robot_id = robot_id
        self.seq = 0
        self.pos_x = 0.0
        self.pos_y = 0.0
        self.battery = 85.0
        self.temp_motor = 34.0
        self.status = "MOVING"
        self._dir_x = 0.45
        self._dir_y = 0.25

    # Actualización de estado del AGV
    def actualizar_estado(self):
        self.seq += 1

        #Gestión de estados MOVING / IDLE / CHARGING
        if self.status == "CHARGING":
            self.battery = min(95.0, round(self.battery + 2.0, 2))
            self.temp_motor = max(28.0, round(self.temp_motor - 0.8, 2))
            if self.battery >= 95.0:
                self.status = "MOVING"
        elif self.battery < 15.0:
            self.status = "CHARGING"
        elif random.random() < 0.15:
            self.status = "IDLE"
        else:
            self.status = "MOVING"

        if self.status == "MOVING":
            self.pos_x = round((self.pos_x + self._dir_x) % 20.0, 2)
            self.pos_y = round((self.pos_y + self._dir_y) % 20.0, 2)
            self.battery = max(0.0, round(self.battery - 0.6, 2))
            delta_temp = random.uniform(-0.5, 1.4)
            self.temp_motor = round(max(25.0, min(52.0, self.temp_motor + delta_temp)), 2)
        elif self.status == "IDLE":
            self.battery = max(0.0, round(self.battery - 0.1, 2))
            self.temp_motor = round(max(25.0, self.temp_motor - 0.4), 2)

    # Generación de la trama en formato JSON
    def generar_trama(self):
        self.actualizar_estado()
        return {
            "robot_id": self.robot_id,
            "seq": self.seq,
            "timestamp": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            "pos_x": self.pos_x,
            "pos_y": self.pos_y,
            "battery": self.battery,
            "temp_motor": self.temp_motor,
            "status": self.status,
        }

# Función principal para ejecutar el sensor UDP
def run_udp_sensor(port=3000, iterations=360, scada_port=0, period=0.5):
    udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_address = ('127.0.0.1', port)
    scada_address = ('127.0.0.1', scada_port)

    agv = SimuladorAGV()
    contador = 0

    try:
        while iterations == 0 or contador < iterations:
            trama = agv.generar_trama()
            mensaje = json.dumps(trama)

            #Enviar al Gateway Bridge
            udp_socket.sendto(mensaje.encode('utf-8'), server_address)

            #Copia opcional SCADA Ignition
            if scada_port > 0:
                udp_socket.sendto(mensaje.encode('utf-8'), scada_address)

            print("Enviado:", mensaje)
            contador += 1
            time.sleep(period)

    except Exception as e:
        print(f"¡¡¡AVISO!!! No hay conexión UDP: {e}")

    udp_socket.close()

# Main
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Sensor UDP del AGV (EOII)")
    parser.add_argument("--port", type=int, default=3000, help="Puerto UDP destino")
    parser.add_argument("--scada-port", type=int, default=0, help="Puerto UDP Ignition (0 = no enviar)")
    parser.add_argument("--num-iter", type=int, default=360, help="Número de tramas (0 = sin fin)")
    parser.add_argument("--period", type=float, default=0.5, help="Segundos entre envíos")

    args = parser.parse_args()
    run_udp_sensor(
        port=args.port,
        iterations=args.num_iter,
        scada_port=args.scada_port,
        period=args.period
    )
