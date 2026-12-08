"""
===============================================================================
Módulo:      app_udp_sensor.py
Descripción: Simulador de telemetría física de un robot móvil (ROBOT_AGV_01)
             con emisión periódica por UDP en formato JSON.
Asignatura:  EOII
Autores:     Marc Martí Ochaita, Ian Francisco Garcia Ruiz
Fecha:       08-12-2026
===============================================================================
"""
# Imports
import argparse
import json
import random
import socket
import time
from datetime import datetime

# Constantes de configuración de conexiones
HOST_LOCAL = "127.0.0.1"
PUERTO_UDP = 3000
ITERACIONES = 360
PERIODO_ENVIO_S = 0.5

# Constantes de simulación del AGV
LIMITE_NAVE_M = 20.0
BATERIA_INICIAL_PCT = 85.0
BATERIA_UMBRAL_CARGA_PCT = 15.0
BATERIA_CARGA_COMPLETA_PCT = 95.0
TEMP_INICIAL_C = 34.0
TEMP_MIN_C = 25.0
TEMP_MAX_C = 52.0
PROB_PARADA_IDLE = 0.15

# Clase para simular el comportamiento del AGV
class SimuladorAGV:
    def __init__(self, robot_id="ROBOT_AGV_01"):
        # Inicializa las variables del AGV
        self.robot_id = robot_id
        self.seq = 0
        self.pos_x = 0.0
        self.pos_y = 0.0
        self.battery = BATERIA_INICIAL_PCT
        self.temp_motor = TEMP_INICIAL_C
        self.status = "MOVING"
        self._dir_x = 0.45
        self._dir_y = 0.25

    def actualizar_estado(self):
        # Avanza un movimiento simulado y actualiza su estado (CHARGING, IDLE, MOVING) respetando el valor de batería
        self.seq += 1

        # Transición de estados operativos del AGV
        if self.status == "CHARGING":
            self.battery = min(BATERIA_CARGA_COMPLETA_PCT, round(self.battery + 2.0, 2))
            self.temp_motor = max(28.0, round(self.temp_motor - 0.8, 2))
            if self.battery >= BATERIA_CARGA_COMPLETA_PCT:
                self.status = "MOVING"
        elif self.battery < BATERIA_UMBRAL_CARGA_PCT:
            self.status = "CHARGING"
        elif random.random() < PROB_PARADA_IDLE:
            self.status = "IDLE"
        else:
            self.status = "MOVING"

        # Evolución física según el estado activo
        if self.status == "MOVING":
            self.pos_x = round((self.pos_x + self._dir_x) % LIMITE_NAVE_M, 2)
            self.pos_y = round((self.pos_y + self._dir_y) % LIMITE_NAVE_M, 2)
            self.battery = max(0.0, round(self.battery - 0.6, 2))
            delta_temp = random.uniform(-0.5, 1.4)
            self.temp_motor = round(max(TEMP_MIN_C, min(TEMP_MAX_C, self.temp_motor + delta_temp)), 2)
        elif self.status == "IDLE":
            self.battery = max(0.0, round(self.battery - 0.1, 2))
            self.temp_motor = round(max(TEMP_MIN_C, self.temp_motor - 0.4), 2)

    def generar_trama(self):
        # Actualiza el estado del AGV y junta los datos para enviar como JSON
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


def run_udp_sensor(port=PUERTO_UDP, iterations=ITERACIONES, scada_port=0, period=PERIODO_ENVIO_S):
    # Emite un número de datos JSON por UDP hacia el Gateway Bridge y opcionalmente hacia Ignition SCADA. Si "iterations == 0", ejecuta sin fin.
    udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_address = (HOST_LOCAL, port)
    scada_address = (HOST_LOCAL, scada_port) if scada_port > 0 else None

    agv = SimuladorAGV()
    contador = 0

    try:
        while iterations == 0 or contador < iterations:
            trama = agv.generar_trama()
            payload_bytes = json.dumps(trama).encode("utf-8")

            # Envía el payload al Gateway Bridge por UDP
            udp_socket.sendto(payload_bytes, server_address)

            # Envía el payload al UDP de Ignition
            if scada_address is not None:
                udp_socket.sendto(payload_bytes, scada_address)

            print(f"[UDP -> :{port}] seq={trama['seq']} | {json.dumps(trama)}")
            contador += 1
            time.sleep(period)

    except KeyboardInterrupt:
        print("\n[UDP] Emisión detenida por el usuario.")
    finally:
        # Garantiza la liberación del descriptor de socket bajo cualquier salida
        udp_socket.close()

# Main
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sensor UDP del AGV (EOII)")
    parser.add_argument("--port", type=int, default=PUERTO_UDP, help="Puerto UDP destino")
    parser.add_argument("--scada-port", type=int, default=0, help="Puerto UDP Ignition (0 = no enviar)")
    parser.add_argument("--num-iter", type=int, default=ITERACIONES, help="Número de tramas (0 = sin fin)")
    parser.add_argument("--period", type=float, default=PERIODO_ENVIO_S, help="Segundos entre envíos")

    args = parser.parse_args()
    run_udp_sensor(
        port=args.port,
        iterations=args.num_iter,
        scada_port=args.scada_port,
        period=args.period,
    )
