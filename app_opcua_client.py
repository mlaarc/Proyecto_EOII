"""
===============================================================================
Módulo:      app_opcua_client.py
Descripción: Cliente OPC UA que simula el sensor de temperatura
             ambiente de la celda industrial y monitoriza el estado del Robot1 
             avisando de los cambios de estado.
Asignatura:  EOII
Autores:     Marc Martí Ochaita, Ian Francisco Garcia Ruiz
Fecha:       12-12-2026
===============================================================================
"""

# Imports
import time
import random
import argparse
from asyncua import ua
from asyncua.sync import Client

# Variables globales
HOST_LOCAL = "127.0.0.1"
PUERTO_OPCUA = 4840
ITERACIONES = 360
PERIODO_MUESTREO_S = 0.5
NAMESPACE_URI = "urn:freeopcua:python:server"
RUTA_ENDPOINT = "/freeopcua/server/"

# Variables iniciales
TEMP_AMB_INICIAL = 21.0
TEMP_AMB_MIN = 15.0
TEMP_AMB_MAX = 35.0
VARIACION_TEMP_MAX = 0.3
PREFIJO_ALARMA = "ALARM_"


# Función principal del cliente OPC UA
def run_opcua_client(port=PUERTO_OPCUA, num_iter=ITERACIONES):
    url = f"opc.tcp://{HOST_LOCAL}:{port}{RUTA_ENDPOINT}"
    estados_leidos = []

    # Crear y conectar cliente OPC UA al servidor
    client = Client(url=url)
    client.connect()
    print(f"Cliente OPC UA conectado a {url}")

    try:
        idx = client.get_namespace_index(NAMESPACE_URI)
        objects = client.nodes.objects

        var_temp_amb = objects.get_child(
            [f"{idx}:PlantaIndustrial", f"{idx}:Temperatura"]
        )
        var_pos_x = objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_x"])
        var_pos_y = objects.get_child([f"{idx}:Robot1", f"{idx}:R1Pos_y"])
        var_bateria = objects.get_child([f"{idx}:Robot1", f"{idx}:Bateria"])
        var_temp_motor = objects.get_child([f"{idx}:Robot1", f"{idx}:TempMotor"])
        var_estado = objects.get_child([f"{idx}:Robot1", f"{idx}:Estado"])

        temp_ambiente = TEMP_AMB_INICIAL
        estado_anterior = None
        contador = 0

        while num_iter == 0 or contador < num_iter:
            contador += 1

            # Simular y escribir temperatura ambiente en PlantaIndustrial
            delta_temp = random.uniform(-VARIACION_TEMP_MAX, VARIACION_TEMP_MAX)
            temp_ambiente = round(
                max(TEMP_AMB_MIN, min(TEMP_AMB_MAX, temp_ambiente + delta_temp)), 2
            )
            var_temp_amb.write_value(ua.Variant(temp_ambiente, ua.VariantType.Double))

            # Leer las cinco variables de Robot1
            pos_x = var_pos_x.read_value()
            pos_y = var_pos_y.read_value()
            bateria = var_bateria.read_value()
            temp_motor = var_temp_motor.read_value()
            estado = var_estado.read_value()
            estados_leidos.append(estado)

            # Avisar si se ha producido un cambio de estado
            if estado_anterior is not None and estado != estado_anterior:
                print(f"Robot1: {estado_anterior} -> {estado}")
            estado_anterior = estado

            # Mostrar valores leídos y marcar si el estado corresponde a una alarma
            marca_alarma = " [ALARMA]" if str(estado).startswith(PREFIJO_ALARMA) else ""
            print(
                f"Iter {contador} | Amb={temp_ambiente} °C | "
                f"Pos=({pos_x:.2f}, {pos_y:.2f}) | Bat={bateria:.1f}% | "
                f"TempMotor={temp_motor:.1f} °C | Estado={estado}{marca_alarma}"
            )

            time.sleep(PERIODO_MUESTREO_S)

    except KeyboardInterrupt:
        print("\nCliente OPC UA detenido por el usuario.")
    finally:
        # Desconectar del servidor OPC UA
        client.disconnect()
        print("Cliente OPC UA cerrado")

    return estados_leidos


# Main
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Cliente OPC UA de supervisión y sensor ambiental"
    )
    parser.add_argument(
        "--port", type=int, default=PUERTO_OPCUA, help="Puerto OPC UA del servidor"
    )
    parser.add_argument(
        "--num-iter",
        type=int,
        default=ITERACIONES,
        help="Número de ciclos a ejecutar (0 = sin fin)",
    )

    args = parser.parse_args()
    run_opcua_client(port=args.port, num_iter=args.num_iter)
